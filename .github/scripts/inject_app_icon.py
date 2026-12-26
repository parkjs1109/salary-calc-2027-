#!/usr/bin/env python3
"""Apply the pre-rendered green app icon (android-res/) to the Capacitor Android project.

Why this exists
  The workflow `.github/workflows/build-android.yml` cannot be edited from this
  environment (the token has no `workflows` permission), so no dedicated workflow step
  can be added. The existing workflow already runs
  `python3 .github/scripts/inject_admob_meta.py` on every build, right after
  `npx cap add android` / `npx cap sync android` and before Gradle; that script calls
  this module at the end.

What it does (stdlib only — no Pillow / ImageMagick needed on the runner)
  1. Copies every file under `android-res/` into `android/app/src/main/res/` (same
     relative path), overwriting the Capacitor template's default launcher icons:
       - mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher.png        (legacy square)
       - mipmap-*/ic_launcher_round.png                                 (legacy round)
       - mipmap-*/ic_launcher_foreground.png                            (adaptive foreground, 108dp canvas)
       - mipmap-anydpi-v26/ic_launcher.xml, ic_launcher_round.xml       (adaptive icon)
       - values/ic_launcher_background.xml                              (green background color)
  2. Verifies the result: files exist, PNG signature + exact expected pixel sizes read
     from the PNG IHDR header, and the adaptive icon XML / background color reference
     each other. Any mismatch exits non-zero so a broken icon never ships silently.

Idempotent: running it again just copies the same files over again.
"""
from __future__ import annotations

import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "android-res"
RES = ROOT / "android" / "app" / "src" / "main" / "res"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

EXPECTED_PNG: dict[str, tuple[int, int]] = {
    "mipmap-mdpi/ic_launcher.png": (48, 48),
    "mipmap-mdpi/ic_launcher_round.png": (48, 48),
    "mipmap-mdpi/ic_launcher_foreground.png": (108, 108),
    "mipmap-hdpi/ic_launcher.png": (72, 72),
    "mipmap-hdpi/ic_launcher_round.png": (72, 72),
    "mipmap-hdpi/ic_launcher_foreground.png": (162, 162),
    "mipmap-xhdpi/ic_launcher.png": (96, 96),
    "mipmap-xhdpi/ic_launcher_round.png": (96, 96),
    "mipmap-xhdpi/ic_launcher_foreground.png": (216, 216),
    "mipmap-xxhdpi/ic_launcher.png": (144, 144),
    "mipmap-xxhdpi/ic_launcher_round.png": (144, 144),
    "mipmap-xxhdpi/ic_launcher_foreground.png": (324, 324),
    "mipmap-xxxhdpi/ic_launcher.png": (192, 192),
    "mipmap-xxxhdpi/ic_launcher_round.png": (192, 192),
    "mipmap-xxxhdpi/ic_launcher_foreground.png": (432, 432),
    "mipmap-anydpi-v26/ic_launcher.xml": (0, 0),
    "mipmap-anydpi-v26/ic_launcher_round.xml": (0, 0),
    "values/ic_launcher_background.xml": (0, 0),
}


def png_size(path: Path) -> tuple[int, int]:
    """Return (width, height) from the PNG IHDR chunk; raise if not a PNG."""
    with path.open("rb") as fh:
        head = fh.read(24)
    if len(head) < 24 or head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise ValueError(f"not a PNG file: {path}")
    w, h = struct.unpack(">II", head[16:24])
    return int(w), int(h)


def main() -> int:
    if not SRC.is_dir():
        raise SystemExit(f"Missing icon source folder: {SRC}")
    if not RES.is_dir():
        raise SystemExit(f"Missing Android res folder: {RES} (did `npx cap add android` run?)")

    # 1) Source tree must match the manifest of expected files exactly.
    source_files = sorted(
        p.relative_to(SRC).as_posix() for p in SRC.rglob("*") if p.is_file()
    )
    missing_src = sorted(set(EXPECTED_PNG) - set(source_files))
    unexpected_src = sorted(set(source_files) - set(EXPECTED_PNG))
    if missing_src:
        raise SystemExit(f"android-res/ is missing files: {missing_src}")
    if unexpected_src:
        raise SystemExit(f"android-res/ has unexpected files: {unexpected_src}")

    # 2) Copy everything over the template's default icons.
    copied = 0
    for rel in source_files:
        src_file = SRC / rel
        dst_file = RES / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_file, dst_file)
        copied += 1

    # 3) Verify what landed in res/.
    problems: list[str] = []
    for rel, (exp_w, exp_h) in EXPECTED_PNG.items():
        dst_file = RES / rel
        if not dst_file.is_file() or dst_file.stat().st_size == 0:
            problems.append(f"missing/empty after copy: {rel}")
            continue
        if exp_w:
            try:
                got = png_size(dst_file)
            except ValueError as exc:
                problems.append(str(exc))
                continue
            if got != (exp_w, exp_h):
                problems.append(f"{rel}: size {got} != expected {(exp_w, exp_h)}")

    # Adaptive icon XML <-> background color consistency.
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        text = (RES / "mipmap-anydpi-v26" / name).read_text(encoding="utf-8")
        if "@color/ic_launcher_background" not in text:
            problems.append(f"mipmap-anydpi-v26/{name}: @color/ic_launcher_background not referenced")
        if "@mipmap/ic_launcher_foreground" not in text:
            problems.append(f"mipmap-anydpi-v26/{name}: @mipmap/ic_launcher_foreground not referenced")
    bg_text = (RES / "values" / "ic_launcher_background.xml").read_text(encoding="utf-8")
    if "#FFFFFF" in bg_text.upper() or "ic_launcher_background" not in bg_text:
        problems.append("values/ic_launcher_background.xml: background colour was not replaced")

    if problems:
        for p in problems:
            print(f"ERROR: {p}", file=sys.stderr)
        raise SystemExit("App icon injection failed verification")

    # Soft sanity check on the manifest (warning only).
    manifest = ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    if manifest.is_file():
        m_text = manifest.read_text(encoding="utf-8")
        if "@mipmap/ic_launcher" not in m_text:
            print("WARN: AndroidManifest.xml does not reference @mipmap/ic_launcher")

    print(f"App icon applied: {copied} files copied android-res/ -> android/app/src/main/res/ (green salary-calc icon)")
    print(f"  ic_launcher xxxhdpi: {RES / 'mipmap-xxxhdpi/ic_launcher.png'} {png_size(RES / 'mipmap-xxxhdpi/ic_launcher.png')}")
    print(f"  foreground xxxhdpi: {RES / 'mipmap-xxxhdpi/ic_launcher_foreground.png'} {png_size(RES / 'mipmap-xxxhdpi/ic_launcher_foreground.png')}")
    print("App icon verification OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
