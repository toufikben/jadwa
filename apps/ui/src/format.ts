/**
 * تنسيق المال — عرض فقط، بلا حساب.
 *
 * كل دالة هنا تستقبل نصاً وتُعيد نصاً. لا `Number()` ولا `parseFloat` في أي مسار.
 * إن احتجنا جمعاً أو نسباً، تُحسب في Python وتُرسل جاهزة.
 *
 * السبب: 1,419,000.00 دج على 60 شهراً بجمع float يُنتج فروقاً تراكمية تُفسد
 * التقرير. المال يبقى نصاً حتى آخر خطوة عرض.
 */

const THOUSANDS = /(\d)(?=(\d{3})+(?!\d))/g;

/** فواصل الآلاف على جزء صحيح نصّي. */
function group(intDigits: string): string {
  const clean = intDigits.replace(/^0+(?=\d)/, "");
  return clean.replace(THOUSANDS, "$1٬");
}

/**
 * يُنسّق مبلغاً بفواصل الآلاف.
 * `decimals` عدد المنازل المعروضة؛ 0 يعني بلا كسور.
 */
export function money(amount: string, opts: { decimals?: number } = {}): string {
  const decimals = opts.decimals ?? 0;
  const trimmed = amount.trim();
  const negative = trimmed.startsWith("-");
  const body = negative ? trimmed.slice(1) : trimmed;
  const [intPart = "0", fracPart = ""] = body.split(".");

  const frac = decimals > 0 ? "." + (fracPart + "0".repeat(decimals)).slice(0, decimals) : "";

  return `${negative ? "−" : ""}${group(intPart)}${frac}`;
}

/** مبلغ مع رمز العملة الجزائرية. */
export function dzd(amount: string, decimals = 0): string {
  return `${money(amount, { decimals })} دج`;
}

/**
 * نسبة من نصّ عشري: "0.399176" → "39.9٪".
 *
 * الإزاحة منزلتين تُنفَّذ على النصّ (تحريك موقع الفاصلة)، لا بضرب float.
 * هذا يمنع 39.900000000000006 الناتج عن 0.399 * 100.
 */
export function pct(decimalText: string, digits = 1): string {
  const trimmed = decimalText.trim();
  const negative = trimmed.startsWith("-");
  const body = negative ? trimmed.slice(1) : trimmed;
  const [intPart = "0", fracPart = ""] = body.split(".");

  let digitsAll = intPart + fracPart;
  // موضع الفاصلة بعد الإزاحة = طول الجزء الصحيح + 2.
  const pointAt = intPart.length + 2;

  if (digitsAll.length < pointAt) {
    digitsAll = digitsAll.padEnd(pointAt, "0");
  }

  const head = digitsAll.slice(0, pointAt);
  let tail = digitsAll.slice(pointAt, pointAt + Math.max(digits, 0));

  tail = (tail + "0".repeat(digits)).slice(0, digits);

  return `${negative ? "−" : ""}${group(head)}${tail ? "." + tail : ""}٪`;
}

/** هل النصّ يمثّل صفراً؟ بلا تحويل رقمي. */
export function isZero(text: string): boolean {
  return /^-?0(\.0+)?$/.test(text.trim());
}

/** هل النصّ سالب؟ */
export function isNegative(text: string): boolean {
  return text.trim().startsWith("-");
}

/**
 * نسبة "كما هي" — للقيم التي هي أصلاً نسبة مئوية.
 *
 * `swing_pct` من المحرّك يُعيد 484.04 معناها 484%. لو استُخدم `pct()` لضُربت
 * في 100 مرة أخرى. هذه الدالة تُنسّق بلا إزاحة.
 */
export function pctPlain(value: string, digits = 0): string {
  const trimmed = value.trim();
  const negative = trimmed.startsWith("-");
  const body = negative ? trimmed.slice(1) : trimmed;
  const [intPart = "0", fracPart = ""] = body.split(".");
  const frac = digits > 0 ? "." + (fracPart + "0".repeat(digits)).slice(0, digits) : "";
  return `${negative ? "−" : ""}${group(intPart)}${frac}٪`;
}
