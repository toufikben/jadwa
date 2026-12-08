/**
 * عميل API — الطبقة الوحيدة التي تتحدّث HTTP.
 *
 * قاعدة المال: كل مبلغ يبقى نصاً في كل مسار. لا `parseFloat`، لا `Number()`.
 * لماذا: 1,419,000.00 دج ÷ 60 شهراً بجمع float يُنتج فروقاً تراكمية.
 * التحويل إلى Decimal يحدث في Python فقط. الواجهة تنقل وتُنسّق للعرض.
 */
import type {
  ComputeRequest,
  ComputeResponse,
  IntakeResponse,
  PackInfoOut,
  HealthOut,
  WarningOut,
} from "./types.gen";

const BASE = import.meta.env["VITE_API_BASE"] ?? "/api";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch (cause) {
    // الشبكة سقطت — رسالة للمستخدم لا stack trace.
    throw new ApiError(0, "تعذّر الاتصال بخدمة الحساب المحلية. هل تشغيلها؟");
  }

  if (!res.ok) {
    let detail = `خطأ ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail)) {
        // أخطاء تحقّق Pydantic: نُظهر الحقل والسبب، لا «422» فقط.
        detail = body.detail
          .map((e: { loc?: unknown[]; msg?: string }) => {
            const loc = Array.isArray(e.loc) ? e.loc.filter((x) => x !== "body").join(".") : "";
            return loc ? `${loc}: ${e.msg ?? "غير صالح"}` : (e.msg ?? "غير صالح");
          })
          .join(" · ");
      }
    } catch {
      /* جسم غير JSON — نُبقي الرسالة العامة */
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthOut>("/health"),

  pack: () => request<PackInfoOut>("/packs/dz"),

  /** استخلاص أرقام من كلام المستخدم. كل قيمة تحمل اقتباسها. */
  intake: (text: string) =>
    request<IntakeResponse>("/intake", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  compute: (req: ComputeRequest) =>
    request<ComputeResponse>("/compute", {
      method: "POST",
      body: JSON.stringify(req),
    }),
};

/** حقول الإدخال التي يعرفها الخادم — مطابقة لـ `INTAKE_REQUIRED_FIELDS`. */
export const INTAKE_LABELS: Record<string, string> = {
  capex: "رأس المال",
  price_per_unit: "سعر البيع",
  unit_cost: "تكلفة الوحدة",
  units_month: "وحدات شهرياً",
  rent_month: "الإيجار",
  salaries_month: "الرواتب",
};

/** رموز التحذيرات → عرض عربي. الرمز من الخادم، النصّ هنا للعرض فقط. */
export const WARNING_LABELS: Record<string, string> = {
  PRICE_AT_OR_BELOW_VARIABLE_COST: "السعر تحت التكلفة المتغيّرة",
  ZERO_CAPEX: "رأس مال صفر",
  FUNDING_GAP: "نقص في التمويل",
  REAL_REGIME_WITHOUT_VAT: "نظام حقيقي بلا TVA",
  IFU_RATE_ZERO: "معدّل IFU صفر",
  IFU_CEILING_EXCEEDED: "تجاوز سقف IFU",
  TAX_EXEMPTION_APPLIED: "إعفاء ضريبي",
  CNAS_EMPLOYER_CONTRIBUTION: "اشتراك CNAS",
  CASNOS_CONTRIBUTION: "اشتراك CASNOS",
  DEPRECIATION_IS_NON_CASH: "الاستهلاك غير نقدي",
  OWNER_DRAW_NOT_EXPENSE: "سحب المالك",
  IRR_NO_CONVERGENCE: "IRR لم يتقارب",
  IRR_OUT_OF_RANGE: "IRR خارج النطاق",
};

export const SEVERITY_ORDER: Record<WarningOut["severity"], number> = {
  critical: 0,
  caution: 1,
  info: 2,
};
