/**
 * الجدول الشهري — 60 صفاً.
 *
 * قرارات عرض مقصودة:
 * 1. لا تُعرض كل الأعمدة الاثنا عشر. المستخدم يحتاج معرفة: هل يبقى النقد فوق
 *    الصفر، وأي شهر يقع فيه الخطر.
 * 2. الأعمدة المالية قابلة للتصغير إلى ثلاث: الإيراد، التدفق الصافي، النقد
 *    التراكمي. الباقي تفاصيل تظهر عند فتح الصف.
 * 3. الصف السلبي يُلوّن بعمود لا بخلفية كاملة. خلفية حمراء على 30 صفاً تجعل
 *    الجدول غير مقروء، بدل أن تُلفت النظر.
 */
import { useState } from "react";
import type { MonthlyRowOut } from "./types.gen";
import { dzd, isNegative, money, pctPlain } from "./format";

type View = "cash" | "full";

const FULL_COLUMNS: { key: keyof MonthlyRowOut; label: string }[] = [
  { key: "units", label: "وحدات" },
  { key: "price", label: "السعر" },
  { key: "revenue", label: "الإيراد" },
  { key: "cogs", label: "التكلفة" },
  { key: "opex", label: "المصاريف" },
  { key: "ebitda", label: "EBITDA" },
  { key: "tax", label: "الضريبة" },
  { key: "debt_service", label: "خدمة الدين" },
  { key: "net_cash_flow", label: "التدفق" },
  { key: "cumulative_cash", label: "تراكمي" },
];

function cell(row: MonthlyRowOut, key: keyof MonthlyRowOut): string {
  const v = row[key];
  if (typeof v === "string") {
    return key === "units" || key === "price" ? money(v, { decimals: key === "price" ? 0 : 0 }) : money(v);
  }
  return "";
}

