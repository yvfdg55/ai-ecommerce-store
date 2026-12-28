"""مهام المخزون: تحرير الحجوزات المنتهية دوريًا."""

from __future__ import annotations

from celery import shared_task

from .services import expire_stale_reservations


@shared_task
def expire_reservations_task(limit: int = 200) -> int:
    return expire_stale_reservations(limit=limit)
