# 2027 급여 계산기 (Android)

2027년 기준 최저시급·보험료율로 월 실수령액, 가산수당, 연차수당을 계산해 주는 무료 도구 앱입니다.
**Capacitor 9.2.1 + `@capacitor-community/admob` 9.1.2**로 만든 Android 패키지입니다.

- 앱 ID: `com.parkjs.salarycalc2027`
- 웹 화면: `www/index.html` (+ `www/admob-bridge.js`)
- 개인정보처리방침: <https://parkjs1109.github.io/salary-calc-2027-/> (GitHub Pages · `docs/`)
- 상세 출시 가이드: [`README-출시가이드.md`](README-출시가이드.md)

## 폴더 구성

```text
www/                        앱 웹 화면 (Capacitor webDir)
android-snippets/           AndroidManifest.xml 에 넣을 AdMob 스니펫
store/                      개인정보처리방침 HTML · 스토어 등록 문구
docs/                       GitHub Pages 게시용 개인정보처리방침 (index.html)
.github/workflows/          Android 클라우드 빌드 (GitHub Actions)
.github/scripts/            빌드 중 AndroidManifest.xml 에 AdMob 앱 ID 주입
```

## 클라우드 빌드 (GitHub Actions)

워크플로 정의는 `ci/build-android.yml` 에 있습니다. GitHub 웹 편집기에서 이 내용을
`.github/workflows/build-android.yml` 로 추가해 두면 `main` 브랜치에 push 하거나
**Actions → Build Android (APK / AAB) → Run workflow** 로 실행할 때
다음이 자동으로 만들어집니다.

1. Node.js 24 · Java 21 (Temurin) · Android SDK 준비
2. `npm install` → `npx cap add android`(없을 때) → `npx cap sync android`
3. `android/app/src/main/AndroidManifest.xml` 에 AdMob 앱 ID(`ca-app-pub-…~…`)와 네트워크 권한 주입
4. `./gradlew assembleDebug bundleRelease`
5. 결과물을 Actions 실행 페이지의 **Artifacts** 로 업로드
   - `app-debug.apk` — 테스트 설치용
   - `app-release-unsigned.aab` — 서명 전 릴리스 번들 (업로드 전 서명 필요)

> 서명 키(keystore)와 비밀번호는 이 저장소에 올리지 않습니다(`.gitignore` 에 `*.jks`, `*.keystore`, `keystore.properties`).
> 나중에 서명된 AAB를 자동으로 만들려면 GitHub 저장소의 **Settings → Secrets and variables → Actions** 에
> 키스토어 관련 값을 Secrets 로 등록하고 빌드 단계를 확장하면 됩니다.

## 앱 아이콘·광고 ID 등 출시 전 체크리스트

[`README-출시가이드.md`](README-출시가이드.md) 11장을 참고하세요.
AdMob ID 3개(앱 ID `ca-app-pub-5175436673611927~5488918676`, 배너 `…/1657484879`, 보상형 `…/4774602800`)는
`www/admob-bridge.js` 와 `android-snippets/AndroidManifest.meta.xml` 에 반영되어 있습니다.

## 웹에서 미리 보기

`www/index.html` 을 브라우저로 열면 AdMob 은 시뮬레이션 모드로 동작합니다.
