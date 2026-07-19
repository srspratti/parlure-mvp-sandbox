"""SuperMemo-2 spaced repetition algorithm."""
from datetime import datetime, timezone, timedelta


def sm2_update(ef: float, interval: int, repetitions: int, quality: int) -> tuple[float, int, int, str]:
    """Return new (ef, interval_days, repetitions, next_due_iso).

    quality: 0 = again, 3 = hard, 4 = good, 5 = easy (0..5)
    """
    q = max(0, min(5, quality))
    if q < 3:
        # Failed: reset repetitions
        repetitions = 0
        interval = 1
    else:
        if repetitions == 0:
            interval = 1
        elif repetitions == 1:
            interval = 6
        else:
            interval = max(1, round(interval * ef))
        repetitions += 1

    ef = ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    ef = max(1.3, ef)

    next_due = (datetime.now(timezone.utc) + timedelta(days=interval)).isoformat()
    return ef, interval, repetitions, next_due
