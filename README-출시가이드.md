# 2027 급여 계산기 — Android 패키징 & Google Play 출시 가이드

미니앱 프로토타입(`mini-apps/salary-calc-2027/index.html`)을 **Capacitor + AdMob**으로 감싸서 구글 플레이스토어에 출시하는 방법을 Windows / Mac PC에서 처음부터 끝까지 따라 할 수 있게 정리한 문서입니다.

> 작성 기준일: **2026년 12월 25일**
> `www/index.html`의 계산 로직과 2027년 요율은 프로토타입 그대로이며, 원본 미니앱 파일은 수정하지 않았습니다.

---

## 0. 폴더 구성

```text
salary-calc-2027-android/
├─ package.json                          # Capacitor / AdMob 패키지 버전 고정
├─ capacitor.config.json                 # appId, appName, webDir, Android 설정
├─ .gitignore
├─ README-출시가이드.md                  # 이 문서
├─ www/                                  # 앱에 들어가는 웹 화면 (webDir)
│  ├─ index.html                         # 프로토타입 복사본 + safe-area/광고 연결
│  └─ admob-bridge.js                    # AdMob 브리지 (네이티브 호출 + 웹 시뮬레이션)
├─ android-snippets/
│  └─ AndroidManifest.meta.xml           # AndroidManifest.xml에 넣을 AdMob 스니펫
└─ store/
   ├─ privacy-policy.html                # 개인정보처리방침 (웹 게시용 HTML)
   └─ store-listing.md                   # 플레이스토어 등록 문구·설문 가이드
```

`android/` 폴더는 아직 없습니다. 아래 2단계에서 `npx cap add android`를 실행하면 자동으로 생성됩니다.

---

## 1. 준비물

| 구분 | 필요 버전 / 내용 | 확인 방법 |
| --- | --- | --- |
| Node.js | **24.0.0 이상** (Capacitor 9 CLI·AdMob 9.1.2 요구사항) | `node -v` |
| JDK | **21** (Android Studio에 포함된 JDK 사용 가능) | `java -version` |
| Android Studio | 최신 안정 버전 (AGP 9.4.1 / compileSdk 37 지원) | Help → About |
| Android SDK | SDK Platform **37**, Platform-Tools, Build-Tools | SDK Manager |
| 계정 | Google Play Console 개발자 계정, AdMob 계정 (둘 다 같은 Google 계정 권장) | — |
| 비용 | Google Play 개발자 등록비 **$25 (1회)** · AdMob 가입 무료 | — |

> Capacitor 9.2.1은 `compileSdk 37`, `minSdk 26`(Android 8.0 이상), Java 21을 사용합니다.
> Node 버전이 낮으면 `npm install` 단계에서 `EBADENGINE` 오류가 납니다. 반드시 Node 24 이상으로 올려 주세요.

---

## 2. 의존성 설치

압축을 푼 폴더에서 터미널(Windows: PowerShell 또는 명령 프롬프트, Mac: 터미널)을 열고 실행합니다.

```bash
cd salary-calc-2027-android
npm install
```

설치되는 버전(2026-12-25 npm 레지스트리 최신 안정 버전으로 고정):

| 패키지 | 버전 | 비고 |
| --- | --- | --- |
| `@capacitor/core` | 9.2.1 | Capacitor 런타임 |
| `@capacitor/cli` | 9.2.1 | `npx cap ...` 명령 |
| `@capacitor/android` | 9.2.1 | Android 네이티브 프로젝트 |
| `@capacitor-community/admob` | 9.1.2 | AdMob 플러그인 (Capacitor 9용, GMA Next-Gen SDK 1.7.0) |

> 확인이 안 된 부분: 이 패키지에는 `package-lock.json`이 포함되어 있지 않습니다. (제작 환경에 Node.js가 없어 `npm install`을 실제로 실행하지 못했고, 버전은 npm 레지스트리에서 직접 조회했습니다.) 설치 후 `npm ls --depth=0`으로 버전을 확인해 두세요.

---

## 3. 안드로이드 플랫폼 추가

```bash
npx cap add android
```

