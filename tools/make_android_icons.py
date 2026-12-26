#!/usr/bin/env python3
"""2027 급여 계산기 — 그린 앱 아이콘 리소스 생성 스크립트 (개발용 · Pillow 필요).

CI(.github/workflows/build-android.yml)에서는 실행하지 않습니다.
이 스크립트로 미리 만들어 둔 결과물이 `android-res/` 이고, 빌드 중에는
`.github/scripts/inject_app_icon.py` 가 `android-res/` 를
`android/app/src/main/res/` 로 복사만 합니다 (러너에 Pillow 불필요).

입력
  store/icon-1024.png  — 원본 1024×1024 RGB (그린 배경 + 계산기 + 동전)

출력
  store/icon-512.png                                         — Google Play 스토어 등록용 512×512 RGB (투명 없음)
  android-res/mipmap-anydpi-v26/ic_launcher.xml              — adaptive icon (배경 @color + 전경 @mipmap)
  android-res/mipmap-anydpi-v26/ic_launcher_round.xml
  android-res/values/ic_launcher_background.xml              — 배경색(이미지 가장자리 평균 그린)
  android-res/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/
      ic_launcher.png            — 레거시 아이콘 (둥근 사각형, 48·72·96·144·192px)
      ic_launcher_round.png      — 레거시 원형 아이콘 (48·72·96·144·192px)
      ic_launcher_foreground.png — adaptive 전경 (108dp 캔버스: 108·162·216·324·432px)

사용법
  python3 tools/make_android_icons.py
"""
from __future__ import annotations

import math
from collections import deque
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "store" / "icon-1024.png"
STORE_512 = ROOT / "store" / "icon-512.png"
RES_OUT = ROOT / "android-res"

DENSITIES = {
    "mdpi": 1.0,
    "hdpi": 1.5,
    "xhdpi": 2.0,
    "xxhdpi": 3.0,
    "xxxhdpi": 4.0,
}

# Adaptive icon: 108dp 캔버스, 런처가 보여 주는 영역은 가운데 72dp 원(반지름 36dp),
# 어떤 마스크에도 잘리지 않는 안전 영역은 지름 66dp(반지름 33dp).
ADAPTIVE_CANVAS_DP = 108.0
SAFE_RADIUS_DP = 31.0   # 아트워크 외접원 반지름을 이 값에 맞춤 (안전 영역 33dp 안쪽 + 여유 2dp)
FG_MASTER_PX = 1080     # 10px / dp 마스터
EDGE_INSET_PX = 3       # 테두리 확장에 쓰는 가장자리 줄 — 원본 모서리의 튀는 픽셀(1개) 회피

# 레거시 아이콘(Android 7 이하·일부 실행기) — Android Studio 기본 템플릿과 비슷한 여백·둥근 모서리
LEGACY_FILL = 0.90      # 캔버스 대비 둥근 사각형 변 길이 비율
LEGACY_RADIUS = 0.22    # 둥근 모서리 반지름 (사각형 변 길이 대비)
ROUND_FILL = 0.94       # 원형 아이콘 지름 비율

ADAPTIVE_XML = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
</adaptive-icon>
"""

BACKGROUND_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">{color}</color>
</resources>
"""


def _is_background_pixel(r: int, g: int, b: int) -> bool:
    """그린 배경(그라데이션) 판별. 계산기(흰색·회색)와 동전(금색)은 해당 안 됨."""
    return g > r + 35 and g > b + 12


