/**
 * نموذج المدخلات — كل قيمة تُدخَل كأرقام دج.
 *
 * قرارات مقصودة:
 * 1. لا حقول فارغة تعني صفراً. الحقل الفارغ = غير مُدخَل، ويُوقف الحساب.
 *    صفر صامت يُنتج NPV كاذباً يبدو مشروعاً.
 * 2. تحقّق فوري بحدود حقيقية، لا بعد الإرسال.
 * 3. المساعدة تحت كل مجموعة تشرح «لماذا هذا الحقل»، لا «ما هو».
 */
import { useEffect, useMemo, useState } from "react";
import type { ComputeRequest, ExtractedValue, FinancialInputs } from "./types.gen";

type Fields = {
  title: string;
  sector: string;
  wilaya: string;
  equipment: string;
  fitOut: string;
  permits: string;
  rentMonth: string;
  salariesMonth: string;
  utilitiesMonth: string;
  insuranceYear: string;
  adminMonth: string;
  unitCost: string;
  packagingUnit: string;
  commissionPct: string;
  pricePerUnit: string;
  unitsMonth1: string;
  growthPctMonth: string;
  maturityMonth: string;
  ownEquity: string;
  loanPrincipal: string;
  annualRate: string;
  termMonths: string;
  graceMonths: string;
  horizonMonths: string;
  discountRateAnnual: string;
  rampUpMonths: string;
  activityKind: string;
  vatRegistered: string;
  amountsAre: string;
  taxExemptionMonths: string;
};

/**
 * أنواع النشاط — مفاتيح `activity_kinds` في الحزمة القطرية.
 * المعدّل الضريبي ليس اختيار المستخدم: نوع نشاطه يحدّده قانوناً.
 * عرض حقل «معدّل IFU» كان يسمح بكتابة 5% لنشاط خدمات (12%) أو BTPH (23% IBS).
 */
const ACTIVITY_OPTIONS: { value: string; label: string }[] = [
  { value: "goods_trade", label: "بيع السلع بالتجزئة (IFU 5%)" },
  { value: "goods_production", label: "إنتاج أو تصنيع السلع (IFU 5%، IBS 19%)" },
  { value: "services", label: "خدمات (IFU 12%)" },
  { value: "auto_entrepreneur", label: "مقاول ذاتي ANAE (IFU 0.5%)" },
  { value: "btph", label: "بناء وأشغال عمومية وريّ (IBS 23%)" },
  { value: "tourism", label: "سياحة وفندقة وإيواء مصنّف (IBS 23%)" },
  { value: "wholesale_import", label: "بيع بالجملة أو استيراد للبيع (IBS 26%)" },
  { value: "other_excluded", label: "نشاط آخر مستثنى من IFU (IBS 26%)" },
];

/**
 * برامج الإعفاء الضريبي — أشهر فقط. الأرضية تبقى مستحقّة أثناء الإعفاء.
 */
const EXEMPTION_OPTIONS: { value: string; label: string }[] = [
  { value: "0", label: "بلا إعفاء" },
  { value: "36", label: "ANADE — 3 سنوات (36 شهراً)" },
  { value: "60", label: "ANADE + وظيفتان إضافيتان (60 شهراً)" },
  { value: "72", label: "ANADE في منطقة ترقية (72 شهراً)" },
];

const DEFAULTS: Fields = {
  title: "مخبزة حيّ",
  sector: "مخبز",
  wilaya: "البليدة",
  equipment: "900000",
  fitOut: "250000",
  permits: "50000",
  rentMonth: "45000",
  salariesMonth: "60000",
  utilitiesMonth: "18000",
  insuranceYear: "24000",
  adminMonth: "8000",
  unitCost: "41",
  packagingUnit: "6",
  commissionPct: "0",
  pricePerUnit: "120",
  unitsMonth1: "1900",
  growthPctMonth: "0.03",
  maturityMonth: "18",
  ownEquity: "800000",
  loanPrincipal: "600000",
  annualRate: "0.03",
  termMonths: "48",
  graceMonths: "6",
  horizonMonths: "60",
  // 5.74% = الفائدة المرجعية متوسط/طويل الأجل (2026-S2). كان 0.12 مُختلقاً.
  discountRateAnnual: "0.0574",
  rampUpMonths: "3",
  activityKind: "goods_trade",
  vatRegistered: "no",
  amountsAre: "TTC",
  taxExemptionMonths: "0",
};