- `android/` 폴더가 생성됩니다.
- `capacitor.config.json`의 `appId`(기본 `com.parkjs.salarycalc2027`)와 `appName`(`2027 급여 계산기`)이 Android 프로젝트에 반영됩니다.
- `appId`는 플레이스토어에 한 번 등록하면 바꿀 수 없으니, 마음에 안 들면 **이 단계 전에** `capacitor.config.json`을 수정하세요. (예: `com.내이름.salarycalc2027`)

---

## 4. AdMob 앱 ID · 권한 설정 (AndroidManifest.xml)

`android/app/src/main/AndroidManifest.xml` 파일을 열고 `android-snippets/AndroidManifest.meta.xml` 내용을 반영합니다.

1. `<application ...>` 태그 안에 아래 `<meta-data>`를 추가 (지금은 **테스트 앱 ID**):

```xml
<meta-data
    android:name="com.google.android.gms.ads.APPLICATION_ID"
    android:value="ca-app-pub-5175436673611927~5488918676" />
```

2. `<manifest>` 태그 바로 아래에 네트워크 권한을 명시 (플러그인 매니페스트에도 있지만 직접 적어 두면 안전):

```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
```

- `~`가 들어간 값은 **앱 ID**, `/`가 들어간 값은 **광고 단위 ID**입니다. 서로 바꿔 넣지 마세요.
- 값은 직접 문자열로 넣어도 되고, 플러그인 README 방식처럼 `res/values/strings.xml`에 `<string name="admob_app_id">…</string>`를 만들고 `android:value="@string/admob_app_id"`로 참조해도 됩니다.
- 자세한 위치 안내는 `android-snippets/AndroidManifest.meta.xml` 주석을 참고하세요.

---

## 5. 웹 자산 동기화

`www/` 파일(HTML·JS·CSS·이미지)을 수정할 때마다 실행합니다.

```bash
npx cap sync android
```

- `www/` 내용이 `android/app/src/main/assets/public/`으로 복사되고 플러그인이 연결됩니다.
- 처음 `add android` 직후에도 한 번 실행해 주세요.

---

## 6. Android Studio에서 열고 테스트 광고 확인

```bash
npx cap open android
```

1. Android Studio가 열리면 상단 기기 선택에서 **에뮬레이터**(Google Play 이미지 권장) 또는 USB 디버깅을 켠 **실제 안드로이드 폰**을 선택합니다.
2. ▶ Run 버튼(Shift+F10 / Ctrl+R)으로 앱을 실행합니다.
3. 확인할 것:
   - 상단 상태바(노치)·하단 제스처바와 내용이 겹치지 않는지 (safe-area)
   - **하단에 Google 테스트 배너 광고**가 뜨고, 목록 맨 아래 내용이 배너에 가리지 않는지
   - "광고 보고 상세 명세서 저장·공유" 버튼 → 테스트 리워드 광고(동영상) 시청 → 명세서 모달이 열리는지
   - 테스트 광고는 실제 광고와 다르게 "Test Ad" 또는 테스트 문구가 표시됩니다.
4. PC 브라우저에서 `www/index.html`을 바로 열어도 됩니다. 이때는 **시뮬레이션 모드**로 동작하며, 맨 아래 "애드몹 광고 자리 미리보기" 스위치로 배너 자리를, 보상형 버튼으로 3초 카운트다운 시뮬레이션을 확인할 수 있습니다. (미리보기 스위치는 웹 브라우저에서만 보이고, 실제 앱에서는 숨겨집니다.)

> 광고가 안 뜨면: 기기/에뮬레이터의 인터넷 연결, `AndroidManifest.xml`의 `APPLICATION_ID` 철자, Logcat의 `Ads` 태그를 확인하세요. 테스트 광고는 보통 몇 초 안에 로드됩니다.

---

## 7. 서명된 Android App Bundle(.aab) 만들기

플레이스토어에는 **Android App Bundle(.aab)** 형식으로 업로드합니다.

### 방법 A — Android Studio 메뉴 (권장)

1. Android Studio 메뉴 → **Build → Generate Signed App Bundle / APK…**
2. **Android App Bundle** 선택 → Next
3. **Create new…** 로 업로드 키(keystore) 새로 만들기
   - Key store path: 예) `C:\keys\salarycalc-release.jks` (Mac: `~/keys/salarycalc-release.jks`)
   - Key store password / Key alias / Key password: 안전하게 기록
   - 유효기간: 25년 이상(기본값) 권장
