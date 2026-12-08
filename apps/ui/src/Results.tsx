/**
 * لوحة النتائج — الأرقام التي يراها المستخدم أولاً.
 *
 * قرارات عرض مقصودة:
 * 1. NPV لا يُعرض وحده. يُعرض مع ما يجعله قابلاً للحكم (استرداد، خطة تمويل).
 *    رقم واحد كبير بلا سياق = إيحاء بقرار.
 * 2. IRR لا يُعرض كنسبة صدارة. يُعرض ثانوياً مع تحفّظه.
 *    لأنه لا معنى له إذا كانت التدفقات تتغيّر الإشارة.
 * 3. لا يوجد «تقييم» أو «نجاح» أو «درجة». الأرقام والتحذيرات فقط.
 */
import type { ComputeResponse, WarningOut } from "./types.gen";
import { dzd, isZero, money, pct, pctPlain } from "./format";
import { SEVERITY_ORDER, WARNING_LABELS } from "./api";
import { MonthlyTable, Scenarios, Sensitivity } from "./MonthlyTable";

function Stat({
  label,
  value,
  sub,
  tone = "neutral",
}: {
  label: string;
  value: string;
  sub?: string;
  tone?: "neutral" | "positive" | "negative";
}) {
  return (
    <div className={`stat stat--${tone}`}>
      <div className="stat__label">{label}</div>
      <div className="stat__value num">{value}</div>
      {sub ? <div className="stat__sub">{sub}</div> : null}
    </div>
  );
}

function WarningCard({ w }: { w: WarningOut }) {
  const label = WARNING_LABELS[w.code] ?? "ملاحظة";
  return (
    <li className={`warn warn--${w.severity}`}>
      <div className="warn__head">
        <span className="warn__badge">{label}</span>
        {w.field ? <code className="warn__field">{w.field}</code> : null}
      </div>
      <p className="warn__msg">{w.message_ar}</p>
    </li>
  );
}