def find_art_circle(src: Image.Image) -> tuple[float, float, float]:
    """테두리에서 배경(그린)을 flood fill 로 지우고, 남은 아트워크의
    최소 외접원(center_x, center_y, radius)을 원본 픽셀 좌표로 돌려준다."""
    rgb = src.convert("RGB")
    w, h = rgb.size
    px = rgb.load()

    seen = bytearray(w * h)
    dq: deque[tuple[int, int]] = deque()

    def push(x: int, y: int) -> None:
        i = y * w + x
        if not seen[i]:
            r, g, b = px[x, y]
            if _is_background_pixel(r, g, b):
                seen[i] = 1
                dq.append((x, y))

    for x in range(w):
        push(x, 0)
        push(x, h - 1)
    for y in range(h):
        push(0, y)
        push(w - 1, y)

    while dq:
        x, y = dq.popleft()
        if x > 0:
            push(x - 1, y)
        if x < w - 1:
            push(x + 1, y)
        if y > 0:
            push(x, y - 1)
        if y < h - 1:
            push(x, y + 1)

    art = [(x, y) for y in range(h) for x in range(w) if not seen[y * w + x]]
    if not art:
        raise SystemExit("아트워크(계산기·동전) 영역을 찾지 못했습니다.")

    # convex hull (monotonic chain)
    pts = sorted(set(art))

    def cross(o: tuple[int, int], a: tuple[int, int], b: tuple[int, int]) -> int:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[int, int]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[tuple[int, int]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = [tuple(map(float, p)) for p in lower[:-1] + upper[:-1]]

    # 최소 외접원 — 볼록 껍질 점들로 쌍/세 점 조합 탐색 (껍질 ~50점이라 충분히 빠름)
    def covers(cx: float, cy: float, r: float) -> bool:
        r2 = (r + 1e-6) ** 2
        return all((x - cx) ** 2 + (y - cy) ** 2 <= r2 for x, y in hull)

    best = (0.0, 0.0, float("inf"))
    n = len(hull)
    for i in range(n):
        x1, y1 = hull[i]
        for j in range(i + 1, n):
            x2, y2 = hull[j]
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            r = math.hypot(x1 - cx, y1 - cy)
            if r < best[2] and covers(cx, cy, r):
                best = (cx, cy, r)
    for i in range(n):
        x1, y1 = hull[i]
        for j in range(i + 1, n):
            x2, y2 = hull[j]
            for k in range(j + 1, n):
                x3, y3 = hull[k]
                d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
                if abs(d) < 1e-9:
                    continue
                a1, a2, a3 = x1 * x1 + y1 * y1, x2 * x2 + y2 * y2, x3 * x3 + y3 * y3
                cx = (a1 * (y2 - y3) + a2 * (y3 - y1) + a3 * (y1 - y2)) / d
                cy = (a1 * (x3 - x2) + a2 * (x1 - x3) + a3 * (x2 - x1)) / d
                r = math.hypot(x1 - cx, y1 - cy)
                if r < best[2] and covers(cx, cy, r):
                    best = (cx, cy, r)
    return best


def make_foreground_master(src: Image.Image, cx: float, cy: float, art_r: float) -> Image.Image:
    """108dp 캔버스를 채우는 전경 마스터.

    아트워크 외접원이 반지름 SAFE_RADIUS_DP 가 되도록 원본을 축소·중앙 정렬하고,
    원본 사각형 바깥(캔버스 여백)은 가장자리 픽셀을 이어 붙여(edge extend)
    초록 그라데이션이 이음매 없이 계속되게 한다. → 런처 마스크 모양과 무관하게
    전체가 초록으로 꽉 찬 아이콘이 되고, 계산기+동전은 안전 영역 안에 들어온다.
    """
    w, h = src.size
    px_per_dp = FG_MASTER_PX / ADAPTIVE_CANVAS_DP          # 10 px/dp
    dp_per_src_px = SAFE_RADIUS_DP / art_r
    # 가장자리 3px 을 잘라낸 영역으로 축소 → 확장에 쓸 테두리 줄이 깨끗함
    inset = EDGE_INSET_PX
    work = src.crop((inset, inset, w - inset, h - inset))
    scaled_size = round(work.width * dp_per_src_px * px_per_dp)  # ~841px
    scaled = work.resize((scaled_size, scaled_size), Image.LANCZOS)

    ox = round(FG_MASTER_PX / 2 - (cx - inset) * dp_per_src_px * px_per_dp)
    oy = round(FG_MASTER_PX / 2 - (cy - inset) * dp_per_src_px * px_per_dp)

    canvas = Image.new("RGB", (FG_MASTER_PX, FG_MASTER_PX))
    canvas.paste(scaled, (ox, oy))

    right_w = FG_MASTER_PX - ox - scaled_size
    bottom_h = FG_MASTER_PX - oy - scaled_size
    if ox > 0:  # 왼쪽 — 첫 열 확장
        strip = scaled.crop((0, 0, 1, scaled_size)).resize((ox, scaled_size), Image.BILINEAR)
        canvas.paste(strip, (0, oy))
    if right_w > 0:  # 오른쪽 — 마지막 열 확장
        strip = scaled.crop((scaled_size - 1, 0, scaled_size, scaled_size)).resize(
            (right_w, scaled_size), Image.BILINEAR
        )
        canvas.paste(strip, (ox + scaled_size, oy))
    if oy > 0:  # 위 — 첫 행 확장
        strip = scaled.crop((0, 0, scaled_size, 1)).resize((scaled_size, oy), Image.BILINEAR)
        canvas.paste(strip, (ox, 0))
    if bottom_h > 0:  # 아래 — 마지막 행 확장
        strip = scaled.crop((0, scaled_size - 1, scaled_size, scaled_size)).resize(
            (scaled_size, bottom_h), Image.BILINEAR
        )
        canvas.paste(strip, (ox, oy + scaled_size))
    # 네 모서리 — 모서리 주변 6×6 픽셀의 중앙값(노이즈 제거)으로 채움
    def corner_color(x0: int, y0: int) -> tuple[int, int, int]:
        block = scaled.crop((x0, y0, x0 + 6, y0 + 6))
        px = block.load()
        data = [px[x, y] for y in range(6) for x in range(6)]
        return tuple(round(median(c[i] for c in data)) for i in range(3))  # type: ignore[return-value]

    corners = [
        (0, 0, ox, oy, corner_color(0, 0)),
        (ox + scaled_size, 0, right_w, oy, corner_color(scaled_size - 6, 0)),
        (0, oy + scaled_size, ox, bottom_h, corner_color(0, scaled_size - 6)),
        (ox + scaled_size, oy + scaled_size, right_w, bottom_h,
         corner_color(scaled_size - 6, scaled_size - 6)),
    ]
    for rx, ry, cw, ch, color in corners:
        if cw > 0 and ch > 0:
            canvas.paste(Image.new("RGB", (cw, ch), color), (rx, ry))
    return canvas


def ring_average(im: Image.Image, width: int = 3) -> tuple[int, int, int]:
    """가장자리 width px 테두리의 평균 색."""
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    total = [0, 0, 0]
    n = 0
    for y in range(h):
        for x in list(range(0, width)) + list(range(w - width, w)):
            c = px[x, y]
            total[0] += c[0]
            total[1] += c[1]
            total[2] += c[2]
            n += 1
    for x in range(width, w - width):
        for y in list(range(0, width)) + list(range(h - width, h)):
            c = px[x, y]
            total[0] += c[0]
            total[1] += c[1]
            total[2] += c[2]
            n += 1
    return (round(total[0] / n), round(total[1] / n), round(total[2] / n))


def render_legacy(src: Image.Image, size: int, round_icon: bool) -> Image.Image:
    """레거시 아이콘 1개 (RGBA, 바깥 투명). 마스크만 4배 슈퍼샘플링해 모서리를 매끄럽게."""
    fill = ROUND_FILL if round_icon else LEGACY_FILL
    s = int(round(size * fill))
    off = (size - s) // 2
    art = src.resize((s, s), Image.LANCZOS).convert("RGBA")

    ss = 4
    big = Image.new("L", (size * ss, size * ss), 0)
    d = ImageDraw.Draw(big)
    o, s_big = off * ss, s * ss
    box = (o, o, o + s_big - 1, o + s_big - 1)
    if round_icon:
        d.ellipse(box, fill=255)
    else:
        d.rounded_rectangle(box, radius=int(round(s_big * LEGACY_RADIUS)), fill=255)
    mask = big.resize((size, size), Image.LANCZOS)

    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    layer.paste(art, (off, off))
    layer.putalpha(mask)
    return layer


def main() -> int:
    if not SRC.is_file():
        raise SystemExit(f"원본 아이콘이 없습니다: {SRC}")
    src = Image.open(SRC).convert("RGB")
    if src.size != (1024, 1024):
        raise SystemExit(f"원본은 1024×1024 여야 합니다: {src.size}")

    # 1) Play 스토어 등록용 512×512 RGB (투명 없음)
    STORE_512.parent.mkdir(parents=True, exist_ok=True)
    src.resize((512, 512), Image.LANCZOS).convert("RGB").save(
        STORE_512, format="PNG", optimize=True
    )

    # 2) 아트워크 외접원 → adaptive 전경 마스터
    cx, cy, art_r = find_art_circle(src)
    fg_master = make_foreground_master(src, cx, cy, art_r)
    bg = ring_average(fg_master)
    bg_hex = "#%02X%02X%02X" % bg
    print(f"아트워크 외접원: center=({cx:.1f}, {cy:.1f}) r={art_r:.1f}px")
    print(f"adaptive 배경색(가장자리 평균): {bg_hex} rgb{bg}")

    # 3) android-res/ 출력
    (RES_OUT / "mipmap-anydpi-v26").mkdir(parents=True, exist_ok=True)
    (RES_OUT / "values").mkdir(parents=True, exist_ok=True)
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        (RES_OUT / "mipmap-anydpi-v26" / name).write_text(ADAPTIVE_XML, encoding="utf-8")
    (RES_OUT / "values" / "ic_launcher_background.xml").write_text(
        BACKGROUND_XML.format(color=bg_hex), encoding="utf-8"
    )

    fg_rgba = fg_master.convert("RGBA")
    for density, factor in DENSITIES.items():
        folder = RES_OUT / f"mipmap-{density}"
        folder.mkdir(parents=True, exist_ok=True)
        legacy = int(round(48 * factor))
        fg = int(round(ADAPTIVE_CANVAS_DP * factor))  # 48*... 과 무관: 108·162·216·324·432

        render_legacy(src, legacy, round_icon=False).save(
            folder / "ic_launcher.png", format="PNG", optimize=True
        )
        render_legacy(src, legacy, round_icon=True).save(
            folder / "ic_launcher_round.png", format="PNG", optimize=True
        )
        fg_rgba.resize((fg, fg), Image.LANCZOS).save(
            folder / "ic_launcher_foreground.png", format="PNG", optimize=True
        )
        print(f"  mipmap-{density}: ic_launcher {legacy}px, round {legacy}px, foreground {fg}px")

    print("완료:")
    print(" ", STORE_512.relative_to(ROOT))
    for p in sorted(RES_OUT.rglob("*")):
        if p.is_file():
            print(" ", p.relative_to(ROOT), f"({p.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