4. Next → **release** 빌드 변형(Build Variant) 선택
5. Finish → 빌드가 끝나면 아래 위치에 `.aab` 생성:
   - `android/app/release/app-release.aab`

### 방법 B — 명령줄

```bash
cd android
# Windows
gradlew.bat bundleRelease
# Mac / Linux
./gradlew bundleRelease
```

> 명령줄 빌드는 서명 설정(`keystore.properties` 등)을 추가로 잡아야 하므로, 처음에는 방법 A가 쉽습니다.

### ⚠️ 업로드 키(keystore) 백업 필수

- 이 keystore와 비밀번호를 잃어버리면 **같은 앱을 업데이트할 수 없습니다.**
- keystore 파일은 비밀번호 관리자·암호화된 드라이브 등 안전한 곳에 백업하고, `.gitignore`에 이미 `*.jks`, `*.keystore`가 등록되어 있으니 저장소에는 커밋하지 마세요.
- Play Console의 **Play 앱 서명**을 쓰면 업로드 키를 분실했을 때 재설정 요청이 가능하지만, 백업이 가장 확실합니다.

---

## 8. Google Play Console 등록 순서

1. **개발자 계정 만들기** — https://play.google.com/console → 등록비 $25 결제 (1회, 평생) → 본인 확인(신분증·주소 확인) 진행.
2. **앱 만들기** — 앱 이름 `2027 급여 계산기`, 기본 언어 한국어, 앱(게임 아님), 무료, 인앱 결제 없음.
3. **스토어 등록 정보 입력** — `store/store-listing.md`의 문구를 그대로 사용.
   - 앱 아이콘 512×512(`store/icon-512.png` 준비됨), 피처 그래픽 1024×500, 휴대폰 스크린샷 2~8장 필요.
4. **앱 콘텐츠(정책) 설문** — `store/store-listing.md`의 4~6항 가이드대로:
   - 개인정보처리방침 URL (아래 9단계)
   - 앱 액세스: 로그인 없음
   - 광고 포함: 예
   - 콘텐츠 등급 설문
   - 타깃 고객층(연령): 만 13세 이상 권장 (아동 대상 아님)
   - 데이터 보안 설문: 광고 SDK가 수집하는 4가지 데이터 유형 신고
   - 정부 앱·금융 기능 등 해당 없음
5. **비공개 테스트 트랙 올리기**
   - 테스트 → 비공개 테스트 → 새 버전 만들기 → `app-release.aab` 업로드
   - **테스터** 탭에서 이메일 목록(또는 Google 그룹) 추가 → 저장 → **테스터 참여 링크** 복사
   - 테스터는 그 링크에서 "테스터 되기"를 누른 뒤 Play Store에서 앱 설치
6. **프로덕션 신청** — 비공개 테스트 요건을 채운 뒤 프로덕션 트랙에 같은 버전(또는 새 버전)을 올리고 심사를 요청합니다.

---

## 9. 개인정보처리방침 URL 게시 (GitHub Pages 예시)

플레이스토어는 개인정보처리방침 **웹 URL**을 요구합니다. `store/privacy-policy.html` 한 파일만 올리면 됩니다.

1. `privacy-policy.html`의 `[이메일 주소 입력]`을 실제 이메일로 수정합니다.
2. GitHub에 공개 저장소(예: `salary-calc-policy`)를 만들고 파일 이름을 `index.html`로 바꿔 업로드합니다.
3. 저장소 → Settings → Pages → Branch: `main` / `/root` → Save.
4. 1~2분 뒤 `https://<깃허브아이디>.github.io/salary-calc-policy/` 주소로 접속되는지 확인합니다.
5. 그 주소를 Play Console의 개인정보처리방침 URL과 스토어 설명의 `[개인정보처리방침 URL]`에 넣습니다.

> 네이버 블로그·Notion 공개 페이지도 URL로 쓸 수 있지만, GitHub Pages가 깔끔하고 수정이 쉽습니다.

---