export function Results({
  data,
  onReset,
}: {
  data: ComputeResponse;
  onReset: () => void;
}) {
  const h = data.headline;
  // الحقول الاختيارية في العقد قد تكون غائبة أو null — الحالتان تعنيان «لا قيمة».
  // نُطبّعها هنا مرة واحدة، لا في كل موضع عرض.
  const dscr = h.dscr_min ?? null;
  const payback = h.payback_month ?? null;
  const firstNegative = h.first_cash_negative_month ?? null;
  const irr = h.irr ?? null;
  const stress = h.stress ?? null;
  const workingCapital = h.working_capital_need ?? "0";
  const npvNegative = h.npv.trim().startsWith("-");
  const warnings = [...(data.warnings ?? [])].sort(
    (a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity],
  );
  const critical = warnings.filter((w) => w.severity === "critical");

  // اختبار الإجهاد — بديل «احتمال النجاح»: حساب لا تنبؤ.
  const STRESS_VERDICT: Record<string, string> = {
    already_below_bep: "المبيعات الحالية تحت التعادل أصلاً",
    very_fragile: "هشّ جداً — هامش ضيّق جداً",
    fragile: "هشّ",
    moderate: "متوسط",
    robust: "متين",
    insufficient_data: "بيانات غير كافية",
  };

  return (
    <section className="results" aria-labelledby="results-title">
      <header className="results__head">
        <div>
          <h2 id="results-title">النتيجة</h2>
          <p className="results__meta">
            أفق <span className="num">{data.horizon_months}</span> شهراً · معدّل خصم{" "}
            <span className="num">{pct(data.discount_rate_annual)}</span> ·{" "}
            محرّك <span className="num">{data.engine_version}</span>
          </p>
        </div>
        <button className="btn btn--ghost" onClick={onReset}>
          تعديل المدخلات
        </button>
      </header>

      {/* البانر يعتمد على إشارة NPV، لا على وجود تحذير.
          «السعر تحت التكلفة» تحذير حرج لكنه لا يعني أن NPV سالب بالضرورة.
          ربط البانر بالتحذير كان يدّعي حكماً لم يحسبه المحرّك. */}
      {npvNegative ? (
        <div className="banner banner--critical" role="alert">
          <strong>صافي القيمة الحالية سالب بمعدّل الخصم الحالي.</strong>
          <span>
            المشروع لا يعوّض رأس المال وقيمة الزمن. راجع التحذيرات والسيناريوهات
            قبل أي قرار.
          </span>
        </div>
      ) : critical.length > 0 ? (
        <div className="banner banner--caution" role="alert">
          <strong>تحذير حرج في المدخلات.</strong>
          <span>الرقم أدناه محسوب، لكن أحد مدخلاتك غير متّسق — اقرأ التحذيرات.</span>
        </div>
      ) : null}

      <div className="grid-stats">
        <Stat
          label="صافي القيمة الحالية"
          value={dzd(h.npv)}
          sub={
            npvNegative
              ? "خسارة بمعايير الخصم — قبل خدمة الدين"
              : "ربح بعد خصم الزمن — قبل خدمة الدين"
          }
          tone={npvNegative ? "negative" : "positive"}
        />
        <Stat
          label="رأس المال المطلوب"
          value={dzd(h.initial_capex)}
          sub={
            workingCapital !== "0" && !isZero(workingCapital)
              ? `منه ${dzd(workingCapital)} رأس مال عامل (مخزون وسيولة)`
              : "يشمل الاحتياط والضمان"
          }
        />
        <Stat
          label="فترة الاسترداد"
          value={payback === null ? "لا تُسترد" : `${payback} شهراً`}
          sub={payback === null ? "ما تدفعه من جيبك لا يعود إليك خلال الأفق" : "استرداد ما دفعته من جيبك — بعد خدمة الدين، بلا خصم زمني"}
          tone={payback === null ? "negative" : "neutral"}
        />
        <Stat
          label="نقطة التعادل"
          value={`${money(h.bep_units_month, { decimals: 0 })} وحدة`}
          sub={`${dzd(h.bep_value_month)} شهرياً${
            h.safety_margin_pct ? ` · هامش أمان ${pctPlain(h.safety_margin_pct, 1)}` : ""
          }`}
        />
        <Stat
          label="أول عجز نقدي"
          value={firstNegative === null ? "لا يوجد" : `شهر ${firstNegative}`}
          sub={
            firstNegative === null
              ? "النقد لا يهبط تحت الصفر"
              : `أقصى عجز ${dzd(h.peak_funding_gap)}`
          }
          tone={firstNegative === null ? "positive" : "negative"}
        />
        <Stat
          label="تغطية خدمة الدين"
          value={dscr === null ? "لا قرض" : money(dscr, { decimals: 2 })}
          sub={
            dscr === null
              ? "المشروع بلا تمويل بنكي"
              : dscr.trim().startsWith("0") || dscr.startsWith("-")
                ? "دون 1 — لا يكفي للسداد"
                : "الأدنى في كل الأشهر"
          }
          tone={dscr === null ? "neutral" : dscr.startsWith("-") ? "negative" : "neutral"}
        />
      </div>

      {/* اختبار الإجهاد: الجواب الحسابي على «هل أفتحه؟».
          يقول كم يمكن أن تنقص مبيعاتك قبل أن تخسر — بلا أي «احتمال نجاح». */}
      {stress ? (
        <div className="panel">
          <h3 className="panel__title">اختبار الإجهاد</h3>
          {stress.tolerance_pct === null || stress.tolerance_pct === undefined ? (
            <p className="muted">
              {STRESS_VERDICT[stress.verdict] ??
                "لا يمكن حسابه — نقطة التعادل أو المبيعات غير معرّفة."}
            </p>
          ) : (
            <>
              <p className="big-num num">{pctPlain(stress.tolerance_pct, 1)}</p>
              <p className="muted small">
                أقصى انخفاض في مبيعاتك قبل أن تصبح عند نقطة التعادل التشغيلي
                (قبل احتساب رأس المال الأولي) —{" "}
                <strong>{STRESS_VERDICT[stress.verdict] ?? stress.verdict}</strong>. تعادل{" "}
                <span className="num">{money(stress.bep_units, { decimals: 0 })}</span> وحدة
                مقابل متوسط <span className="num">{money(stress.avg_units, { decimals: 0 })}</span>{" "}
                وحدة. قد يكون المشروع متعادلاً تشغيلياً ولا يستعيد رأس ماله —
                انظر صافي القيمة والاسترداد. هذا حساب على فرضياتك، لا تنبؤ.
              </p>
            </>
          )}
        </div>
      ) : null}

      {/* IRR ثانوي مع تحفّظه — لا في الصدارة */}
      <div className="panel">
        <h3 className="panel__title">معدّل العائد الداخلي</h3>
        {irr === null ? (
          <p className="muted">{h.irr_note ?? "لم يُحسب — التدفقات لا تعبر الصفر."}</p>
        ) : (
          <>
            <p className="big-num num">{pct(irr)}</p>
            <p className="muted small">
              يُقارَن بمعدّل الخصم (<span className="num">{pct(data.discount_rate_annual)}</span>).
              إن كان أقلّ منه، فالمشروع لا يعوّض قيمة الزمن. لا يُستخدم وحده كقرار.
            </p>
          </>
        )}
      </div>

      {warnings.length > 0 ? (
        <div className="panel">
          <h3 className="panel__title">
            تحذيرات المحرّك <span className="count num">{warnings.length}</span>
          </h3>
          <ul className="warn-list">
            {warnings.map((w, i) => (
              <WarningCard key={`${w.code}-${i}`} w={w} />
            ))}
          </ul>
        </div>
      ) : null}

      {/* السيناريوهات والجدول تُعرض دائماً — حتى مع تحذير حرج.
          مشروع خاسر يحتاج أن يرى أين ينكسر، لا أن يُحجب عنه التفصيل. */}
      <Scenarios items={data.scenarios ?? []} />
      <MonthlyTable rows={data.monthly} />
      <Sensitivity items={data.sensitivity ?? []} />

      {data.pending_verifications && data.pending_verifications.length > 0 ? (
        <div className="panel panel--muted">
          <h3 className="panel__title">ما لم يُتحقَّق منه بعد</h3>
          <p className="muted small">
            هذه العناصر غير مُثبَّتة بمصدر رسمي، ولا تدخل الحساب:
          </p>
          <ul className="plain-list">
            {data.pending_verifications.map((p) => (
              <li key={p}><code>{p}</code></li>
            ))}
          </ul>
        </div>
      ) : null}

      <footer className="results__foot">
        <span className="muted small">
          بصمة المدخلات <code className="hash">{data.inputs_hash.slice(0, 16)}…</code> — نفس
          المدخلات تُعطي نفس النتيجة دائماً.
        </span>
      </footer>
    </section>
  );
}