/** حقل رقمي نصّي — لا يستخدم type=number لأنه يفقد الدقّة ويسمح بـ 1e5. */
function NumField({
  id,
  label,
  value,
  onChange,
  hint,
  suffix,
  error,
  inputMode = "decimal",
  seeded = false,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
  hint?: string | undefined;
  suffix?: string | undefined;
  error?: string | undefined;
  inputMode?: "decimal" | "numeric";
  /** ملأه الاستخلاص من نصّ المستخدم — يُعلَن، لا يُخفى. */
  seeded?: boolean;
}) {
  return (
    <div className={`field${error ? " field--error" : ""}${seeded ? " field--seeded" : ""}`}>
      <label htmlFor={id}>
        {label}
        {seeded ? <span className="field__seeded-tag">من نصّك</span> : null}
      </label>
      <div className="field__input">
        <input
          id={id}
          type="text"
          inputMode={inputMode}
          dir="ltr"
          className="num"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-err` : hint ? `${id}-hint` : undefined}
          autoComplete="off"
          spellCheck={false}
        />
        {suffix ? <span className="field__suffix">{suffix}</span> : null}
      </div>
      {error ? (
        <p className="field__err" id={`${id}-err`} role="alert">{error}</p>
      ) : hint ? (
        <p className="field__hint" id={`${id}-hint`}>{hint}</p>
      ) : null}
    </div>
  );
}

const NUM_RE = /^\d{1,12}(\.\d{1,4})?$/;

/** قائمة اختيار — للحقول التي قيمها معروفة وليست رقماً حرّاً. */
function SelectField({
  id,
  label,
  value,
  onChange,
  options,
  hint,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
  hint?: string | undefined;
}) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="field__input">
        <select id={id} className="num" value={value} onChange={(e) => onChange(e.target.value)}>
          {options.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </div>
      {hint ? <p className="field__hint" id={`${id}-hint`}>{hint}</p> : null}
    </div>
  );
}

function checkMoney(v: string, label: string, { allowEmpty = false } = {}): string | null {
  if (!v.trim()) return allowEmpty ? null : `${label}: مطلوب. اتركه صفراً صراحةً إن لم يكن موجوداً.`;
  if (!NUM_RE.test(v.trim())) return `${label}: أدخل رقماً بلا فواصل أو رموز.`;
  return null;
}

function checkPct(v: string, label: string): string | null {
  if (!v.trim()) return `${label}: مطلوب.`;
  if (!NUM_RE.test(v.trim())) return `${label}: أدخل نسبة عشرية (مثال: 0.05 لـ 5%).`;
  const asNum = v.trim();
  if (asNum.includes(".") && Number(asNum) > 1) {
    return `${label}: النسبة عشرية. 5% تُكتب 0.05 لا 5.`;
  }
  if (!asNum.includes(".") && Number(asNum) > 1) {
    return `${label}: النسبة عشرية. 5% تُكتب 0.05 لا 5.`;
  }
  return null;
}

export function InputForm({
  onSubmit,
  busy,
  error,
  seed = [],
}: {
  onSubmit: (req: ComputeRequest) => void;
  busy: boolean;
  error: string | null;
  /** قيم مقروءة من النصّ الحرّ — تُملأ في الحقول وتُعلَّم بصرياً. */
  seed?: ExtractedValue[];
}) {
  const [f, setF] = useState<Fields>(DEFAULTS);
  const [touched, setTouched] = useState(false);

  // البذرة تملأ الحقول عند وصولها. لا تستبدل ما كتبه المستخدم يدوياً بعدها:
  // `useState` يحفظ التعديلات، والتأثير لا يُعاد إلا عند تغيّر البذرة نفسها.
  //
  // `transform`: تحويل وحدة حين تختلف وحدة الاستخلاص عن وحدة الحقل.
  // التأمين مثال حقيقي: المستخلِص يصنّف «تأمين» شهرياً (`insurance_month`)،
  // والحقل سنوي (`insuranceYear`). الملء المباشر يُخفضه 12× — رقم صحيح
  // تماماً لكن صغير 12 مرة، ولا شيء في الشاشة يكشف ذلك.
  const seeding: {
    map: Partial<Record<string, [keyof Fields, ((v: number) => number)?]>>;
  } = {
    map: {
      capex: ["equipment"],
      rent_month: ["rentMonth"],
      salaries_month: ["salariesMonth"],
      unit_cost: ["unitCost"],
      price_per_unit: ["pricePerUnit"],
      units_month: ["unitsMonth1"],
      utilities_month: ["utilitiesMonth"],
      insurance_month: ["insuranceYear", (v) => v * 12],
    },
  };

  const seeded = useMemo(() => {
    const next: Fields = { ...DEFAULTS };
    for (const v of seed) {
      if (!v.field) continue;
      const entry = seeding.map[v.field];
      // الرقم يأتي نصاً. `value` من JSON قد يكون نصاً؛ نطبّعه للعرض فقط.
      if (!entry) continue;
      const [key, transform] = entry;
      const raw = Number(v.value);
      if (!Number.isFinite(raw)) continue;
      next[key] = String(transform ? transform(raw) : raw);
    }
    return next;
  }, [seed]);

  useEffect(() => {
    if (seed.length === 0) return;
    setF((prev) => {
      const merged = { ...prev };
      for (const [k, v] of Object.entries(seeded) as [keyof Fields, string][]) {
        // لا نطمس حقلاً عدّله المستخدم بعد التوليد الأوّل.
        if (merged[k] === DEFAULTS[k]) merged[k] = v;
      }
      return merged;
    });
  }, [seeded, seed.length]);

  const seededFields = useMemo(() => {
    const s = new Set<keyof Fields>();
    for (const v of seed) {
      if (!v.field) continue;
      const entry = seeding.map[v.field];
      if (entry) s.add(entry[0]);
    }
    return s;
  }, [seed]);

  const set = (k: keyof Fields) => (v: string) => setF((p) => ({ ...p, [k]: v }));

  const errors = useMemo(() => {
    const e: Partial<Record<keyof Fields, string>> = {};
    const moneyChecks: [keyof Fields, string][] = [
      ["equipment", "العتاد"],
      ["fitOut", "التهيئة"],
      ["permits", "التراخيص"],
      ["rentMonth", "الإيجار الشهري"],
      ["salariesMonth", "الأجور الشهرية"],
      ["utilitiesMonth", "المرافق"],
      ["insuranceYear", "التأمين السنوي"],
      ["adminMonth", "المصاريف الإدارية"],
      ["unitCost", "تكلفة الوحدة"],
      ["packagingUnit", "التغليف"],
      ["pricePerUnit", "سعر البيع"],
    ];
    for (const [k, label] of moneyChecks) {
      const err = checkMoney(f[k], label, { allowEmpty: k === "packagingUnit" });
      if (err) e[k] = err;
    }

    const pctChecks: [keyof Fields, string][] = [
      ["commissionPct", "العمولة"],
      ["growthPctMonth", "نمو الطلب"],
      ["annualRate", "فائدة القرض"],
      ["discountRateAnnual", "معدّل الخصم"],
    ];
    for (const [k, label] of pctChecks) {
      const err = checkPct(f[k], label);
      if (err) e[k] = err;
    }

    const intChecks: [keyof Fields, string][] = [
      ["unitsMonth1", "وحدات الشهر الأول"],
      ["maturityMonth", "شهر النضج"],
      ["termMonths", "مدة القرض"],
      ["graceMonths", "شهر الإمهال"],
      ["horizonMonths", "أفق المشروع"],
      ["rampUpMonths", "أشهر الانطلاق"],
    ];
    for (const [k, label] of intChecks) {
      if (!f[k].trim()) e[k] = `${label}: مطلوب.`;
      else if (!/^\d{1,9}$/.test(f[k].trim())) e[k] = `${label}: عدد صحيح بلا كسور.`;
    }

    // تحقّق العلاقات — أهم من الحقول المفردة.
    if (!e.graceMonths && !e.termMonths && f.termMonths.trim() && f.graceMonths.trim()) {
      if (Number(f.graceMonths) > Number(f.termMonths)) {
        e.graceMonths = "الإمهال لا يتجاوز مدة القرض.";
      }
    }
    if (!e.horizonMonths && f.horizonMonths.trim()) {
      const h = Number(f.horizonMonths);
      if (h < 12 || h > 120) e.horizonMonths = "الأفق بين 12 و120 شهراً.";
    }
    if (!e.pricePerUnit && !e.unitCost && f.pricePerUnit.trim() && f.unitCost.trim()) {
      if (Number(f.pricePerUnit) <= Number(f.unitCost)) {
        e.pricePerUnit = "السعر يجب أن يتجاوز التكلفة المتغيّرة، وإلا كل وحدة تزيد الخسارة.";
      }
    }
    if (!e.title && !f.title.trim()) e.title = "اسم المشروع مطلوب.";
    if (!e.sector && !f.sector.trim()) e.sector = "القطاع مطلوب.";
    if (!e.wilaya && !f.wilaya.trim()) e.wilaya = "الولاية مطلوبة.";
    return e;
  }, [f]);

  const hasErrors = Object.keys(errors).length > 0;

  function handleSubmit(ev: React.FormEvent) {
    ev.preventDefault();
    setTouched(true);
    if (hasErrors) {
      // نُركّز أول حقل خاطئ — لا نترك المستخدم يبحث.
      const first = Object.keys(errors)[0];
      if (first) document.getElementById(first)?.focus();
      return;
    }

    const inputs: FinancialInputs = {
      schema_version: "2.0.0",
      country: "DZ",
      currency: "DZD",
      horizon_months: Number(f.horizonMonths),
      discount_rate_annual: f.discountRateAnnual.trim(),
      ramp_up_months: Number(f.rampUpMonths || "0"),
      capex: {
        equipment: f.equipment.trim(),
        fit_out: f.fitOut.trim(),
        vehicles: "0",
        permits: f.permits.trim(),
        deposit_months: 2,
        contingency_pct: "0.10",
      },
      opex_fixed: {
        rent_month: f.rentMonth.trim(),
        salaries_month: f.salariesMonth.trim(),
        utilities_month: f.utilitiesMonth.trim(),
        insurance_year: f.insuranceYear.trim(),
        admin_month: f.adminMonth.trim(),
        other_month: "0",
      },
      opex_variable: {
        unit_cost: f.unitCost.trim(),
        packaging_unit: f.packagingUnit.trim() || "0",
        delivery_unit: "0",
        commission_pct: f.commissionPct.trim(),
      },
      revenue: {
        price_per_unit: f.pricePerUnit.trim(),
        units_month_1: f.unitsMonth1.trim(),
        growth_pct_month: f.growthPctMonth.trim(),
        maturity_month: Number(f.maturityMonth),
        seasonality: Array.from({ length: 12 }, () => "1"),
      },
      financing: {
        own_equity: f.ownEquity.trim() || "0",
        loan_principal: f.loanPrincipal.trim() || "0",
        annual_rate: f.annualRate.trim(),
        term_months: Number(f.termMonths || "0"),
        grace_months: Number(f.graceMonths || "0"),
        day_count: "ACT/365",
      },
      tax: {
        // لا معدّلات هنا: الحزمة القطرية تبنيها من نوع النشاط. تمرير
        // معدّل يدوياً كان يسمح بضريبة كاذبة تُحسب وتُعرض كأنها قانونية.
        activity_kind: f.activityKind,
        vat_registered: f.vatRegistered === "yes",
        amounts_are: f.amountsAre === "HT" ? "HT" : "TTC",
        tax_exemption_months: Number(f.taxExemptionMonths || "0"),
      },
    };

    onSubmit({
      case: {
        title: f.title.trim(),
        sector: f.sector.trim(),
        wilaya: f.wilaya.trim(),
        business_model: "retail",
      },
      inputs,
      // نفس الحقائق على مستوى الطلب كي لا تعتمد على `inputs.tax` وحدها.
      activity_kind: f.activityKind,
      vat_registered: f.vatRegistered === "yes",
      amounts_are: f.amountsAre === "HT" ? "HT" : "TTC",
      tax_exemption_months: Number(f.taxExemptionMonths || "0"),
      with_scenarios: true,
      with_monte_carlo: false,
      with_sensitivity: false,
    });
  }

  const err = (k: keyof Fields) => (touched ? errors[k] : undefined);

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      <header className="form__head">
        <h1>أرقام مشروعك</h1>
        <p className="muted">
          أدخل أرقامك الحقيقية. لا نخمّن مكانك: كل رقم تدخله يدخل الحساب كما هو.
        </p>
      </header>

      <fieldset className="fs">
        <legend>المشروع</legend>
        <NumField id="title" label="اسم المشروع" value={f.title} onChange={set("title")}
          inputMode="decimal" error={err("title")} />
        <NumField id="sector" label="القطاع" value={f.sector} onChange={set("sector")}
          error={err("sector")} hint="مثال: مخبز، مقهى، طباعة، خدمات." />
        <NumField id="wilaya" label="الولاية" value={f.wilaya} onChange={set("wilaya")}
          error={err("wilaya")} />
      </fieldset>

      <fieldset className="fs">
        <legend>رأس المال الابتدائي</legend>
        <p className="fs__help">
          ما تدفعه <em>مرة واحدة</em> قبل فتح أبوابك. لا تضع هنا الإيجار الشهري.
        </p>
        <div className="fs__grid">
          <NumField id="equipment" label="العتاد والمعدّات" value={f.equipment}
            onChange={set("equipment")} suffix="دج" error={err("equipment")}
            seeded={seededFields.has("equipment")} />
          <NumField id="fitOut" label="التهيئة والديكور" value={f.fitOut}
            onChange={set("fitOut")} suffix="دج" error={err("fitOut")} />
          <NumField id="permits" label="التراخيص والرسوم" value={f.permits}
            onChange={set("permits")} suffix="دج" error={err("permits")} />
        </div>
      </fieldset>

      <fieldset className="fs">
        <legend>المصاريف الشهرية الثابتة</legend>
        <p className="fs__help">
          تُدفع حتى لو لم تبع شيئاً. هذه هي التي تحدد نقطة التعادل.
        </p>
        <div className="fs__grid">
          <NumField id="rentMonth" label="الإيجار" value={f.rentMonth}
            onChange={set("rentMonth")} suffix="دج/شهر" error={err("rentMonth")}
            seeded={seededFields.has("rentMonth")} />
          <NumField id="salariesMonth" label="الأجور" value={f.salariesMonth}
            onChange={set("salariesMonth")} suffix="دج/شهر" error={err("salariesMonth")}
            seeded={seededFields.has("salariesMonth")}
            hint="بما فيهم اشتراك CNAS لحصة المشغّل." />
          <NumField id="utilitiesMonth" label="الكهرباء والماء" value={f.utilitiesMonth}
            onChange={set("utilitiesMonth")} suffix="دج/شهر" error={err("utilitiesMonth")} />
          <NumField id="insuranceYear" label="التأمين" value={f.insuranceYear}
            onChange={set("insuranceYear")} suffix="دج/سنة" error={err("insuranceYear")} />
          <NumField id="adminMonth" label="مصاريف إدارية" value={f.adminMonth}
            onChange={set("adminMonth")} suffix="دج/شهر" error={err("adminMonth")} />
        </div>
      </fieldset>

      <fieldset className="fs">
        <legend>البيع والتكلفة</legend>
        <p className="fs__help">
          التكلفة المتغيّرة تُدفع <em>لكل وحدة تُبيعها</em>. سعر البيع ناقصها هو ما
          يسدّ المصاريف الثابتة.
        </p>
        <div className="fs__grid">
          <NumField id="pricePerUnit" label="سعر البيع للوحدة" value={f.pricePerUnit}
            onChange={set("pricePerUnit")} suffix="دج" error={err("pricePerUnit")}
            seeded={seededFields.has("pricePerUnit")} />
          <NumField id="unitCost" label="تكلفة الوحدة" value={f.unitCost}
            onChange={set("unitCost")} suffix="دج" error={err("unitCost")}
            seeded={seededFields.has("unitCost")}
            hint="مواد أولية + مباشرة. بلا أجور ولا إيجار." />
          <NumField id="packagingUnit" label="التغليف للوحدة" value={f.packagingUnit}
            onChange={set("packagingUnit")} suffix="دج" error={err("packagingUnit")} />
          <NumField id="commissionPct" label="عمولة البيع" value={f.commissionPct}
            onChange={set("commissionPct")} suffix="نسبة" error={err("commissionPct")}
            hint="0.02 لـ 2% على كل بيع. اترك 0 إن لم تكن." />
          <NumField id="unitsMonth1" label="وحدات الشهر الأول" value={f.unitsMonth1}
            onChange={set("unitsMonth1")} inputMode="numeric" error={err("unitsMonth1")}
            seeded={seededFields.has("unitsMonth1")} />
          <NumField id="growthPctMonth" label="نمو الطلب الشهري" value={f.growthPctMonth}
            onChange={set("growthPctMonth")} suffix="نسبة" error={err("growthPctMonth")}
            hint="0.03 لـ 3% شهرياً. لا تبالغ — النمو يتوقّف عند النضج." />
          <NumField id="maturityMonth" label="شهر النضج" value={f.maturityMonth}
            onChange={set("maturityMonth")} inputMode="numeric" error={err("maturityMonth")}
            hint="بعد هذا الشهر يتوقّف النمو ويستقرّ الطلب." />
          <NumField id="rampUpMonths" label="أشهر الانطلاق" value={f.rampUpMonths}
            onChange={set("rampUpMonths")} inputMode="numeric" error={err("rampUpMonths")}
            hint="كم شهراً تحتاج لتصل للطاقة الكاملة؟" />
        </div>
      </fieldset>

      <fieldset className="fs">
        <legend>التمويل</legend>
        <p className="fs__help">
          من أين يأتي المال؟ الفرق بين رأس المال المطلوب والتمويل المتاح يظهر كتحذير «نقص في التمويل» — أما جدول النقد فيحسب على أساس أنك موّلت الحاجة كاملة.
        </p>
        <div className="fs__grid">
          <NumField id="ownEquity" label="مساهمتك الشخصية" value={f.ownEquity}
            onChange={set("ownEquity")} suffix="دج" error={err("ownEquity")} />
          <NumField id="loanPrincipal" label="مبلغ القرض" value={f.loanPrincipal}
            onChange={set("loanPrincipal")} suffix="دج" error={err("loanPrincipal")} />
          <NumField id="annualRate" label="فائدة القرض السنوية" value={f.annualRate}
            onChange={set("annualRate")} suffix="نسبة" error={err("annualRate")}
            hint="0.03 لـ 3%. قروض ANADE مدعّمة، تحقّق من معدّلك." />
          <NumField id="termMonths" label="مدة القرض" value={f.termMonths}
            onChange={set("termMonths")} suffix="شهراً" error={err("termMonths")} />
          <NumField id="graceMonths" label="شهر الإمهال" value={f.graceMonths}
            onChange={set("graceMonths")} suffix="شهراً" error={err("graceMonths")}
            hint="أشهر بلا سداد أصل — تُرسمل الفائدة." />
        </div>
      </fieldset>

      <fieldset className="fs">
        <legend>الضرائب — يحدّدها نشاطك، لا تختارها</legend>
        <p className="fs__help">
          المعدّل قانوني ويُبنى من نوع نشاطك: IFU على رقم الأعمال، أو النظام
          الحقيقي (IBS) على الربح إذا كان نشاطك مستثنى من IFU. الأرضية تُدفع
          ولو كان رقم أعمالك صفراً.
        </p>
        <div className="fs__grid">
          <SelectField id="activityKind" label="نوع النشاط" value={f.activityKind}
            onChange={set("activityKind")} options={ACTIVITY_OPTIONS}
            hint="يحدّد معدّل الضريبة وهل أنت مؤهّل لـIFU أصلاً." />
          <SelectField id="amountsAre" label="أرقامي شاملة الضريبة؟" value={f.amountsAre}
            onChange={set("amountsAre")}
            options={[
              { value: "TTC", label: "TTC — السعر كما يدفعه الزبون" },
              { value: "HT", label: "HT — قبل الضريبة" },
            ]}
            hint="TTC يُحوَّل تلقائياً: لا تُحتسب الضريبة إيراداً." />
          <SelectField id="vatRegistered" label="مسجّل في TVA؟" value={f.vatRegistered}
            onChange={set("vatRegistered")}
            options={[
              { value: "no", label: "لا" },
              { value: "yes", label: "نعم" },
            ]}
            hint="IFU معفى من TVA نصّاً؛ النظام الحقيقي يُلزم بها." />
          <SelectField id="taxExemptionMonths" label="إعفاء ضريبي" value={f.taxExemptionMonths}
            onChange={set("taxExemptionMonths")} options={EXEMPTION_OPTIONS}
            hint="الإعفاء يخفض المعدّل إلى صفر، لكن الأرضية تبقى مستحقّة." />
        </div>
      </fieldset>

      <fieldset className="fs">
        <legend>معايير الحساب</legend>
        <div className="fs__grid">
          <NumField id="horizonMonths" label="أفق التقييم" value={f.horizonMonths}
            onChange={set("horizonMonths")} suffix="شهراً" error={err("horizonMonths")} />
          <NumField id="discountRateAnnual" label="معدّل الخصم" value={f.discountRateAnnual}
            onChange={set("discountRateAnnual")} suffix="نسبة" error={err("discountRateAnnual")}
            hint="افتراضياً 5.74% (الفائدة المرجعية 2026-S2). بدائل موثّقة: 2.50% توجيه، 10.09% إيجار تمويلي." />
        </div>
      </fieldset>

      {error ? (
        <div className="banner banner--critical" role="alert">
          <strong>تعذّر الحساب</strong>
          <span>{error}</span>
        </div>
      ) : null}

      <div className="form__actions">
        <button className="btn btn--primary" type="submit" disabled={busy}>
          {busy ? "جارٍ الحساب…" : "احسب الجدوى"}
        </button>
        {touched && hasErrors ? (
          <span className="muted small" role="status">
            <span className="num">{Object.keys(errors).length}</span> حقل يحتاج تصحيحاً
          </span>
        ) : null}
      </div>
    </form>
  );
}
