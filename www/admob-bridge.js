/*!
 * admob-bridge.js — 2027 급여 계산기 AdMob 브리지
 * ---------------------------------------------------------------------------
 * - Capacitor 네이티브(Android WebView) 환경에서는 @capacitor-community/admob
 *   플러그인의 네이티브 메서드(showBanner, prepareRewardVideoAd, showRewardVideoAd,
 *   initialize, requestConsentInfo …)를 Capacitor 브리지로 직접 호출합니다.
 *   (번들러 없이 www/ 정적 파일만으로 동작하도록 window.Capacitor.nativePromise /
 *    addListener 를 사용. Capacitor.Plugins.AdMob 이 이미 등록돼 있으면 그것을 우선 사용)
 * - 일반 웹 브라우저에서 열면 '시뮬레이션 모드'로 동작해서
 *   배너 자리 미리보기·보상형 광고 흐름을 에러 없이 테스트할 수 있습니다.
 *
 * 공개 API: window.SalaryAdMob
 *   - init()                 : 초기화(자동 호출됨, 여러 번 불러도 안전)
 *   - showBanner() / hideBanner() / removeBanner()
 *   - showRewarded()         : Promise<{ rewarded, reason?, reward?, simulated? }>
 *   - setPreview(boolean)    : 웹 시뮬레이션 모드에서만 배너 자리 미리보기 on/off
 *   - mode                   : 'native' | 'web-sim' | 'native-unavailable'
 *   - isNative               : boolean
 *   - config                 : 테스트/실제 ID 설정값(읽기 전용으로만 사용)
 * ---------------------------------------------------------------------------
 */