## 10. 2026년 기준 구글 플레이 개인 개발자 계정 출시 조건

| 항목 | 내용 |
| --- | --- |
| 개발자 등록비 | **$25 (1회)** — 개인·조직 동일 |
| 비공개 테스트 요건 | 2023년 11월 13일 이후 만든 **개인 개발자 계정**은 프로덕션 출시 전에 비공개 테스트 트랙에서 **테스터 12명 이상이 14일 연속 참여**해야 함 |
| 제외 대상 | **내부 테스트(internal test)** 참여자는 카운트되지 않음 → 반드시 **비공개 테스트(closed test)** 트랙 사용 |
| 이탈 주의 | 구글은 **프로덕션 신청 시점에 참여 중인 테스터 수**를 봅니다. 14일이 지나도 신청할 때까지 12명 이상이 테스터 상태를 유지해야 하므로 **15~20명 모집** 권장 |
| 심사 기간 | 보통 **7일 이내** (첫 앱은 더 걸릴 수 있음) |
| 예상 전체 일정 | 패키징·빌드 1~2일 → 비공개 테스트 14일 → 프로덕션 심사 최대 7일 = **약 3~4주** |

테스터 모집 팁:
- 지인·가족·동료에게 미리 양해를 구하고, 14일 동안 앱을 지우지 말고 테스터 링크의 "테스터 되기"를 유지해 달라고 부탁하세요.
- 테스터 이메일은 Google 계정 이메일이어야 합니다.
- 비공개 테스트 중에도 앱 업데이트는 가능합니다. 테스트 기간 중 버그를 고치면 새 버전을 올려 같은 테스터에게 배포하세요.
- 최신 요건은 Play Console 안내와 Google 고객센터 문서(「새로운 개인 개발자 계정의 앱 테스트 요구사항」)를 한 번 더 확인하세요. 정책은 수시로 바뀝니다.

---

## 11. 출시 전 체크리스트 — 테스트 광고 ID → 실제 AdMob ID 교체

### AdMob 콘솔에서 준비할 것

1. https://admob.google.com → 앱 추가 → Android → 앱 이름 입력 → **Play Store에서 앱이 아직 등록되지 않음** 선택.
2. **광고 단위 만들기**
   - 배너(Banner) → 이름 예: `salarycalc_banner_bottom`
   - 리워드(Rewarded) → 이름 예: `salarycalc_reward_statement`
3. 각각의 **앱 ID**(`~`)와 **광고 단위 ID**(`/`)를 메모합니다.

### 교체할 위치 (총 4곳)

| 파일 | 값 | 지금 값(테스트) | 바꿀 값 |
| --- | --- | --- | --- |
| `www/admob-bridge.js` → `CONFIG.APP_ID` | 앱 ID | `ca-app-pub-5175436673611927~5488918676` | ✅ 적용 완료 (2026-12-25) |
| `www/admob-bridge.js` → `CONFIG.BANNER_ID` | 배너 단위 ID | `ca-app-pub-5175436673611927/1657484879` | ✅ 적용 완료 (2026-12-25) |
| `www/admob-bridge.js` → `CONFIG.REWARDED_ID` | 리워드 단위 ID | `ca-app-pub-5175436673611927/4774602800` | ✅ 적용 완료 (2026-12-25) |
| `android/app/src/main/AndroidManifest.xml` → `APPLICATION_ID` | 앱 ID | `ca-app-pub-5175436673611927~5488918676` | ✅ 스니펫 반영 완료 (`android-snippets/AndroidManifest.meta.xml`) |

### 교체 후 할 일

