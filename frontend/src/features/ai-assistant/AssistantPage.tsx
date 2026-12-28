/**
 * مساعد التسوق (مستوى 0): محادثة مقيدة بالمصادر فقط.
 * - يعرض حالة التحقق (grounded) صراحة مع كل إجابة.
 * - لا أزرار شراء/دفع من مخرجات النموذج أبدًا (SEC-AI-03) — الروابط الوحيدة
 *   المسموحة هي روابط منتجات المتجر المعروضة كنص، دون تنفيذ أي إجراء.
 * - عند فشل المزود يعرض الخادم بديلًا قواعديًا آمنًا؛ وعند فشل الشبكة
 *   تظهر رسالة واضحة مع إعادة محاولة يدوية آمنة.
 */
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";

import { Alert, ErrorState } from "@/components/common/ui";
import { useLocale } from "@/i18n";
import { aiService } from "@/services/api";
import { authContext } from "@/store/session";
import type { AssistantResult } from "@/types/api";

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  grounded?: boolean;
  source?: string;
}

export function AssistantPage() {
  const { t } = useLocale();
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);

  const mutation = useMutation({
    mutationFn: (q: string) => aiService.assistant(authContext(), q),
    onSuccess: (result: AssistantResult, variables: string) => {
      setTurns((prev) => [
        ...prev,
        { role: "user", text: variables },
        { role: "assistant", text: result.answer, grounded: result.grounded, source: result.source },
      ]);
      setQuestion("");
    },
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const value = question.trim();
    if (!value || mutation.isPending) return;
    mutation.mutate(value);
  }

  return (
    <section className="mx-auto max-w-3xl">
      <h1 className="text-2xl font-bold">{t("assistant.title")}</h1>
      <p className="mt-2 text-muted">{t("assistant.intro")}</p>

      <div aria-live="polite" className="mt-6 space-y-3">
        {turns.length === 0 ? (
          <Alert tone="info">{t("assistant.intro")}</Alert>
        ) : (
          turns.map((turn, index) => (
            <div
              key={index}
              className={
                turn.role === "user"
                  ? "ms-auto max-w-[85%] rounded-2xl bg-brand px-4 py-3 text-white"
                  : "me-auto max-w-[85%] rounded-2xl border border-slate-200 bg-surface px-4 py-3 text-ink"
              }
            >
              <p className="whitespace-pre-line">{turn.text}</p>
              {turn.role === "assistant" ? (
                <p className="mt-2 text-xs">
                  <span
                    className={`rounded-full px-2 py-0.5 font-medium ${
                      turn.grounded ? "bg-green-100 text-success" : "bg-amber-100 text-warning"
                    }`}
                  >
                    {turn.grounded ? t("assistant.grounded") : t("assistant.ungrounded")}
                  </span>
                  {turn.source ? <span className="ms-2 text-muted" dir="ltr">({turn.source})</span> : null}
                </p>
              ) : null}
            </div>
          ))
        )}
        {mutation.isPending ? (
          <p role="status" className="text-muted">{t("common.loading")}</p>
        ) : null}
        {mutation.isError ? (
          <div>
            <ErrorState error={mutation.error} />
            <p className="mt-2 text-sm text-muted">{t("assistant.error")}</p>
          </div>
        ) : null}
      </div>

      <form onSubmit={onSubmit} className="mt-6 flex gap-2">
        <label className="sr-only" htmlFor="assistant-question">{t("assistant.placeholder")}</label>
        <input
          id="assistant-question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={t("assistant.placeholder")}
          maxLength={1000}
          className="min-h-11 flex-1 rounded-lg border border-slate-300 px-3 py-2 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand-light"
        />
        <button
          type="submit"
          disabled={mutation.isPending || !question.trim()}
          className="min-h-11 rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-dark disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          {t("assistant.ask")}
        </button>
      </form>
    </section>
  );
}
