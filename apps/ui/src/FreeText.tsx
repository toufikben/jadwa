/**
 * الإدخال الحرّ — «اكتب مشروعك كما تحكيه لصديق».
 *
 * لماذا هذا أهمّ مكوّن في التطبيق:
 *   نموذج بـ 14 حقلاً رقمياً هو حيث يتوقّف معظم المستخدمين. لكن «الذكاء
 *   الاصطناعي يملأ الحقول» هو الحلّ الخاطئ إن اقترح أرقاماً لم تُقَل: رقم
 *   مُختلق يدخل محرّكاً حتمياً، يخرج في تقرير جدوى يبدو رسمياً، ويُبنى عليه
 *   قرار قرض. لذلك:
 *
 *   - كل قيمة تُعاد مع **اقتباسها الحرفي**؛ والواجهة تُظلّل الاقتباس في
 *     النصّ الأصلي. المستخدم يرى بعينه ما قرأه النظام — لا يثق برقم مجرَّد.
 *   - الحقول الغائبة تُعلَن صراحةً («تحتاج إدخالاً يدوياً»)، لا تُخمَّن.
 *   - هذه الخطوة **لا تحسب شيئاً**. الاستخلاص ≠ الحساب. المستخدم يراجع
 *     أولاً، ثم يحسب.
 */
import { useState } from "react";
import type { ExtractedValue, IntakeResponse } from "./types.gen";
import { INTAKE_LABELS, api, ApiError } from "./api";
import { money } from "./format";

const EXAMPLES = [
  "نفتح مخبزة في البليدة. الإيجار 45 ألف شهرياً، الرواتب 120 ألف، الفرن والعتاد 900 ألف، ونبيع الخبزة بـ 10 دج وتكلفتنا 3 دج. نبيع 10 آلاف خبزة في الشهر.",
  "مقهى في وهران: كراء المحل 80 ألف، العمال 150 ألف، التجهيز نصف مليون، ونبيع 300 قهوة يومياً بـ 80 دج.",
];

/** يبني أجزاء النصّ مع تمييز المقاطع المقتبسة. */
function highlight(text: string, values: ExtractedValue[]) {
  const spans = values
    .filter((v) => v.start >= 0 && v.end <= text.length && v.end > v.start)
    .sort((a, b) => a.start - b.start);

  const parts: { text: string; marked: boolean; field: string | null }[] = [];
  let cursor = 0;

  for (const v of spans) {
    if (v.start < cursor) continue; // تداخل — نتجاهل الثاني، الأول أدقّ
    if (v.start > cursor) {
      parts.push({ text: text.slice(cursor, v.start), marked: false, field: null });
    }
    parts.push({ text: text.slice(v.start, v.end), marked: true, field: v.field });
    cursor = v.end;
  }
  if (cursor < text.length) {
    parts.push({ text: text.slice(cursor), marked: false, field: null });
  }
  return parts;
}