- [ ] `www/admob-bridge.js`의 `USING_TEST_IDS: true` → `false`로 변경
- [ ] `npx cap sync android` 재실행 (www 변경 반영)
- [ ] Android Studio에서 다시 빌드 후 **실제 광고가 뜨는지** 확인 (실제 ID로 만든 광고는 클릭하지 말 것 — 무효 트래픽으로 계정 정지 위험)
- [ ] AdMob에 실제 ID로 테스트할 때는 `admob-bridge.js`의 `showNativeBanner`/`prepareRewardVideoAd` 옵션에 `isTesting: true`를 **잠깐** 넣거나 기기를 테스트 기기로 등록해서 확인하고, 출시 빌드에서는 반드시 제거
- [ ] `store/privacy-policy.html`의 `[이메일 주소 입력]` → 실제 이메일
- [ ] `store/store-listing.md`의 `[이메일 주소 입력]`, `[개인정보처리방침 URL]` → 실제 값
- [ ] 개인정보처리방침 GitHub Pages URL 접속 확인
- [ ] `capacitor.config.json`의 `appId`가 최종 패키지명으로 확정됐는지 확인 (출시 후 변경 불가)
- [x] 앱 아이콘 적용 (그린: `store/icon-512.png` · 런처 `android-res/`) / 스크린샷·피처 그래픽 준비
- [ ] Play Console 앱 콘텐츠 설문(광고 포함·데이터 보안·콘텐츠 등급) 제출
- [ ] 서명 키(keystore)와 비밀번호 백업
- [ ] (선택) AdMob 앱 설정 → `app-ads.txt` — 개인 도메인이 있으면 추가 설정 권장, 없으면 생략 가능

---

## 12. 고용보험 1.0% 입법예고 공포 여부 재확인 메모

- 앱의 실수령액 계산 기본값은 프로토타입과 동일하게 **고용보험 0.9%(현행)** 이고, **1.0% 인상안은 스위치로 비교**만 되도록 되어 있습니다. (`www/index.html`의 "고용보험 1.0% 인상안 적용" 스위치, 기본 꺼짐)
- 2026-12-25 확인 내용:
  - 고용노동부가 2026-09-22 「고용보험 및 산업재해보상보험의 보험료징수 등에 관한 법률 시행령」 일부개정령안(**공고 제2026-450호**)을 입법예고(예고기간 2026-09-22 ~ 2026-11-02).
  - 개정안은 실업급여 보험료율을 1,000분의 18 → **1,000분의 20**으로 올리는 내용이며, 근로자·사업주가 절반씩 부담하므로 근로자 부담은 **0.9% → 1.0%**가 됩니다.
  - 2026-12-22 언론 보도 및 2026-12-25 법령 추적 정보 기준 **아직 공포 전(공포·시행일 미정)** 입니다. 즉, 지금 시점에서는 0.9% 현행이 맞습니다.
  - 출처: 법제처 입법예고(공고 제2026-450호), 고용노동부 보도자료, 2026-12-23 제주투데이 기사(「2027 고용보험료 인상안…시행령 개정 전이라 미확정」).
- **출시 전에 국가법령정보센터(law.go.kr)에서 시행령 개정·공포 여부를 다시 확인**하세요.
  - 공포·시행이 확정됐다면:
    1. `www/index.html`에서 스위치 라벨/기본값(`sal-ei-proposed` 체크 여부)과 안내 문구("현행 0.9% · 입법예고안")를 수정
    2. `calcSalary`의 `eiRate` 기본값을 `0.010`으로 변경
    3. `store/store-listing.md`의 고용보험 안내 문구도 함께 수정
  - 공포되지 않았다면 그대로 두고, 출시 후에도 고용노동부 보도자료를 한 번 더 확인합니다.
- 함께 재확인하면 좋은 2027년 기준값(프로토타입 반영 내용):
  - 최저시급 10,700원 (월 209시간 2,236,300원)
  - 국민연금 5.0% (월 상한 659만 원)
  - 건강보험 3.595% (2027년 동결)
  - 장기요양보험 건보료의 13.90% (2026-12-22 국무회의 의결)

---

## 13. 문제 해결 (FAQ)

