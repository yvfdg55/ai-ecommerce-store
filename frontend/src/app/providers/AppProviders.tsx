/**
 * مزودات التطبيق: TanStack Query لحالة الخادم + التدويل + مزامنة الجلسة.
 * عند أول تحميل بجلسة محفوظة: محاولة تحديث التوكن (Refresh Rotation)
 * ثم جلب المستخدم الحالي — أي فشل يمسح الجلسة المحلية بهدوء.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

import { LocaleProvider } from "@/i18n";
import { authService } from "@/services/api";
import { ApiClientError } from "@/services/http";
import { useSessionStore } from "@/store/session";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
    mutations: { retry: 0 },
  },
});

function SessionBootstrap() {
  const accessToken = useSessionStore((s) => s.accessToken);
  const refreshToken = useSessionStore((s) => s.refreshToken);
  const setUser = useSessionStore((s) => s.setUser);
  const setTokens = useSessionStore((s) => s.setTokens);
  const clear = useSessionStore((s) => s.clear);
  const booted = useRef(false);

  useEffect(() => {
    if (booted.current) return;
    booted.current = true;
    if (!accessToken && !refreshToken) return;

    let cancelled = false;
    void (async () => {
      try {
        let token = accessToken;
        if (refreshToken) {
          const pair = await authService.refresh(refreshToken);
          if (cancelled) return;
          setTokens(pair.access_token, pair.refresh_token);
          token = pair.access_token;
        }
        if (!token) return;
        const user = await authService.me({ token });
        if (!cancelled) setUser(user);
      } catch (err) {
        if (cancelled) return;
        // جلسة مرفوضة من الخادم (401) = امسح محليًا؛ أخطاء شبكة عابرة لا تمسح الجلسة
        if (err instanceof ApiClientError && err.isUnauthorized) clear();
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [accessToken, refreshToken, setTokens, setUser, clear]);

  return null;
}

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={queryClient}>
      <LocaleProvider>
        <SessionBootstrap />
        {children}
      </LocaleProvider>
    </QueryClientProvider>
  );
}
