"""Observed target attainment and within-grid budget interpolation."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class BudgetPoint:
    """One recorded score at a downstream real-data budget."""

    id: str
    budget: Decimal
    score: Decimal | None


@dataclass(frozen=True)
class Bracket:
    """A strict target crossing between adjacent positive-budget points."""

    lower: BudgetPoint
    upper: BudgetPoint
    linear: float
    log: float
    entry: bool


def observed_at(
    points: Iterable[BudgetPoint], target: Decimal, direction: int
) -> BudgetPoint | None:
    """Return the first unambiguous positive-budget observation meeting target.

    Use direction 1 for a higher-is-better metric and -1 for a
    lower-is-better metric. Displayed equality qualifies.
    """
    _check_direction(direction)
    for point in _positive_grid(points):
        if point is not None and point.score is not None:
            if direction * (point.score - target) >= 0:
                return point
    return None


def brackets(
    points: Iterable[BudgetPoint], target: Decimal, direction: int
) -> list[Bracket]:
    """Return every strict crossing in budget order within one configuration.

    An entry crosses into target attainment as the budget increases. Equality
    at an observed point does not create a bracket, and an unresolved point
    prevents interpolation across its budget.
    """
    _check_direction(direction)
    grid = _positive_grid(points)
    crossings = []
    for lower, upper in zip(grid, grid[1:]):
        if lower is None or upper is None:
            continue
        assert lower.score is not None and upper.score is not None
        lower_margin = direction * (lower.score - target)
        upper_margin = direction * (upper.score - target)
        entry = lower_margin < 0 < upper_margin
        exit_crossing = upper_margin < 0 < lower_margin
        if not (entry or exit_crossing):
            continue

        fraction = -lower_margin / (upper_margin - lower_margin)
        linear = lower.budget + fraction * (upper.budget - lower.budget)
        lower_log = lower.budget.ln()
        log = (lower_log + fraction * (upper.budget.ln() - lower_log)).exp()
        crossings.append(Bracket(lower, upper, float(linear), float(log), entry))
    return crossings


def _positive_grid(points: Iterable[BudgetPoint]) -> list[BudgetPoint | None]:
    """Keep uncertain budgets in the ordered grid as interpolation gaps."""
    by_budget = defaultdict(list)
    for point in points:
        if point.budget > 0:
            by_budget[point.budget].append(point)

    grid = []
    for budget in sorted(by_budget):
        records = by_budget[budget]
        first = min(records, key=lambda point: point.id)
        if first.score is None or any(record.score != first.score for record in records):
            grid.append(None)
        else:
            grid.append(first)
    return grid


def _check_direction(direction: int) -> None:
    if direction not in (-1, 1):
        raise ValueError("Direction must be 1 for higher or -1 for lower scores.")
