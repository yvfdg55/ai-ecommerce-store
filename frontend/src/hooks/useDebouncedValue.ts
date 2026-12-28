import { useEffect, useState } from "react";

/** تأخير تحديث القيمة (بحث فوري) — يقلل طلبات API دون إخفاء نتائج */
export function useDebouncedValue<T>(value: T, delayMs = 300): T {
  const [debounced, setDebounced] = useState<T>(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);

  return debounced;
}
