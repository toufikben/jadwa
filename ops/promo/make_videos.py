#!/usr/bin/env python3
"""بناء فيديوهات ترويجية لجدوى من لقطات المحاكي — يعمل في GitHub Actions.

لا بناء محلي: كل المعالجة الثقيلة (ffmpeg) على عدّاء CI.
العربية تُشكَّل بـ arabic-reshaper + python-bidi قبل الرسم بـ PIL.

الجولة 1: tour / sensitivity / template (شريط سفلي موحّد).
الجولة 2: ست قصص إعلانية بأنماط مختلفة (بطاقة عنوان افتتاحية،
ألوان شريط مميزة لكل قصة، زوم للداخل أو الخارج):
  story-bakery / warnings / loan-pdf / price-test / offline / compare

الاستعمال: python3 make_videos.py [اسم فيديو واحد | all]
المخرجات: out/*.mp4 (1080x1920) + out/frames/*.png (لقطة تحقق لكل فيديو).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features
import arabic_reshaper
from bidi.algorithm import get_display

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs" / "evidence"
OUT = ROOT / "out"
FRAMES_OUT = OUT / "frames"
FONT = ROOT / "ops" / "promo" / "fonts" / "NotoKufiArabic.ttf"
W, H = 1080, 1920
FPS = 25

TEAL = (8, 32, 28)
TEAL_ACCENT = (14, 124, 107)
AMBER = (46, 30, 6)
AMBER_ACCENT = (217, 119, 6)
NAVY = (10, 22, 46)
NAVY_ACCENT = (37, 99, 235)
PURPLE = (32, 18, 54)
PURPLE_ACCENT = (139, 92, 246)
SLATE = (16, 22, 30)
SLATE_ACCENT = (100, 160, 200)
BROWN = (38, 24, 12)
BROWN_ACCENT = (180, 110, 40)


# (ملف اللقطة, التعليق العربي, عدد الثواني)
Scene = tuple[str, str, float]

VIDEOS: dict[str, dict] = {
    # ── الجولة 1 (كما هي) ──────────────────────────────────────────
    "tour": {
        "band": TEAL, "accent": TEAL_ACCENT, "zoom": "in", "title": None,
        "scenes": [
            ("07-emulator-home.png", "جدوى — قدّر مشروعك بأرقامك أنت", 5),
            ("02-inputs.png", "أدخل أرقامك — شرح بسيط لكل خانة", 6),
            ("08-emulator-results.png", "NPV وIRR واسترداد بحتمية كاملة", 6),
            ("10-emulator-sensitivity.png", "ماذا لو تغيّرت الفرضيات؟", 6),
            ("09-emulator-monthly.png", "تدفقك الشهري ومخطط سيولتك", 6),
            ("15-emulator-loan.png", "جدول سداد قروضك بوضوح تام", 5),
            ("16-emulator-export.png", "ملخص PDF رسمي للبنك والمحاسب", 5),
            ("06-web-home.png", "بلا إنترنت — بلا حساب — على جهازك", 5),
        ],
    },
    "sensitivity": {
        "band": TEAL, "accent": TEAL_ACCENT, "zoom": "in", "title": None,
        "scenes": [
            ("10-emulator-sensitivity.png", "حساسية ±20% مرتبة بالأثر على NPV", 8),
            ("08-emulator-results.png", "سيناريوهات متشائم وأساسي ومتفائل", 7),
            ("16-emulator-export.png", "شارك التحليل كاملاً مع محاسبك", 6),
        ],
    },
    "template": {
        "band": TEAL, "accent": TEAL_ACCENT, "zoom": "in", "title": None,
        "scenes": [
            ("07-emulator-home.png", "ابدأ من قالب جاهز أو من الصفر", 5),
            ("02-inputs.png", "عدّل الأرقام على مقاس مشروعك", 6),
            ("08-emulator-results.png", "النتيجة مع بصمة مدخلاتك", 7),
            ("11-emulator-blank.png", "تحذيرات تنبّهك قبل أي التزام", 5),
            ("14-emulator-methodology.png", "منهجية موثّقة — بلا أرقام مختلقة", 5),
        ],
    },
    # ── الجولة 2: قصص بأنماط مختلفة ───────────────────────────────
    "story-bakery": {
        "band": TEAL, "accent": TEAL_ACCENT, "zoom": "in",
        "title": ("حلمٌ صغير... حسابٌ كبير", "قصة: مخبزة البليدة"),
        "scenes": [
            ("07-emulator-home.png", "بدأ شاب من هاتفه فقط", 5),
            ("02-inputs.png", "أدخل تكلفة الفرن والمواد والإيجار", 6),
            ("08-emulator-results.png", "النتيجة: قيمة مضافة بـ 442,487 دج", 7),
            ("10-emulator-sensitivity.png", "ماذا لو نقص الزبائن؟ اختبر قبل أن توقّع", 6),
            ("16-emulator-export.png", "أرسل الملخص إلى البنك والمحاسب", 5),
        ],
    },
    "warnings": {
        "band": AMBER, "accent": AMBER_ACCENT, "zoom": "in",
        "title": ("قبل أن توقّع العقد...", "تحذيرات تنقذ مشروعك"),
        "scenes": [
            ("11-emulator-blank.png", "رأس مال صفر؟ التطبيق يصرخ ولا يصمت", 6),
            ("08-emulator-results.png", "فجوة تمويل بـ 287,600 دج — انتبه لها", 6),
            ("14-emulator-methodology.png", "حدود النموذج معلنة بلا إخفاء", 5),
        ],
    },
    "loan-pdf": {
        "band": NAVY, "accent": NAVY_ACCENT, "zoom": "in",
        "title": ("ملفك جاهز للبنك", "سداد واضح وملخص رسمي"),
        "scenes": [
            ("15-emulator-loan.png", "قسط بنكي واضح شهراً بشهر", 7),
            ("16-emulator-export.png", "PDF رسمي ببصمة مدخلات لا تتزحزح", 7),
            ("14-emulator-methodology.png", "منهجية يثق بها محاسبك", 5),
        ],
    },
    "price-test": {
        "band": PURPLE, "accent": PURPLE_ACCENT, "zoom": "out",
        "title": ("السعر يغيّر كل شيء", "جرّب ±20% بنفسك"),
        "scenes": [
            ("10-emulator-sensitivity.png", "فرق 6.8 مليون دج بين −20% و+20% في السعر", 9),
            ("08-emulator-results.png", "النتيجة بين يديك — بلا مخاطرة", 6),
        ],
    },
    "offline": {
        "band": SLATE, "accent": SLATE_ACCENT, "zoom": "out",
        "title": ("في أي مكان — حتى بلا شبكة", "أوفلاين بالكامل"),
        "scenes": [
            ("06-web-home.png", "نفس التطبيق على متصفحك", 5),
            ("07-emulator-home.png", "ونفسه على هاتفك دون إنترنت", 5),
            ("02-inputs.png", "أرقامك تبقى على جهازك فقط", 6),
        ],
    },
    "compare": {
        "band": BROWN, "accent": BROWN_ACCENT, "zoom": "in",
        "title": ("أي مشروع تختار؟", "مقهى أم مطبعة؟"),
        "scenes": [
            ("12-emulator-cafe.png", "المقهى — وهران: أرقامه ومخاطره", 6),
            ("13-emulator-print.png", "المطبعة — الجزائر: أرقامها ومخاطرها", 6),
            ("10-emulator-sensitivity.png", "قارن بينهما بالحساسية نفسها", 6),
        ],
    },
}


HAS_RAQM = features.check("raqm")


def display_text(text: str) -> str:
    """النص كما يجب رسمه: مع raqm نمرّر الخام (يشكّل ويعكس بنفسه)،
    وبدونه نشكّل بـ reshaper ثم نعكس بـ bidi. الخلط بينهما يعكس مرتين."""
    if HAS_RAQM:
        return text
    return get_display(arabic_reshaper.reshape(text))


def draw_arabic(draw, xy, text, font, fill) -> None:
    if HAS_RAQM:
        draw.text(xy, text, font=font, fill=fill, direction="rtl", language="ar")
    else:
        draw.text(xy, display_text(text), font=font, fill=fill)


def fit_font(draw: ImageDraw.ImageDraw, text: str, max_w: int, start: int = 46, minimum: int = 28) -> ImageFont.FreeTypeFont:
    size = start
    shown = display_text(text)
    while size > minimum:
        f = ImageFont.truetype(str(FONT), size)
        bbox = draw.textbbox((0, 0), shown, font=f)
        if bbox[2] - bbox[0] <= max_w:
            return f
        size -= 2
    return ImageFont.truetype(str(FONT), minimum)


def make_frame(src: Path, caption: str, dest: Path, band: tuple, accent: tuple) -> None:
    img = Image.open(src).convert("RGB")
    scale = W / img.width
    img = img.resize((W, round(img.height * scale)), Image.LANCZOS)
    if img.height > H:
        top = min(120, (img.height - H) // 2)
        img = img.crop((0, top, W, top + H))
    canvas = Image.new("RGB", (W, H), (245, 247, 243))
    canvas.paste(img, (0, (H - img.height) // 2))
    draw = ImageDraw.Draw(canvas, "RGBA")
    band_h = 230
    draw.rectangle([0, H - band_h, W, H], fill=band + (205,))
    draw.rectangle([0, H - band_h, W, H - band_h + 6], fill=accent + (255,))
    font = fit_font(draw, caption, W - 80)
    shown = display_text(caption)
    bbox = draw.textbbox((0, 0), shown, font=font)
    tw = bbox[2] - bbox[0]
    draw_arabic(draw, ((W - tw) // 2, H - band_h + 78), caption, font, (255, 255, 255))
    canvas.save(dest, quality=90)


def make_title_frame(dest: Path, title: str, subtitle: str, bg: tuple, accent: tuple) -> None:
    canvas = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(canvas, "RGBA")
    # شريط علوي بلون القصة
    draw.rectangle([0, 0, W, 18], fill=accent + (255,))
    draw.rectangle([0, H - 18, W, H], fill=accent + (255,))
    # شارة جدوى أعلى الوسط
    badge_font = ImageFont.truetype(str(FONT), 54)
    badge = "جدوى"
    bbox = draw.textbbox((0, 0), display_text(badge), font=badge_font)
    tw = bbox[2] - bbox[0]
    draw_arabic(draw, ((W - tw) // 2, 300), badge, badge_font, accent + (255,))
    # العنوان الكبير (قد يعمل على سطرين بتصغير تلقائي)
    title_f = fit_font(draw, title, W - 140, start=92, minimum=48)
    t = title
    bbox = draw.textbbox((0, 0), display_text(t), font=title_f)
    draw_arabic(draw, ((W - (bbox[2] - bbox[0])) // 2, 820), t, title_f, (255, 255, 255))
    sub_f = ImageFont.truetype(str(FONT), 44)
    s = subtitle
    bbox = draw.textbbox((0, 0), display_text(s), font=sub_f)
    draw_arabic(draw, ((W - (bbox[2] - bbox[0])) // 2, 1040), s, sub_f, (220, 230, 225, 255))
    canvas.save(dest, quality=90)


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def segment(frame: Path, dur: float, zoom: str, dest: Path) -> None:
    frames = int(dur * FPS)
    if zoom == "out":
        zexpr = "if(eq(on,1),1.12,max(zoom-0.0007,1.0))"
    else:
        zexpr = "min(zoom+0.0007,1.12)"
    fade_out_st = max(dur - 0.35, 0.1)
    vf = (
        f"zoompan=z='{zexpr}':d={frames}:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
        f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_st:.2f}:d=0.35,"
        f"format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(frame),
        "-vf", vf, "-t", f"{dur}", "-c:v", "libx264",
        "-preset", "medium", "-crf", "20", str(dest),
    ])


def build_video(name: str, spec: dict) -> Path:
    work = OUT / f"_work_{name}"
    work.mkdir(parents=True, exist_ok=True)
    band, accent, zoom = spec["band"], spec["accent"], spec["zoom"]
    jobs: list[tuple[Path, float]] = []
    if spec.get("title"):
        title, subtitle = spec["title"]
        tf = work / "title.png"
        make_title_frame(tf, title, subtitle, band, accent)
        jobs.append((tf, 3.0))
    frames_dir = work / "frames"
    frames_dir.mkdir(exist_ok=True)
    for i, (img_name, caption, dur) in enumerate(spec["scenes"]):
        src = EV / img_name
        if not src.exists():
            raise SystemExit(f"missing screenshot: {src}")
        frame = frames_dir / f"frame{i}.png"
        make_frame(src, caption, frame, band, accent)
        jobs.append((frame, dur))

    segs: list[Path] = []
    for i, (frame, dur) in enumerate(jobs):
        seg = work / f"seg{i}.mp4"
        segment(frame, dur, zoom, seg)
        segs.append(seg)
    list_file = work / "concat.txt"
    list_file.write_text(
        "".join(f"file '{s.resolve()}'\n" for s in segs), encoding="utf-8"
    )
    out = OUT / f"{name}.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
         "-c", "copy", str(out)])
    total = sum(d for _, d in jobs)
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
    only = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, spec in VIDEOS.items():
        if only != "all" and only != name:
            continue
        build_video(name, spec)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
