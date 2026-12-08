import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import type { ComputeRequest, ComputeResponse, ExtractedValue, HealthOut } from "./types.gen";
import { InputForm } from "./InputForm";
import { FreeText } from "./FreeText";
import { Results } from "./Results";

/**
 * الغلاف — ثلاث حالات فقط: نموذج، حساب، نتيجة.
 *
 * لماذا ثلاث: المستخدم يحتاج أن يعرف أين هو. شاشة واحدة متغيّرة تُربك.
 * لا «معالج خطوات» — الحساب ليس رحلة، هو ضغطة.
 */
export function App() {
  const [data, setData] = useState<ComputeResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthOut | null>(null);
  const [healthError, setHealthError] = useState(false);
  // قيم مقروءة من النصّ الحرّ — تُمرَّر للنموذج كبذرة، لا كحقيقة نهائية.
  const [seed, setSeed] = useState<ExtractedValue[]>([]);

  // فحص الصحة عند الإقلاع: المستخدم يجب أن يعرف باكراً أن الخدمة غير مشغّلة،
  // لا بعد أن يُدخل 30 حقلاً ويضغط «احسب».
  useEffect(() => {
    let cancelled = false;
    api
      .health()
      .then((h) => {
        if (!cancelled) setHealth(h);
      })
      .catch(() => {
        if (!cancelled) setHealthError(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const submit = useCallback(async (req: ComputeRequest) => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.compute(req);
      setData(res);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      if (e instanceof ApiError) {
        setError(e.detail);
      } else {
        setError("خطأ غير متوقّع في الحساب. أعد المحاولة.");
      }
    } finally {
      setBusy(false);
    }
  }, []);

  const reset = useCallback(() => {
    setData(null);
    setError(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  return (
    <div className="shell">
      <header className="topbar">
        <div className="topbar__brand">
          <span className="topbar__mark" aria-hidden="true" />
          <span className="topbar__name">محرّك الجدوى</span>
        </div>

        <div className="topbar__status">
          {healthError ? (
            <span className="pill pill--critical" role="status">
              الخدمة متوقّفة
            </span>
          ) : health === null ? (
            <span className="pill pill--idle" role="status">
              فحص…
            </span>
          ) : health.status === "ok" ? (
            <span className="pill pill--positive" role="status">
              جاهز · {health.packs.join(" · ")}
            </span>
          ) : (
            <span className="pill pill--caution" role="status">
              ناقص الحزمة
            </span>
          )}
        </div>
      </header>

      {healthError ? (
        <div className="banner banner--critical" role="alert">
          <strong>لا اتصال بخدمة الحساب.</strong>
          <span>
            شغّل الخدمة ثم أعد تحميل الصفحة:{" "}
            <code>uvicorn app:app --port 8000</code>
          </span>
        </div>
      ) : null}

      <main className="main">
        {data === null ? (
          <>
            <FreeText onValues={setSeed} />
            <InputForm onSubmit={submit} busy={busy} error={error} seed={seed} />
          </>
        ) : (
          <Results data={data} onReset={reset} />
        )}
      </main>

      <footer className="foot">
        <p>
          كل رقم هنا محسوب بكود حتمي، لا بنموذج لغوي. نفس المدخلات تُعطي نفس
          النتيجة دائماً.
        </p>
        <p className="foot__warn">
          هذه أداة حساب، لا نصيحة استثمار. الأرقام تحقّق من فرضياتك، لا تحلّ
          محلّ سوق حقيقي.
        </p>
      </footer>
    </div>
  );
}