| 증상 | 원인 / 해결 |
| --- | --- |
| `npm install`에서 `EBADENGINE` | Node 24 미만. nvm-windows / nvm 등으로 Node 24 설치 후 다시 실행 |
| `npx cap` 명령을 못 찾음 | 프로젝트 루트(`package.json`이 있는 폴더)에서 실행했는지 확인. `npm install` 먼저 실행 |
| Android Studio Gradle sync 실패 (SDK 없음) | SDK Manager → Android SDK Platform 37, Build-Tools, Platform-Tools 설치. `local.properties`의 `sdk.dir` 확인 |
| Java 버전 오류 | JDK 21 사용. Android Studio → Settings → Build Tools → Gradle → Gradle JDK: 21 |
| 앱은 뜨는데 배너가 안 보임 | 인터넷 연결 확인, `AndroidManifest.xml`에 `APPLICATION_ID` 메타데이터가 `<application>` 안에 있는지 확인, Logcat `Ads` 태그 확인, 에뮬레이터는 Google Play 지원 이미지 사용 |
| 리워드 광고 버튼에서 "광고를 불러오지 못했어요" | 네트워크 문제 또는 광고 재고 없음(테스트 ID는 보통 즉시 로드). 잠시 후 재시도. AdMob 정책 위반 의심 시 계정 상태 확인 |
| 상세 명세서의 "파일로 저장"이 안 됨 | 네이티브 앱에서는 버튼이 숨겨지고 **텍스트 복사**를 사용합니다. 네이티브 파일 저장·공유가 꼭 필요하면 `@capacitor/filesystem` + `@capacitor/share` 플러그인을 추가해 `openStatement()`를 확장하세요. |
| 웹 브라우저에서 미리보기 스위치가 안 보임 | 정상입니다. 웹 브라우저에서만 보이고, 실제 앱에서는 네이티브 광고가 바로 표시됩니다. |
| 앱 내 데이터(입력값) 초기화 | Android 설정 → 앱 → 2027 급여 계산기 → 저장공간 → 데이터 삭제 |

---

## 14. 버전 확인 기록 (2026-12-25 KST, npm 레지스트리 조회)

| 패키지 | 최신 stable | 요구사항 |
| --- | --- | --- |
| `@capacitor/core` | 9.2.1 | Node >= 24 |
| `@capacitor/cli` | 9.2.1 | Node >= 24 |
| `@capacitor/android` | 9.2.1 | compileSdk 37 / minSdk 26 / Java 21 / AGP 9.4.1 |
| `@capacitor-community/admob` | 9.1.2 | Capacitor >= 9, Android API 26+, GMA Next-Gen 1.7.0, Node >= 24 |

- 확인 방법: `registry.npmjs.org`의 `dist-tags.latest` 조회.
- 이 환경에는 Node.js가 없어 `npm install`·`cap sync`·Gradle 빌드는 실행하지 못했습니다. 실제 빌드는 위 1~7단계를 PC에서 따라 하면 됩니다.
- 작성 시점의 최신 안정 버전이며, 출시 시점에 더 새 버전이 나왔을 수 있습니다. 같은 메이저(9.x) 안에서 `npm update`는 대체로 호환되지만, AdMob 플러그인은 Capacitor 메이저와 짝을 맞춰야 하므로 메이저를 넘길 때는 플러그인 README의 호환 표를 확인하세요.

---

## 15. 웹에서 먼저 확인하기 (선택)

Node 없이도 `www/index.html`을 Chrome 등에 열어 UI와 시뮬레이션 모드를 확인할 수 있습니다.

- 하단 안내: 웹에서는 `html.admob-web-sim` 클래스가 붙어 "애드몹 광고 자리 미리보기" 카드가 보입니다.
- 미리보기 스위치를 켜면 하단 배너 자리(56px)와 함께 본문 하단 여백이 늘어납니다.
- "광고 보고 상세 명세서 저장·공유"를 누르면 3초 카운트다운 시뮬레이션 후 명세서 모달이 열립니다.
- 실제 앱(네이티브)에서는 미리보기 카드가 숨겨지고, `window.SalaryAdMob`이 `@capacitor-community/admob`의 네이티브 메서드(`showBanner`, `prepareRewardVideoAd`, `showRewardVideoAd`, `requestConsentInfo`, `showConsentForm`, `initialize`)를 호출합니다.

---

## 16. (참고) 다음 단계로 확장할 수 있는 것

- **네이티브 파일 저장·공유**: `@capacitor/filesystem`, `@capacitor/share` 추가 → 명세서 HTML/PDF 파일 저장·공유
- **위젯/알림**: 최저시급 인상 알림 등
- **다국어**: 영어 스토어 등록 정보 추가
- **app-ads.txt**: AdMob 수익 보호를 위해 도메인을 확보하면 설정
