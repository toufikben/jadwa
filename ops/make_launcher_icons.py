#!/usr/bin/env python3
"""Generate Android launcher icons from the store icon design.

Source: docs/store/assets/icon-512.png (512x512, green gradient +
white calculator + 'جدوى' caption at the bottom).

Outputs (apps/mobile/android/app/src/main/res/):
- mipmap-<density>/ic_launcher.png        legacy icons (full design)
- mipmap-<density>/ic_launcher_foreground.png  adaptive foreground
  (caption cropped out; full-bleed gradient)
- values/ic_launcher_background.xml        adaptive background colour
  (sampled from the source corner)
- mipmap-anydpi-v26/ic_launcher{,_round}.xml  adaptive icon defs
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "store" / "assets" / "icon-512.png"
RES = ROOT / "apps" / "mobile" / "android" / "app" / "src" / "main" / "res"

LEGACY = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
ADAPTIVE = {"mdpi": 108, "hdpi": 162, "xhdpi": 216, "xxhdpi": 324, "xxxhdpi": 432}
# Caption occupies roughly the bottom 13% of the design.
FOREGROUND_CROP_BOTTOM = 448


def main() -> None:
    src = Image.open(SRC).convert("RGB")
    assert src.size == (512, 512), src.size

    # Background colour sampled from the corners of the gradient.
    corners = [src.getpixel(p) for p in [(6, 6), (505, 6), (6, 505), (505, 505)]]
    avg = tuple(sum(c[i] for c in corners) // len(corners) for i in range(3))
    bg_hex = "#%02X%02X%02X" % avg

    for density, px in LEGACY.items():
        out = RES / f"mipmap-{density}" / "ic_launcher.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        src.resize((px, px), Image.LANCZOS).save(out, optimize=True)
        print("legacy", out.relative_to(ROOT), px)

    foreground_src = src.crop((0, 0, 512, FOREGROUND_CROP_BOTTOM))
    for density, px in ADAPTIVE.items():
        out = RES / f"mipmap-{density}" / "ic_launcher_foreground.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        foreground_src.resize((px, px), Image.LANCZOS).save(out, optimize=True)
        print("adaptive fg", out.relative_to(ROOT), px)

    values = RES / "values"
    values.mkdir(parents=True, exist_ok=True)
    (values / "ic_launcher_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<resources>\n"
        f'    <color name="ic_launcher_background">{bg_hex}</color>\n'
        "</resources>\n",
        encoding="utf-8",
    )

    anydpi = RES / "mipmap-anydpi-v26"
    anydpi.mkdir(parents=True, exist_ok=True)
    xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_background"/>\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
        "</adaptive-icon>\n"
    )
    (anydpi / "ic_launcher.xml").write_text(xml, encoding="utf-8")
    (anydpi / "ic_launcher_round.xml").write_text(xml, encoding="utf-8")
    print("background colour", bg_hex)


if __name__ == "__main__":
    main()
