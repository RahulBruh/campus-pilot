"""Grade calculations with Decimal arithmetic. Ungraded work is excluded, never treated as zero."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

HUNDRED = Decimal(100)
TWO_PLACES = Decimal("0.01")

LETTER_SCALE: list[tuple[Decimal, str]] = [
    (Decimal(93), "A"), (Decimal(90), "A-"), (Decimal(87), "B+"), (Decimal(83), "B"), (Decimal(80), "B-"),
    (Decimal(77), "C+"), (Decimal(73), "C"), (Decimal(70), "C-"), (Decimal(67), "D+"), (Decimal(60), "D"),
    (Decimal(0), "F"),
]


def q2(x: Decimal) -> Decimal:
    return x.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass
class CategoryInput:
    id: object
    name: str
    weight_percent: Decimal
    scores: list[tuple[Decimal, Decimal]]  # (earned, possible)


@dataclass
class CategoryResult:
    id: object
    name: str
    weight_percent: Decimal
    graded_count: int
    earned: Decimal
    possible: Decimal
    average_percent: Decimal | None


def category_average(scores: list[tuple[Decimal, Decimal]]) -> tuple[Decimal, Decimal, Decimal | None]:
    """Points-based average within a category."""
    earned = sum((e for e, _ in scores), Decimal(0))
    possible = sum((p for _, p in scores), Decimal(0))
    avg = earned / possible * HUNDRED if possible > 0 else None
    return earned, possible, avg


def letter_for(percent: Decimal | None) -> str | None:
    if percent is None:
        return None
    for cutoff, letter in LETTER_SCALE:
        if percent >= cutoff:
            return letter
    return "F"


def summarize(categories: list[CategoryInput]) -> tuple[list[CategoryResult], Decimal | None, Decimal, Decimal]:
    """Returns (per-category results, current percent, graded weight, total weight).

    Current percent is the weighted average over categories that have at least one grade,
    re-normalized by the weight of those categories.
    """
    results: list[CategoryResult] = []
    weighted = Decimal(0)
    graded_weight = Decimal(0)
    total_weight = Decimal(0)
    for c in categories:
        total_weight += c.weight_percent
        earned, possible, avg = category_average(c.scores)
        results.append(
            CategoryResult(
                id=c.id, name=c.name, weight_percent=c.weight_percent, graded_count=len(c.scores),
                earned=earned, possible=possible, average_percent=q2(avg) if avg is not None else None,
            )
        )
        if avg is not None and c.weight_percent > 0:
            weighted += avg * c.weight_percent
            graded_weight += c.weight_percent
    current = q2(weighted / graded_weight) if graded_weight > 0 else None
    return results, current, graded_weight, total_weight


def required_score(
    current_percent: Decimal | None, graded_weight: Decimal, item_weight: Decimal, target: Decimal
) -> tuple[Decimal | None, bool, str]:
    """Score needed on an upcoming item (weight as % of final grade) to reach `target` overall,
    assuming everything already graded stays as is and the item completes graded_weight + item_weight."""
    if item_weight <= 0:
        return None, False, "Item weight must be positive."
    current = current_percent or Decimal(0)
    base = graded_weight if current_percent is not None else Decimal(0)
    needed = (target * (base + item_weight) - current * base) / item_weight
    needed = q2(needed)
    if needed <= 0:
        return Decimal(0), True, f"You will reach {target}% even with a 0% on this item."
    if needed > HUNDRED:
        return needed, False, f"You would need {needed}% on this item, which is above 100%."
    return needed, True, f"You need at least {needed}% on this item to reach {target}%."
