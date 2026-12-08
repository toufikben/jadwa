// ملف مولَّد آلياً — لا تُعدّله باليد.
// المصدر: openapi.json من services/api/app.py عبر ops/ci/gen_types.py
// إعادة التوليد: python ops/ci/gen_types.py

/* eslint-disable */

/**
 * مبلغ مالي كنصّ عشري — لا رقم JS.
 *
 * لماذا: JSON لا يحمل Decimal، وfloat في JS يفقد الدقة عند الجمع.
 * المال يبقى نصاً حتى الطرف الأخير؛ التحويل إلى Decimal في Python فقط.
 */
export type MoneyString = string;

/** الاستثمار الابتدائي. مدّة الصلاحية مطلوبة لأن الاستهلاك يغيّر الوعاء الضريبي. */
export interface Capex {
  equipment?: MoneyString;
  fit_out?: MoneyString;
  vehicles?: MoneyString;
  permits?: MoneyString;
  deposit_months?: number;
  contingency_pct?: MoneyString;
  equipment_life_years?: number;
  fit_out_life_years?: number;
  vehicles_life_years?: number;
}

/** بيانات وصفية للحالة — لا تدخل الحساب، تدخل التقرير. */
export interface CaseMeta {
  title: string;
  sector: string;
  wilaya: string;
  city?: string | null;
  business_model?: "retail" | "cafe" | "services" | "production" | "marketplace";
}

/** طلب حساب جدوى — المدخلات المالية + البيانات الوصفية. */
export interface ComputeRequest {
  case: CaseMeta;
  inputs: FinancialInputs;
  /** استخدم معدّلات الضرائب من الحزمة القطرية بدل قيم الطلب. False يسمح بتجاوز صريح للتشخيص — ولا يُستخدم في الإنتاج. */
  use_country_pack_tax?: boolean;
  /** نوع النشاط (مفتاح في activity_kinds). يحدّد معدّل IFU و IBS، وهل النشاط مؤهّل لـIFU أصلاً. نشاط مستثنى ⇒ النظام الحقيقي إجبارياً. None ⇒ يؤخذ من `inputs.tax.activity_kind`. */
  activity_kind?: string | null;
  /** مسجّل في TVA؟ None ⇒ من `inputs.tax`. */
  vat_registered?: boolean | null;
  /** هل المبالغ المُدخلة شاملة TVA؟ يشمل سعر البيع وكل تكاليف الوحدة (مواد، تغليف، توصيل) — تُحوَّل معاً بقاعدة واحدة. None ⇒ من `inputs.tax`. */
  amounts_are?: "TTC" | "HT" | null;
  /** أشهر الإعفاء الضريبي (ANADE 36، منطقة ترقية 72، +24 عن 3 وظائف). الحد الأدنى يبقى مستحقاً أثناءه. None ⇒ من `inputs.tax`. */
  tax_exemption_months?: number | null;
  with_scenarios?: boolean;
  with_monte_carlo?: boolean;
  with_sensitivity?: boolean;
  monte_carlo_iterations?: number;
  monte_carlo_seed?: number;
  monte_carlo_price_range_pct?: MoneyString;
  monte_carlo_demand_range_pct?: MoneyString;
  monte_carlo_cost_range_pct?: MoneyString;
}

export interface ComputeResponse {
  schema_version: string;
  engine_version: string;
  inputs_hash: string;
  country: string;
  currency: string;
  horizon_months: number;
  discount_rate_annual: string;
  headline: HeadlineOut;
  monthly: MonthlyRowOut[];
  scenarios?: ScenarioOut[];
  monte_carlo?: MonteCarloOut | null;
  sensitivity?: SensitivityOut[];
  warnings?: WarningOut[];
  pack_version?: string | null;
  pending_verifications?: string[];
}

/** رقم واحد مستخلَص، مع اقتباسه. `field=None` يعني: يحتاج إسناداً. `start`/`end` تسمح للواجهة بتظليل النصّ الأصلي الذي جاء منه الرقم — المستخدم يرى بعينه ما قرأه النظام، لا يثق برقم مجرَّد. */
export interface ExtractedValue {
  value: string;
  quote: string;
  start: number;
  end: number;
  field: string | null;
  label_ar: string;
  is_plausible: boolean;
}

export interface FinancialInputs {
  schema_version?: string;
  country?: string;
  currency?: string;
  horizon_months?: number;
  discount_rate_annual?: MoneyString;
  ramp_up_months?: number;
  capex: Capex;
  working_capital?: WorkingCapital;
  opex_fixed: OpexFixed;
  opex_variable: OpexVariable;
  revenue: Revenue;
  financing: Financing;
  tax: TaxRegime;
  scenarios?: ScenarioAssumptions;
  sensitivity?: SensitivityAssumptions;
  owner_draw_month?: MoneyString;
}

