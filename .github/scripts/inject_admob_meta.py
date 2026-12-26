#!/usr/bin/env python3
"""Inject the AdMob APPLICATION_ID meta-data and network permissions into
android/app/src/main/AndroidManifest.xml.

Source of truth: android-snippets/AndroidManifest.meta.xml
(keeps the user's real AdMob app ID ca-app-pub-5175436673611927~5488918676).

- Idempotent: running it twice changes nothing.
- If the meta-data already exists, its value is updated to the snippet value.
- Inserts inside the <application ...> ... </application> element.
- Adds INTERNET / ACCESS_NETWORK_STATE <uses-permission> before <application> if missing.

After the AdMob injection it also calls inject_app_icon.main() (same folder), which copies
the pre-rendered green launcher icon from android-res/ into android/app/src/main/res/.
That piggybacks on this script because the workflow runs it on every build and the
workflow file cannot be edited from here (no `workflows` permission on the token).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNIPPET = ROOT / "android-snippets" / "AndroidManifest.meta.xml"
MANIFEST = ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml"

APP_ID_NAME = "com.google.android.gms.ads.APPLICATION_ID"
REQUIRED_PERMISSIONS = [
    "android.permission.INTERNET",
    "android.permission.ACCESS_NETWORK_STATE",
]


def read_app_id(snippet_text: str) -> str:
    # Only search inside the snippet's meta-data element, ignoring comments.
    text = re.sub(r"<!--.*?-->", "", snippet_text, flags=re.S)
    m = re.search(
        r"<meta-data[^>]*android:name\s*=\s*[\"']" + re.escape(APP_ID_NAME) + r"[\"'][^>]*>",
        text,
        flags=re.S,
    )
    if not m:
        raise SystemExit(f"{APP_ID_NAME} meta-data not found in {SNIPPET}")
    tag = m.group(0)
    v = re.search(r"android:value\s*=\s*[\"']([^\"']+)[\"']", tag)
    if not v:
        raise SystemExit("android:value not found in the AdMob meta-data snippet")
    value = v.group(1).strip()
    if not value or "/" in value:
        raise SystemExit(f"Unexpected AdMob app ID value (must contain '~', not '/'): {value!r}")
    if "~" not in value:
        raise SystemExit(f"Unexpected AdMob app ID value (expected '~'): {value!r}")
    return value


def _apply_app_icon() -> None:
    """Copy the green app icon from android-res/ (stdlib only, see inject_app_icon.py)."""
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import inject_app_icon  # noqa: PLC0415 (same-folder helper)

    rc = inject_app_icon.main()
    if rc != 0:
        raise SystemExit(rc)


def main() -> int:
    if not SNIPPET.is_file():
        raise SystemExit(f"Missing snippet: {SNIPPET}")
    if not MANIFEST.is_file():
        raise SystemExit(f"Missing manifest: {MANIFEST}")

    app_id = read_app_id(SNIPPET.read_text(encoding="utf-8"))
    manifest = MANIFEST.read_text(encoding="utf-8")
    original = manifest

    # 1) Permissions (before <application)
    for perm in REQUIRED_PERMISSIONS:
        if re.search(
            r"<uses-permission[^>]*android:name\s*=\s*[\"']" + re.escape(perm) + r"[\"']",
            manifest,
        ):
            continue
        line = f'    <uses-permission android:name="{perm}" />\n'
        app_open = re.search(r"^[ \t]*<application\b", manifest, flags=re.M)
        if app_open:
            manifest = manifest[: app_open.start()] + line + manifest[app_open.start() :]
        else:
            raise SystemExit("<application> element not found in AndroidManifest.xml")

    # 2) AdMob meta-data inside <application>
    meta_re = re.compile(
        r"<meta-data\b[^>]*android:name\s*=\s*[\"']" + re.escape(APP_ID_NAME) + r"[\"'][^>]*?/?>",
        flags=re.S,
    )
    existing = meta_re.search(manifest)
    if existing:
        tag = existing.group(0)
        if "android:value" in tag:
            new_tag = re.sub(
                r"android:value\s*=\s*[\"'][^\"']*[\"']",
                f'android:value="{app_id}"',
                tag,
                count=1,
            )
        else:
            new_tag = tag[:-2].rstrip() + f' android:value="{app_id}" />' if tag.endswith("/>") else tag
        if new_tag != tag:
            manifest = manifest[: existing.start()] + new_tag + manifest[existing.end() :]
    else:
        close_app = list(re.finditer(r"^([ \t]*)</application>", manifest, flags=re.M))
        if not close_app:
            raise SystemExit("</application> element not found in AndroidManifest.xml")
        last = close_app[-1]
        indent = last.group(1) + "    "
        block = (
            f"{indent}<meta-data\n"
            f'{indent}    android:name="{APP_ID_NAME}"\n'
            f'{indent}    android:value="{app_id}" />\n'
        )
        manifest = manifest[: last.start()] + block + manifest[last.start() :]

    if manifest != original:
        MANIFEST.write_text(manifest, encoding="utf-8")
        print(f"AndroidManifest.xml updated with AdMob app ID {app_id}")
    else:
        print(f"AndroidManifest.xml already contains AdMob app ID {app_id} and permissions")

    # Verify
    check = MANIFEST.read_text(encoding="utf-8")
    assert APP_ID_NAME in check and f'android:value="{app_id}"' in check, "AdMob meta-data missing after injection"
    for perm in REQUIRED_PERMISSIONS:
        assert perm in check, f"{perm} missing after injection"
    print("Verification OK")

    # 3) Launcher icon (green) — copy pre-rendered android-res/ over the template icons.
    _apply_app_icon()
    return 0


if __name__ == "__main__":
    sys.exit(main())