(function () {
  'use strict';

  // ═══════════════════════════════════════════════════════════════════════
  // [적용 완료] 본인 AdMob 콘솔 값으로 교체됨 (2026-12-25)
  //   APP_ID      : AdMob > 앱 > 앱 설정 > 앱 ID  (AndroidManifest.xml 메타데이터에도 반영됨)
  //   BANNER_ID   : AdMob > 광고 단위 > 배너 (하단 고정 배너)
  //   REWARDED_ID : AdMob > 광고 단위 > 보상형 (상세 명세서 저장·공유 해금)
  // ※ 개발 기기에서 직접 테스트할 때는 본인 광고를 실수로 클릭하지 않도록
  //   Google 공식 테스트 광고 단위나 AdMob 콘솔의 '테스트 기기' 등록을 사용하세요.
  // ═══════════════════════════════════════════════════════════════════════
  var CONFIG = {
    APP_ID: 'ca-app-pub-5175436673611927~5488918676',        // 실제 AdMob 앱 ID
    BANNER_ID: 'ca-app-pub-5175436673611927/1657484879',     // 실제 배너 광고 단위 ID
    REWARDED_ID: 'ca-app-pub-5175436673611927/4774602800',   // 실제 보상형 광고 단위 ID
    USING_TEST_IDS: false,      // 실제 ID 적용 완료
    BANNER_SPACE_PX: 56,        // 배너 로드 전 하단에 비워 둘 공간(논리 px). 로드되면 실제 높이로 갱신
    SIM_REWARD_SECONDS: 3       // 웹 시뮬레이션 모드에서 보상형 광고를 보여 주는 시간(초)
  };

  var state = {
    mode: 'web-sim',            // 'native' | 'web-sim' | 'native-unavailable'
    initialized: false,
    initPromise: null,
    bannerShown: false,
    rewardedBusy: false,
    nativeApi: null
  };

  function log() {
    try {
      console.log.apply(console, ['[SalaryAdMob]'].concat(Array.prototype.slice.call(arguments)));
    } catch (e) { /* 무시 */ }
  }

  function warn() {
    try {
      console.warn.apply(console, ['[SalaryAdMob]'].concat(Array.prototype.slice.call(arguments)));
    } catch (e) { /* 무시 */ }
  }

  function isNativePlatform() {
    try {
      return !!(window.Capacitor &&
        typeof window.Capacitor.isNativePlatform === 'function' &&
        window.Capacitor.isNativePlatform());
    } catch (e) {
      return false;
    }
  }

  // Capacitor 네이티브 브리지에서 AdMob 플러그인 호출 래퍼를 만든다.
  function getNativeApi() {
    if (state.nativeApi) return state.nativeApi;
    var cap = window.Capacitor;
    if (!cap) return null;

    // 1) 다른 코드가 @capacitor-community/admob 을 이미 등록한 경우
    if (cap.Plugins && cap.Plugins.AdMob && typeof cap.Plugins.AdMob.showBanner === 'function') {
      var plugin = cap.Plugins.AdMob;
      state.nativeApi = {
        call: function (method, options) {
          try {
            return Promise.resolve(plugin[method](options || {}));
          } catch (err) {
            return Promise.reject(err);
          }
        },
        addListener: function (eventName, callback) {
          try {
            return Promise.resolve(plugin.addListener(eventName, callback));
          } catch (err) {
            return Promise.resolve({ remove: function () {} });
          }
        }
      };
      return state.nativeApi;
    }

    // 2) Capacitor 9 네이티브 브리지의 저수준 호출을 직접 사용
    //    (플러그인 메서드 이름은 @capacitor-community/admob Android 의 @PluginMethod 와 동일)
    if (typeof cap.nativePromise === 'function') {
      state.nativeApi = {
        call: function (method, options) {
          return cap.nativePromise('AdMob', method, options || {});
        },
        addListener: function (eventName, callback) {
          if (typeof cap.addListener === 'function') {
            return Promise.resolve(cap.addListener('AdMob', eventName, callback));
          }
          return Promise.resolve({ remove: function () {} });
        }
      };
      return state.nativeApi;
    }
    return null;
  }

  // 하단 배너가 차지하는 높이(논리 px)를 CSS 변수로 반영 → .wrap 하단 여백이 자동으로 조정됨
  function setBannerSpace(px) {
    var v = Math.max(0, Number(px) || 0);
    try {
      document.documentElement.style.setProperty('--admob-banner-space', v + 'px');
    } catch (e) { /* 무시 */ }
    try {
      document.dispatchEvent(new CustomEvent('salaryadmob:bannersize', { detail: { height: v } }));
    } catch (e) { /* 무시 */ }
  }

  function wait(ms) {
    return new Promise(function (resolve) { setTimeout(resolve, ms); });
  }

  // ── 네이티브: 동의 → 초기화 → 배너 ────────────────────────────────────
  function startNative(api) {
    state.mode = 'native';
    setBannerSpace(CONFIG.BANNER_SPACE_PX);

    // 배너 높이가 정해지면 웹 콘텐츠 하단 여백을 그만큼 비워 배너가 내용을 가리지 않게 함
    api.addListener('bannerAdSizeChanged', function (size) {
      if (size && typeof size.height === 'number') setBannerSpace(size.height);
    });
    api.addListener('bannerAdLoaded', function () { log('banner loaded'); });
    api.addListener('bannerAdFailedToLoad', function (err) { warn('banner failed to load', err); });

    var consentReady = api.call('requestConsentInfo', {})
      .then(function (info) {
        // EEA 등 동의가 필요한 지역에서만 폼이 뜬다 (한국은 보통 NOT_REQUIRED)
        if (info && info.isConsentFormAvailable && info.status === 'REQUIRED') {
          return api.call('showConsentForm', {});
        }
        return info;
      })
      .then(function (info) {
        return { canRequestAds: !info || info.canRequestAds !== false };
      })
      .catch(function (err) {
        warn('consent info failed; continuing', err);
        return { canRequestAds: true };
      });

    return consentReady.then(function (consent) {
      if (!consent.canRequestAds) {
        log('consent not ready — ads will not be requested');
        setBannerSpace(0);
        return;
      }
      // initialize() 는 웹뷰/네이티브 뷰가 준비되기 전에는 실패할 수 있어 한 번 재시도한다
      return api.call('initialize', {})
        .catch(function (err) {
          warn('AdMob initialize failed; retrying once', err);
          return wait(1200).then(function () { return api.call('initialize', {}); });
        })
        .then(function () {
          return showNativeBanner(api);
        });
    }).catch(function (err) {
      warn('AdMob init failed', err);
      state.mode = 'native-unavailable';
      setBannerSpace(0);
    });
  }

  function showNativeBanner(api) {
    var options = {
      adId: CONFIG.BANNER_ID,
      adSize: 'ADAPTIVE_BANNER',
      position: 'BOTTOM_CENTER',
      margin: 0
    };
    // USING_TEST_IDS=true 이면 공식 테스트 광고 단위 ID라 isTesting 옵션 없이도 테스트 광고가 표시됨.
    // 실제 ID로 바꾼 뒤 개발 기기에서 테스트할 때만 options.isTesting = true 를 잠깐 켜세요.
    return api.call('showBanner', options).then(function () {
      state.bannerShown = true;
      setBannerSpace(CONFIG.BANNER_SPACE_PX);
    });
  }

  // ── 웹 브라우저: 시뮬레이션 모드 ──────────────────────────────────────
  function startWebSimulation() {
    state.mode = 'web-sim';
    try {
      document.documentElement.classList.add('admob-web-sim');
    } catch (e) { /* 무시 */ }
  }

  function setPreview(enabled) {
    if (state.mode !== 'web-sim') return false;
    var on = !!enabled;
    try {
      document.documentElement.classList.toggle('admob-preview-on', on);
    } catch (e) { /* 무시 */ }
    var slot = document.getElementById('admob-banner-slot');
    if (slot) slot.classList.toggle('show', on);
    setBannerSpace(on ? CONFIG.BANNER_SPACE_PX : 0);
    return true;
  }

  function showSimulatedReward() {
    return new Promise(function (resolve) {
      var total = Math.max(1, Math.round(CONFIG.SIM_REWARD_SECONDS));
      var left = total;
      var done = false;

      var overlay = document.createElement('div');
      overlay.setAttribute('role', 'dialog');
      overlay.setAttribute('aria-label', '보상형 광고 시뮬레이션');
      overlay.style.cssText = 'position:fixed;inset:0;z-index:200;background:rgba(0,0,0,.78);display:flex;align-items:center;justify-content:center;padding:20px;font-family:Pretendard,system-ui,-apple-system,sans-serif;';
      overlay.innerHTML =
        '<div style="width:100%;max-width:360px;background:#1B1D22;color:#F4F5F7;border-radius:20px;padding:22px;text-align:center;display:flex;flex-direction:column;gap:12px;box-sizing:border-box;">' +
          '<div style="font-size:12px;font-weight:700;letter-spacing:.06em;color:#FBBF24;">보상형 광고 · 웹 시뮬레이션</div>' +
          '<div style="font-size:18px;font-weight:700;">광고 시청 중… <span data-count>' + total + '</span>초</div>' +
          '<div style="font-size:13px;line-height:1.55;opacity:.78;">실제 앱에서는 이 자리에 Google AdMob 리워드 광고가 재생됩니다.<br>끝까지 시청하면 상세 명세서가 열려요.</div>' +
          '<button type="button" data-cancel style="appearance:none;border:0;min-height:44px;border-radius:12px;background:rgba(255,255,255,.12);color:#F4F5F7;font-family:inherit;font-size:14px;font-weight:700;cursor:pointer;">광고 건너뛰기 (보상 없음)</button>' +
        '</div>';
      document.body.appendChild(overlay);

      var countEl = overlay.querySelector('[data-count]');
      var cancelBtn = overlay.querySelector('[data-cancel]');

      function finish(rewarded, reason) {
        if (done) return;
        done = true;
        clearInterval(timer);
        if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
        if (rewarded) {
          resolve({ rewarded: true, simulated: true, reward: { type: 'statement', amount: 1 } });
        } else {
          resolve({ rewarded: false, simulated: true, reason: reason });
        }
      }

      var timer = setInterval(function () {
        left -= 1;
        if (left <= 0) {
          finish(true);
          return;
        }
        if (countEl) countEl.textContent = String(left);
      }, 1000);

      cancelBtn.addEventListener('click', function () { finish(false, 'cancelled'); });
    });
  }

  // ── 네이티브: 보상형 광고 ─────────────────────────────────────────────
  function showNativeReward(api) {
    if (state.mode === 'native-unavailable' || !api) {
      return Promise.resolve({ rewarded: false, reason: 'unavailable' });
    }
    var options = { adId: CONFIG.REWARDED_ID };
    return api.call('prepareRewardVideoAd', options)
      .then(function () {
        return api.call('showRewardVideoAd', { adId: CONFIG.REWARDED_ID });
      })
      .then(function (reward) {
        // showRewardVideoAd() 는 보상을 획득한 뒤에만 resolve 된다
        return { rewarded: true, reward: reward || { type: 'statement', amount: 1 } };
      })
      .catch(function (err) {
        var code = '';
        try {
          code = String((err && (err.code || err.message)) || '');
        } catch (e) { code = ''; }
        if (code.toUpperCase().indexOf('CANCEL') !== -1) {
          return { rewarded: false, reason: 'cancelled' };
        }
        warn('rewarded ad failed', err);
        return { rewarded: false, reason: 'error' };
      });
  }

  function showRewarded() {
    if (state.rewardedBusy) {
      return Promise.resolve({ rewarded: false, reason: 'busy' });
    }
    state.rewardedBusy = true;

    var run;
    if (!isNativePlatform()) {
      run = showSimulatedReward();
    } else {
      run = init().then(function () {
        return showNativeReward(state.nativeApi ? getNativeApi() : null);
      });
    }

    return run.then(function (res) {
      state.rewardedBusy = false;
      return res;
    }, function (err) {
      state.rewardedBusy = false;
      warn('showRewarded failed', err);
      return { rewarded: false, reason: 'error' };
    });
  }

  // ── 배너 제어 ────────────────────────────────────────────────────────
  function showBanner() {
    if (!isNativePlatform()) {
      setPreview(true);
      return Promise.resolve(true);
    }
    var api = getNativeApi();
    if (!api || state.mode === 'native-unavailable') {
      return Promise.resolve(false);
    }
    return showNativeBanner(api).then(function () { return true; }, function (err) {
      warn('showBanner failed', err);
      return false;
    });
  }

  function hideBanner() {
    if (!isNativePlatform()) {
      setPreview(false);
      return Promise.resolve(true);
    }
    var api = getNativeApi();
    if (!api) return Promise.resolve(false);
    return api.call('hideBanner', {}).then(function () {
      state.bannerShown = false;
      setBannerSpace(0);
      return true;
    }, function (err) {
      warn('hideBanner failed', err);
      return false;
    });
  }

  function removeBanner() {
    if (!isNativePlatform()) {
      setPreview(false);
      return Promise.resolve(true);
    }
    var api = getNativeApi();
    if (!api) return Promise.resolve(false);
    return api.call('removeBanner', {}).then(function () {
      state.bannerShown = false;
      setBannerSpace(0);
      return true;
    }, function (err) {
      warn('removeBanner failed', err);
      return false;
    });
  }

  // ── 초기화 ───────────────────────────────────────────────────────────
  function init() {
    if (state.initPromise) return state.initPromise;
    state.initPromise = new Promise(function (resolve) {
      var native = isNativePlatform();
      if (!native) {
        startWebSimulation();
        state.initialized = true;
        log('web simulation mode ready');
        resolve(state.mode);
        return;
      }
      var api = getNativeApi();
      if (!api) {
        state.mode = 'native-unavailable';
        state.initialized = true;
        setBannerSpace(0);
        warn('Capacitor native bridge found, but AdMob plugin API is unavailable');
        resolve(state.mode);
        return;
      }
      startNative(api).then(function () {
        state.initialized = true;
        log('native AdMob ready (' + state.mode + ')');
        resolve(state.mode);
      });
    });
    return state.initPromise;
  }

  var SalaryAdMob = {
    config: CONFIG,
    init: init,
    showBanner: showBanner,
    hideBanner: hideBanner,
    removeBanner: removeBanner,
    showRewarded: showRewarded,
    setPreview: setPreview
  };
  try {
    Object.defineProperty(SalaryAdMob, 'mode', { get: function () { return state.mode; }, enumerable: true });
    Object.defineProperty(SalaryAdMob, 'isNative', { get: function () { return state.mode === 'native'; }, enumerable: true });
  } catch (e) {
    SalaryAdMob.mode = state.mode;
    SalaryAdMob.isNative = state.mode === 'native';
  }
  window.SalaryAdMob = SalaryAdMob;

  // 스크립트 로드 직후: 웹이면 바로 시뮬레이션 클래스 적용, 네이티브는 DOM 준비 후 초기화
  if (!isNativePlatform()) {
    startWebSimulation();
    state.initialized = true;
  } else {
    state.mode = 'native';
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', function () { setTimeout(init, 250); });
    } else {
      setTimeout(init, 250);
    }
  }
})();