/** التمويل — يدعم القرض المزدوج لبرامج ANADE/ANGEM. لماذا قرضان لا قرض: ANADE = 25% بلا فوائد + 70% بنكي بفائدة مدعّمة. تمثيله كقرض تجاري واحد بـ 5% يُبالغ في الكلفة ويُحبط مشروعاً سليماً. */
export interface Financing {
  own_equity?: MoneyString;
  loan_principal?: MoneyString;
  annual_rate?: MoneyString;
  term_months?: number;
  grace_months?: number;
  day_count?: "ACT/360" | "ACT/365" | "30E/360";
  soft_loan_principal?: MoneyString;
  soft_loan_annual_rate?: MoneyString;
  soft_loan_term_months?: number;
  soft_loan_grace_months?: number;
  bank_rate_subsidy_pct?: MoneyString;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

/** أرقام الصدارة — ما يراه المستخدم أولاً. */
export interface HeadlineOut {
  npv: string;
  irr: string | null;
  irr_note?: string | null;
  payback_month?: number | null;
  initial_capex: string;
  working_capital_need?: string;
  bep_units_month: string;
  bep_value_month: string;
  safety_margin_pct?: string;
  stress?: StressOut | null;
  dscr_min?: string | null;
  gross_margin_pct: string;
  runway_months: string;
  first_cash_negative_month?: number | null;
  peak_funding_gap: string;
  ifu_exit_year?: number | null;
}

export interface HealthOut {
  status: "ok" | "degraded";
  engine_version: string;
  packs: string[];
  detail_ar?: string;
}

/** حقل واحد استُخرج له أكثر من رقم مختلف. هذا ليس تفصيلاً: «سعر القهوة 80 دج وسعر العصير 120 دج» يُنتج قيمتين للحقل نفسه. الواجهة التي تأخذ الأخيرة تُغيّر النتيجة بلا أن يقول المستخدم شيئاً. الإعلان الصريح أرخص من صمت يُنتج رقماً خاطئاً. */
export interface IntakeConflict {
  field: string;
  label_ar: string;
  values: string[];
  quotes: string[];
}

/** نصّ حرّ من المستخدم — لا أرقام مُمرَّرة مباشرة. `text` هو المصدر الوحيد. لا يوجد حقل `hints` ولا `assumed_values`: أي رقم لا يوجد حرفياً في `text` سيُرفض بـ 422، لا يُكمَل افتراضاً. */
export interface IntakeRequest {
  text: string;
}

/** نتيجة الاستخلاص. كل قيمة فيها مُتحقَّق منها بالاقتباس. */
export interface IntakeResponse {
  values: ExtractedValue[];
  covered_fields: string[];
  missing_fields: string[];
  conflicts?: IntakeConflict[];
  note_ar: string;
}

/** توزيع سيناريوهات **المستخدم** — لا احتمال نجاح. `share_of_scenarios_positive` بدل `p_npv_positive`: الكلمة الأولى توحي باحتمال حقيقي، وهذه نسبة من سيناريوهات عرّفها المستخدم بمداه. */
export interface MonteCarloOut {
  iterations: number;
  seed: number;
  share_of_scenarios_positive: string;
  share_with_cash_shortfall: string;
  npv_p5: string;
  npv_p25: string;
  npv_p50: string;
  npv_p75: string;
  npv_p95: string;
  price_range_pct?: string;
  demand_range_pct?: string;
  cost_range_pct?: string;
  disclaimer_ar?: string;
}

/** صفّ شهري — العقد الصريح لما كان `dict` غير مُعرَّف. لماذا عقد صريح: `list[dict]` في OpenAPI يصبح `Record<string, unknown>[]` في TypeScript. الواجهة تُلوّن الصفوف بالأخضر/الأحمر حسب `is_cash_negative`، وبلا نوع يبقى هذا التمييز غير مفحوص وقت البناء. */
export interface MonthlyRowOut {
  month: number;
  units: string;
  price: string;
  revenue: string;
  cogs: string;
  opex: string;
  ebitda: string;
  depreciation?: string;
  taxable_base?: string;
  tax: string;
  vat_due?: string;
  debt_service: string;
  owner_draw?: string;
  net_cash_flow: string;
  cumulative_cash: string;
  is_cash_negative: boolean;
  social_employer?: string;
  casnos?: string;
}

/** المصاريف الثابتة الشهرية. `salaries_month` = **الأجر الخام فقط**. المحرّك يضيف 26% اشتراك مشغّل. تضمين الاشتراك هنا ثم إضافة 26% مجدّداً = مضاعفة خفية. الفصل صريح. */
export interface OpexFixed {
  rent_month?: MoneyString;
  salaries_month?: MoneyString;
  utilities_month?: MoneyString;
  insurance_year?: MoneyString;
  admin_month?: MoneyString;
  other_month?: MoneyString;
}

export interface OpexVariable {
  unit_cost?: MoneyString;
  packaging_unit?: MoneyString;
  delivery_unit?: MoneyString;
  commission_pct?: MoneyString;
}

export interface PackInfoOut {
  code: string;
  name_ar: string;
  currency: string;
  currency_symbol: string;
  locale: string;
  timezone: string;
  day_count: string;
  pack_version: string;
  verified_at: string;
  tax_rates: Record<string, string>;
  contribution_rates: Record<string, Record<string, string>>;
  pending_verifications: string[];
  official_sources: (Record<string, string>)[];
}

export interface Revenue {
  price_per_unit: MoneyString;
  units_month_1: MoneyString;
  growth_pct_month?: MoneyString;
  maturity_month?: number;
  seasonality?: MoneyString[];
  unit_label?: string;
  working_days_month?: number;
}

/** شدّات السيناريوهات الثلاثة — **فرضيات معلنة، لا معرفة سوقية**. الخطأ السابق: ±40% طلب و±10% سعر و+15% تكلفة كانت مكتوبة داخل `scenarios.py` كأنها حقائق. لا مصدر لها، ولا يستطيع المستخدم رؤيتها ولا تعديلها، وتُعرض بعد ذلك كأنها «تحليل». الآن: هي حقول مدخلات بقيم افتراضية معقولة، تُعرض في الواجهة، وقابلة للتعديل. والمحرّك يُصدّر الشدّة المطبَّقة مع كل سيناريو حتى لا تُخفى. */
export interface ScenarioAssumptions {
  pessimistic_demand_pct?: MoneyString;
  pessimistic_price_pct?: MoneyString;
  pessimistic_cost_pct?: MoneyString;
  optimistic_demand_pct?: MoneyString;
  optimistic_price_pct?: MoneyString;
  optimistic_cost_pct?: MoneyString;
}

export interface ScenarioOut {
  name: "pessimistic" | "base" | "optimistic";
  npv: string;
  irr: string | null;
  payback_month: number | null;
  first_cash_negative_month: number | null;
  peak_funding_gap: string;
  dscr_min: string | null;
  demand_shift_pct?: string;
  price_shift_pct?: string;
  cost_shift_pct?: string;
}

/** مدى الحساسية — ±20% السابق كان ثابتاً في الكود بلا إعلان. */
export interface SensitivityAssumptions {
  delta_pct?: MoneyString;
}

export interface SensitivityOut {
  variable: string;
  label_ar: string;
  npv_low: string;
  npv_high: string;
  impact: string;
  swing_pct: string;
  delta_pct?: string;
}

/** كم يمكن أن تنقص المبيعات قبل الخسارة — بديل «احتمال النجاح». */
export interface StressOut {
  bep_units: string;
  avg_units: string;
  tolerance_pct: string | null;
  verdict: "already_below_bep" | "very_fragile" | "fragile" | "moderate" | "robust" | "insufficient_data";
}

/** الضرائب تُقرأ من country_pack، لا تُثبَّت في الكود. ══ لماذا حقول كثيرة لا `rate` واحدة ══ خطأ الإصدار 1: `ifu_rate=0.05` و`ibs_rate=0.19` مفردان. الأثر: خدمات محسوبة بـ5% بدل 12% (نصف الضريبة)، والانتقال إلى 19% بدل 26% (7 نقاط أقل) — أي أن كل مشروع «يبدو» أربح مما هو. */
export interface TaxRegime {
  regime?: "ifu" | "ibs" | "exempt";
  activity_kind?: string;
  ifu_eligible?: boolean;
  ifu_rate?: MoneyString;
  ifu_ceiling?: MoneyString;
  ifu_minimum_annual?: MoneyString;
  ibs_rate?: MoneyString;
  ibs_minimum_annual?: MoneyString;
  vat_rate?: MoneyString;
  vat_registered?: boolean;
  amounts_are?: "TTC" | "HT";
  cnas_employer_pct?: MoneyString;
  casnos_annual?: MoneyString;
  casnos_in_opex?: boolean;
  tax_exemption_months?: number;
  exemption_keeps_minimum?: boolean;
}

export interface ValidationError {
  loc: (string | number)[];
  msg: string;
  type: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

/** تحذير مبني — لماذا لا نصّ حرّ قائمة؟ تحذير نصّي واحد لا يمكن للواجهة ترجمته ولا ترتيبه ولا ربطه بحقل. */
export interface WarningOut {
  code: string;
  severity: "info" | "caution" | "critical";
  message_ar: string;
  field?: string | null;
}

/** رأس المال العامل — النقد الذي يُدفع **قبل** أول زبون. غيابه هو سبب فشل مشاريع تبدو مربحة: مخزون ابتدائي، إيجار مسبق، وذمم مدينة تُجمّد النقد 30-60 يوماً. */
export interface WorkingCapital {
  initial_stock?: MoneyString;
  receivable_days?: number;
  payable_days?: number;
  cash_buffer_months?: number;
}

export const API_PATHS = {
  compute: "/compute",
  health: "/health",
  intake: "/intake",
  packs_dz: "/packs/dz",
} as const;