export function FreeText({
  onValues,
}: {
  onValues?: (values: ExtractedValue[]) => void;
}) {
  const [text, setText] = useState("");
  const [result, setResult] = useState<IntakeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run() {
    if (!text.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.intake(text);
      setResult(res);
      onValues?.(res.values);
    } catch (e) {
      // فشل الحارس = عيب داخلي، لا خطأ مستخدم. نقوله بصراحة.
      setError(e instanceof ApiError ? e.detail : "تعذّر تحليل النصّ.");
      setResult(null);
    } finally {
      setBusy(false);
    }
  }

  const parts = result ? highlight(text, result.values) : [];

  return (
    <section className="panel panel--freetext" aria-labelledby="freetext-title">
      <h3 className="panel__title" id="freetext-title">
        اكتب مشروعك بكلماتك
      </h3>
      <p className="muted small">
        لا نموذج طويل. احكِ المشروع كما تحكيه لصديق، بالأرقام التي تعرفها.
        النظام <strong>يقرأ فقط ما تكتبه</strong> — لا يخترع رقماً ولا يقدّر
        سعر سوق نيابةً عنك.
      </p>

      <textarea
        className="freetext__input"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={5}
        placeholder="مثال: نفتح مخبزة. الإيجار 45 ألف، الفرن 900 ألف، سعر الخبزة 10 دج…"
        aria-describedby="freetext-hint"
        spellCheck={false}
      />
      <div className="freetext__actions">
        <button
          className="btn btn--primary"
          onClick={run}
          disabled={busy || !text.trim()}
        >
          {busy ? "يقرأ…" : "اقرأ الأرقام"}
        </button>
        <button
          className="btn btn--ghost btn--sm"
          onClick={() => {
            setText(EXAMPLES[Math.floor(Math.random() * EXAMPLES.length)] ?? "");
            setResult(null);
            setError(null);
          }}
        >
          مثال
        </button>
        <span id="freetext-hint" className="muted small">
          {text.length > 0 ? `${text.length} حرفاً` : ""}
        </span>
      </div>

      {error ? (
        <div className="banner banner--critical" role="alert">
          <strong>تعذّر التحقّق من النصّ.</strong>
          <span>{error}</span>
        </div>
      ) : null}

      {result ? (
        <div className="freetext__result">
          {/* النصّ نفسه مع تظليل ما قُرئ — الدليل البصري قبل أي رقم. */}
          <div className="freetext__echo" aria-label="النصّ مع تظليل المقروء">
            {parts.map((p, i) =>
              p.marked ? (
                <mark
                  key={i}
                  className={`echo-mark${p.field ? "" : " echo-mark--loose"}`}
                  title={
                    p.field
                      ? `صُنّف: ${INTAKE_LABELS[p.field] ?? p.field}`
                      : "رقم بلا تصنيف — يحتاج إسناداً"
                  }
                >
                  {p.text}
                </mark>
              ) : (
                <span key={i}>{p.text}</span>
              ),
            )}
          </div>

          <dl className="extract-list">
            {result.values.map((v, i) => (
              <div
                key={`${v.start}-${i}`}
                className={`extract${v.field ? "" : " extract--loose"}`}
              >
                <dt>
                  {v.label_ar || "بلا تصنيف"}
                  <span className="extract__quote">«{v.quote}»</span>
                </dt>
                <dd className="num">
                  {money(v.value)}
                  {!v.is_plausible ? (
                    <span className="extract__warn"> رقم غير معقول — راجعه</span>
                  ) : null}
                </dd>
              </div>
            ))}
          </dl>

          {(result.conflicts ?? []).length > 0 ? (
            <div className="banner banner--caution" role="alert">
              <strong>أكثر من رقم لنفس البند.</strong>
              <ul className="plain-list">
                {(result.conflicts ?? []).map((c) => (
                  <li key={c.field}>
                    {c.label_ar || INTAKE_LABELS[c.field] || c.field}:{" "}
                    {c.values.map((v, i) => (
                      <span key={i} className="num">
                        {money(v)}
                        <span className="muted small"> «{c.quotes[i]}»</span>
                        {i < c.values.length - 1 ? " — " : ""}
                      </span>
                    ))}
                  </li>
                ))}
              </ul>
              <p className="muted small">
                لم يُختر واحدٌ نيابةً عنك. صحّح النصّ ليقول رقماً واحداً، أو
                أدخل الصحيح يدوياً في النموذج.
              </p>
            </div>
          ) : null}

          {result.missing_fields.length > 0 ? (
            <div className="panel panel--muted">
              <strong className="small">ينقص لإكمال الحساب:</strong>
              <ul className="plain-list">
                {result.missing_fields.map((f) => (
                  <li key={f}>
                    {INTAKE_LABELS[f] ?? f} <span className="muted">— لم يُذكر</span>
                  </li>
                ))}
              </ul>
              <p className="muted small">
                تُدخلها يدوياً في النموذج أدناه. لا تُقدَّر نيابةً عنك.
              </p>
            </div>
          ) : (
            <p className="ok small">كل الحقول الأساسية مقروءة من نصّك.</p>
          )}
        </div>
      ) : null}
    </section>
  );
}
