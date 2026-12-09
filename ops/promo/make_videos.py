#!/usr/bin/env python3
"""بناء فيديوهات ترويجية لجدوى من لقطات المحاكي — يعمل في GitHub Actions.

لا بناء محلي: كل المعالجة الثقيلة (ffmpeg) على عدّاء CI.
العربية تُشكَّل بـ arabic-reshaper + python-bidi قبل الرسم بـ PIL،
ثم كل مشهد يصبح مقطع zoompan قصيراً يُلصق بالباقي.

المخرجات: out/*.mp4 (1080x1920) + out/frames/*.png (لقطة تحقق لكل فيديو).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs" / "evidence"
OUT = ROOT / "out"
FRAMES_OUT = OUT / "frames"
FONT = ROOT / "ops" / "promo" / "fonts" / "NotoKufiArabic.ttf"
W, H = 1080, 1920
FPS = 25

# (ملف اللقطة, التعليق العربي, عدد الثواني)
VIDEOS: dict[str, list[tuple[str, str, float]]] = {
    "tour": [
        ("07-emulator-home.png", "جدوى — قدّر مشروعك بأرقامك أنت", 5),
        ("02-inputs.png", "أدخل أرقامك — شرح بسيط لكل خانة", 6),
        ("08-emulator-results.png", "NPV وIRR واسترداد بحتمية كاملة", 6),
        ("10-emulator-sensitivity.png", "ماذا لو تغيّرت الفرضيات؟", 6),
        ("09-emulator-monthly.png", "تدفقك الشهري ومخطط سيولتك", 6),
        ("15-emulator-loan.png", "جدول سداد قروضك بوضوح تام", 5),
        ("16-emulator-export.png", "ملخص PDF رسمي للبنك والمحاسب", 5),
        ("06-web-home.png", "بلا إنترنت — بلا حساب — على جهازك", 5),
    ],
    "sensitivity": [
        ("10-emulator-sensitivity.png", "حساسية ±20% مرتبة بالأثر على NPV", 8),
        ("08-emulator-results.png", "سيناريوهات متشائم وأساسي ومتفائل", 7),
        ("16-emulator-export.png", "شارك التحليل كاملاً مع محاسبك", 6),
    ],
    "template": [
        ("07-emulator-home.png", "ابدأ من قالب جاهز أو من الصفر", 5),
        ("02-inputs.png", "عدّل الأرقام على مقاس مشروعك", 6),
        ("08-emulator-results.png", "النتيجة مع بصمة مدخلاتك", 7),
        ("11-emulator-blank.png", "تحذيرات تنبّهك قبل أي التزام", 5),
        ("14-emulator-methodology.png", "منهجية موثّقة — بلا أرقام مختلقة", 5),
    ],
}


def reshape(text: str) -> str:
    return get_display(arabic_reshaper.reshape(text))


def make_frame(src: Path, caption: str, dest: Path) -> None:
    img = Image.open(src).convert("RGB")
    # ملء العرض 1080 ثم قصّ عمودي مركزي قريب من الأعلى (العنونة تبقى ظاهرة)
    scale = W / img.width
    img = img.resize((W, round(img.height * scale)), Image.LANCZOS)
    if img.height > H:
        top = min(120, (img.height - H) // 2)
        img = img.crop((0, top, W, top + H))
    canvas = Image.new("RGB", (W, H), (245, 247, 243))
    canvas.paste(img, (0, (H - img.height) // 2))
    draw = ImageDraw.Draw(canvas, "RGBA")
    band_h = 230
    draw.rectangle([0, H - band_h, W, H], fill=(8, 32, 28, 205))
    draw.rectangle([0, H - band_h, W, H - band_h + 6], fill=(14, 124, 107, 255))
    font = ImageFont.truetype(str(FONT), 46)
    text = reshape(caption)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(((W - tw) // 2, H - band_h + 78), text, font=font, fill=(255, 255, 255))
    canvas.save(dest, quality=90)


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def build_video(name: str, scenes: list[tuple[str, str, float]]) -> Path:
    work = OUT / f"_work_{name}"
    work.mkdir(parents=True, exist_ok=True)
    segs: list[Path] = []
    for i, (img_name, caption, dur) in enumerate(scenes):
        src = EV / img_name
        if not src.exists():
            raise SystemExit(f"missing screenshot: {src}")
        frame = work / f"frame{i}.png"
        make_frame(src, caption, frame)
        seg = work / f"seg{i}.mp4"
        frames = int(dur * FPS)
        fade_out_st = max(dur - 0.35, 0.1)
        vf = (
            f"zoompan=z='min(zoom+0.0007,1.12)':d={frames}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
            f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_st:.2f}:d=0.35,"
            f"format=yuv420p"
        )
        run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(frame),
            "-vf", vf, "-t", f"{dur}", "-c:v", "libx264",
            "-preset", "medium", "-crf", "20", str(seg),
        ])
        segs.append(seg)
    list_file = work / "concat.txt"
    list_file.write_text(
        "".join(f"file '{s.resolve()}'\n" for s in segs), encoding="utf-8"
    )
    out = OUT / f"{name}.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
         "-c", "copy", str(out)])
    # لقطة تحقق من المنتصف (للعين البشرية في الأدلة)
    total = sum(d for _, _, d in scenes)
    FRAMES_OUT.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-ss", f"{total / 2:.1f}", "-i", str(out),
         "-frames:v", "1", str(FRAMES_OUT / f"{name}-mid.png")])
    print(f"built {out} ({total:.0f}s)")
    return out


def main() -> int:
    if not FONT.exists():
        print(f"font missing: {FONT}", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for name, scenes in VIDEOS.items():
        if only and only != name:
            continue
        build_video(name, scenes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
