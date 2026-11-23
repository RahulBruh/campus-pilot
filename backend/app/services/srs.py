"""SM-2 inspired spaced repetition for the Again/Hard/Good/Easy buttons."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

Rating = Literal["again", "hard", "good", "easy"]
RATING_VALUE = {"again": 1, "hard": 2, "good": 3, "easy": 4}
MIN_EASE = 1.3


@dataclass
class CardState:
    ease: float
    interval_days: float
    repetitions: int


def schedule(state: CardState, rating: Rating, now: datetime) -> tuple[CardState, datetime]:
    ease, interval, reps = state.ease, state.interval_days, state.repetitions
    if rating == "again":
        reps = 0
        ease = max(MIN_EASE, ease - 0.2)
        interval = 0
        return CardState(ease, interval, reps), now + timedelta(minutes=1)
    if rating == "hard":
        ease = max(MIN_EASE, ease - 0.15)
        interval = max(interval * 1.2, 0.0) if reps > 0 else 0
        reps += 1
        if interval == 0:
            return CardState(ease, interval, reps), now + timedelta(minutes=6)
        return CardState(ease, interval, reps), now + timedelta(days=interval)
    if rating == "good":
        reps += 1
        if reps == 1:
            interval = 0
            return CardState(ease, interval, reps), now + timedelta(minutes=10)
        interval = 1 if reps == 2 else round(max(interval, 1) * ease, 2)
        return CardState(ease, interval, reps), now + timedelta(days=interval)
    # easy
    ease = ease + 0.15
    reps += 1
    interval = 4 if interval < 1 else round(interval * ease * 1.3, 2)
    return CardState(ease, interval, reps), now + timedelta(days=interval)


def preview(state: CardState, now: datetime) -> dict[str, str]:
    """Human labels like '1m', '10m', '4d' for each button."""
    out = {}
    for r in ("again", "hard", "good", "easy"):
        _, due = schedule(state, r, now)  # type: ignore[arg-type]
        secs = (due - now).total_seconds()
        if secs < 3600:
            out[r] = f"{max(1, round(secs / 60))}m"
        elif secs < 86400:
            out[r] = f"{round(secs / 3600)}h"
        else:
            out[r] = f"{round(secs / 86400)}d"
    return out