export function MonthlyTable({ rows }: { rows: MonthlyRowOut[] }) {
  const [view, setView] = useState<View>("cash");
  const [expanded, setExpanded] = useState(false);

  const firstRisk = rows.find((r) => r.is_cash_negative);
  // لا نعرض 60 صفاً افتراضياً. 12 تكفي للقراءة، والباقي عند الطلب.
  const shown = expanded ? rows : rows.slice(0, 12);

  return (
    <section className="panel" aria-labelledby="monthly-title">
      <div className="table-head">
        <h3 className="panel__title" id="monthly-title">
          الشهر بشهر <span className="count num">{rows.length}</span>
        </h3>
        <div className="seg" role="group" aria-label="عرض الأعمدة">
          <button
            className={`seg__btn${view === "cash" ? " seg__btn--on" : ""}`}
            onClick={() => setView("cash")}
            aria-pressed={view === "cash"}
          >
            النقد
          </button>
          <button
            className={`seg__btn${view === "full" ? " seg__btn--on" : ""}`}
            onClick={() => setView("full")}
            aria-pressed={view === "full"}
          >
            كل الأرقام
          </button>
        </div>
      </div>

      {firstRisk ? (
        <p className="muted small">
          أول شهر نقد سالب: <strong className="num">{firstRisk.month}</strong> — قبل أي
          قرار تمويلي، هذا الشهر يحدّد حجم رأس المال العامل الذي تحتاجه.
        </p>
      ) : (
        <p className="muted small">النقد التراكمي لا يهبط تحت الصفر في الأفق المحسوب.</p>
      )}

      <div className="table-wrap">
        <table className="table">
          <caption className="sr-only">
            التدفقات النقدية الشهرية. الأرقام بالدينار الجزائري.
          </caption>
          <thead>
            <tr>
              <th scope="col">شهر</th>
              {view === "cash" ? (
                <>
                  <th scope="col">الإيراد</th>
                  <th scope="col">التدفق</th>
                  <th scope="col">تراكمي</th>
                </>
              ) : (
                FULL_COLUMNS.map((c) => (
                  <th scope="col" key={c.key}>
                    {c.label}
                  </th>
                ))
              )}
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => {
              const neg = r.is_cash_negative;
              const cumNeg = isNegative(r.cumulative_cash);
              return (
                <tr key={r.month} className={neg ? "tr--risk" : undefined}>
                  <th scope="row" className="num">
                    {r.month}
                  </th>
                  {view === "cash" ? (
                    <>
                      <td className="num">{money(r.revenue)}</td>
                      <td className={`num${isNegative(r.net_cash_flow) ? " neg" : ""}`}>
                        {money(r.net_cash_flow)}
                      </td>
                      <td className={`num${cumNeg ? " neg" : ""}`}>{money(r.cumulative_cash)}</td>
                    </>
                  ) : (
                    FULL_COLUMNS.map((c) => {
                      const raw = r[c.key];
                      const isNum = typeof raw === "string";
                      const negative = isNum && isNegative(raw);
                      return (
                        <td key={c.key} className={`num${negative ? " neg" : ""}`}>
                          {cell(r, c.key)}
                        </td>
                      );
                    })
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {rows.length > 12 ? (
        <button className="btn btn--ghost btn--sm" onClick={() => setExpanded((v) => !v)}>
          {expanded ? "أظهر أقل" : `أظهر كل الأشهر (${rows.length})`}
        </button>
      ) : null}
    </section>
  );
}

/** السيناريوهات الثلاثة — بمدى لا بثلاثة أرقام منفصلة. */
export function Scenarios({ items }: { items: import("./types.gen").ScenarioOut[] }) {
  if (items.length === 0) return null;

  const LABELS: Record<string, string> = {
    pessimistic: "متحفّظ",
    base: "أساسي",
    optimistic: "متفائل",
  };
  const NOTE: Record<string, string> = {
    pessimistic: "إيرادات أضعف وتكاليف أعلى",
    base: "أرقامك كما أدخلتها",
    optimistic: "إيرادات أقوى وتكاليف أقل",
  };

  return (
    <section className="panel" aria-labelledby="scen-title">
      <h3 className="panel__title" id="scen-title">
        ثلاثة سيناريوهات
      </h3>
      <p className="muted small">
        ليست تنبؤات. هي نفس النموذج بمُدخلات مختلفة قليلاً — تُظهر أي رقم يعتمد
        على فرضية هشّة.
      </p>
      <div className="scen-grid">
        {items.map((s) => {
          const neg = isNegative(s.npv);
          return (
            <div key={s.name} className={`scen${s.name === "base" ? " scen--base" : ""}`}>
              <div className="scen__name">{LABELS[s.name] ?? s.name}</div>
              <div className={`scen__npv num${neg ? " neg" : ""}`}>{dzd(s.npv)}</div>
              <div className="scen__note">{NOTE[s.name] ?? ""}</div>
              <dl className="scen__facts">
                <div>
                  <dt>استرداد</dt>
                  <dd className="num">
                    {s.payback_month === null ? "لا" : `${s.payback_month} شهراً`}
                  </dd>
                </div>
                <div>
                  <dt>أقصى عجز</dt>
                  <dd className="num">{money(s.peak_funding_gap)}</dd>
                </div>
              </dl>
            </div>
          );
        })}
      </div>
    </section>
  );
}

/** الحساسية — أي متغيّر يحرّك النتيجة أكثر. */
export function Sensitivity({ items }: { items: import("./types.gen").SensitivityOut[] }) {
  if (items.length === 0) return null;

  // الترتيب بالسعة المطلقة: أكبر أثر أولاً. ترتيب أبجدي يُخفي المهم.
  const sorted = [...items].sort(
    (a, b) => Math.abs(Number(b.swing_pct)) - Math.abs(Number(a.swing_pct)),
  );
  const max = Math.max(...sorted.map((r) => Math.abs(Number(r.swing_pct))));

  return (
    <section className="panel" aria-labelledby="sens-title">
      <h3 className="panel__title" id="sens-title">
        ما يحرّك النتيجة
      </h3>
      <p className="muted small">
        كل متغيّر يُحرَّك ±10% منفرداً. الطول يعني الحساسية: المتغيّر الأطول هو
        الذي يحتاج أدقّ رقم.
      </p>
      <ul className="sens-list">
        {sorted.map((r) => {
          const width = max > 0 ? (Math.abs(Number(r.swing_pct)) / max) * 100 : 0;
          return (
            <li key={r.variable} className="sens">
              <div className="sens__head">
                <span className="sens__label">{r.label_ar}</span>
                <span className="sens__val num">{pctPlain(r.swing_pct)}</span>
              </div>
              <div className="sens__bar" aria-hidden="true">
                <span className="sens__fill" style={{ width: `${width}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
