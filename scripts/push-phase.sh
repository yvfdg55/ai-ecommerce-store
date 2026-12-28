#!/usr/bin/env bash
# push-phase.sh — رفع مرحلة واحدة إلى GitHub بلجنة مستقلة.
# الاستخدام: ./scripts/push-phase.sh "phase-N: وصف المرحلة"
# بدون وسيط: رسالة افتراضية بتاريخ اليوم.
set -euo pipefail

cd "$(dirname "$0")/.."

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "خطأ: هذا المجلد ليس مستودع Git." >&2
  exit 1
fi

BRANCH="$(git rev-parse --abbrev-ref HEAD)"
echo "الفرع الحالي: $BRANCH"

# فحص أسرار مبسط قبل أي التزام (نمط دفاعي أول؛ الفحص الكامل في CI لاحقًا)
if git status --porcelain | grep -qv '^$'; then
  if git diff HEAD 2>/dev/null | grep -Eiq '(api[_-]?key|secret|password|token)\s*[:=]\s*[^[:space:]#]{8,}'; then
    echo "توقف: تم اكتشاف نمط سر محتمل في التغييرات. راجع يدويًا قبل الرفع." >&2
    exit 1
  fi
fi

git add -A

if git diff --cached --quiet; then
  echo "لا توجد تغييرات لرفعها. المرحلة مرفوعة أصلًا أو لا شيء جديد."
  exit 0
fi

MSG="${1:-phase: $(date +%F)}"
echo "اللجنة: $MSG"
git commit -m "$MSG"

echo "الدفع إلى origin/$BRANCH ..."
git push origin "$BRANCH"
echo "تم رفع المرحلة بنجاح إلى GitHub."
