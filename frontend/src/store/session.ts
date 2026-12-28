/**
 * حالة جلسة العميل فقط (docs/11 §7): التوكنات وبيانات المستخدم الحالي.
 * حالة الخادم تبقى في TanStack Query حصرًا — لا تُكرَّر هنا.
 *
 * التوكنات تُحفظ في sessionStorage (تنتهي بإغلاق التبويب) لتقليل نافذة
 * التعرض، وتُمسح فورًا عند تسجيل الخروج أو رفض الجلسة من الخادم.
 */
import { create } from "zustand";

import type { AuthPayload, User } from "@/types/api";

const STORAGE_KEY = "ai-store.session.v1";

interface SessionState {
  accessToken: string | null;
  refreshToken: string | null;
  user: User | null;
  setAuth: (payload: AuthPayload) => void;
  setTokens: (accessToken: string, refreshToken: string) => void;
  setUser: (user: User) => void;
  clear: () => void;
}

function persist(state: Pick<SessionState, "accessToken" | "refreshToken" | "user">): void {
  try {
    sessionStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ accessToken: state.accessToken, refreshToken: state.refreshToken, user: state.user }),
    );
  } catch {
    // بيئة بلا تخزين (وضع خاص مقيد) — الجلسة تبقى في الذاكرة فقط
  }
}

function rehydrate(): Pick<SessionState, "accessToken" | "refreshToken" | "user"> {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return { accessToken: null, refreshToken: null, user: null };
    const parsed = JSON.parse(raw) as Partial<SessionState>;
    return {
      accessToken: typeof parsed.accessToken === "string" ? parsed.accessToken : null,
      refreshToken: typeof parsed.refreshToken === "string" ? parsed.refreshToken : null,
      user: parsed.user ?? null,
    };
  } catch {
    return { accessToken: null, refreshToken: null, user: null };
  }
}

export const useSessionStore = create<SessionState>()((set) => ({
  ...rehydrate(),
  setAuth: (payload) => {
    const next = { accessToken: payload.access_token, refreshToken: payload.refresh_token, user: payload.user };
    persist(next);
    set(next);
  },
  setTokens: (accessToken, refreshToken) => {
    set((state) => {
      const next = { accessToken, refreshToken, user: state.user };
      persist(next);
      return next;
    });
  },
  setUser: (user) => {
    set((state) => {
      persist({ accessToken: state.accessToken, refreshToken: state.refreshToken, user });
      return { user };
    });
  },
  clear: () => {
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // تجاهل — المسح في الذاكرة تم أدناه على أي حال
    }
    set({ accessToken: null, refreshToken: null, user: null });
  },
}));

/** سياق مصادقة خفيف للخدمات: التوكن الحالي أو null */
export function authContext(): { token: string | null } {
  return { token: useSessionStore.getState().accessToken };
}
