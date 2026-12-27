"""Exact tested-budget sensitivity for interval-bounded source scores."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise


Number = Fraction | Decimal | str | int
Term = str | Fraction


@dataclass(frozen=True)
class Interval:
    lower: Number
    upper: Number
    lower_closed: bool = True
    upper_closed: bool = True

    def __post_init__(self):
        object.__setattr__(self, "lower", Fraction(self.lower))
        object.__setattr__(self, "upper", Fraction(self.upper))
        if self.lower > self.upper or (
            self.lower == self.upper and not (self.lower_closed and self.upper_closed)
        ):
            raise ValueError(f"Empty score interval: {self}")

    def contains(self, value):
        return (value > self.lower or self.lower_closed and value == self.lower) and (
            value < self.upper or self.upper_closed and value == self.upper
        )


@dataclass(frozen=True)
class Requirement:
    score_id: str | None
    target: str | Fraction | Decimal | int | None
    direction: str = "higher"

    def __post_init__(self):
        if self.direction not in {"higher", "lower"}:
            raise ValueError(f"Unknown passing direction: {self.direction}")
        if self.target is not None and not isinstance(self.target, str):
            object.__setattr__(self, "target", Fraction(self.target))

    def passing_order(self):
        if self.score_id is None or self.target is None:
            return None
        if self.direction == "higher":
            return self.target, self.score_id
        return self.score_id, self.target


@dataclass(frozen=True)
class Arm:
    arm_id: str
    budget: Number
    requirements: tuple[Requirement, ...]

    def __post_init__(self):
        object.__setattr__(self, "budget", Fraction(self.budget))
        if self.budget <= 0 or not self.requirements:
            raise ValueError(f"Expected a positive budget and at least one requirement: {self.arm_id}")


@dataclass(frozen=True)
class Minimum:
    state: str
    budget: Fraction | None = None
    known_pass_budget: Fraction | None = None
    unresolved_lower_budgets: tuple[Fraction, ...] = ()


@dataclass(frozen=True)
class Outcome:
    real: Minimum
    assisted: Minimum

    @property
    def result(self):
        if "unresolved" in {self.real.state, self.assisted.state}:
            return "unresolved"
        if "tested_shortfall" in {self.real.state, self.assisted.state}:
            return "tested_shortfall"
        if self.assisted.budget < self.real.budget:
            return "smaller"
        if self.assisted.budget > self.real.budget:
            return "larger"
        return "same"

    @property
    def reduction(self):
        if self.real.budget is None or self.assisted.budget is None:
            return None
        return 1 - self.assisted.budget / self.real.budget


def _value(term: Term, assignment):
    return assignment[term] if isinstance(term, str) else term


def _arm_state(arm, assignment):
    missing = False
    for requirement in arm.requirements:
        order = requirement.passing_order()
        if order is None:
            missing = True
        elif _value(order[0], assignment) > _value(order[1], assignment):
            return "fail"
    return "unresolved" if missing else "pass"


def _minimum(arms, assignment):
    states = defaultdict(set)
    for arm in arms:
        states[arm.budget].add(_arm_state(arm, assignment))
    lower_unresolved = []
    for budget, arm_states in sorted(states.items()):
        if "pass" in arm_states:
            if lower_unresolved:
                return Minimum("unresolved", known_pass_budget=budget,
                               unresolved_lower_budgets=tuple(lower_unresolved))
            return Minimum("attained", budget, budget)
        if "unresolved" in arm_states:
            lower_unresolved.append(budget)
    if lower_unresolved or not states:
        return Minimum("unresolved", unresolved_lower_budgets=tuple(lower_unresolved))
    return Minimum("tested_shortfall")


def evaluate(real_arms, assisted_arms, assignment):
    """Recompute the two tested minima on one assignment of the source scores."""
    return Outcome(_minimum(real_arms, assignment), _minimum(assisted_arms, assignment))


class _OrderSystem:
    """Feasibility of x <= y and x < y under open/closed rational interval bounds."""

    def __init__(self, intervals):
        self.intervals = intervals
        # Embedding symbolic infinitesimals uses at most len(intervals) steps
        # before the next distinct endpoint. Endpoints include fixed targets.
        endpoints = sorted({x for i in intervals.values() for x in (i.lower, i.upper)})
        gap = min((hi - lo for lo, hi in pairwise(endpoints)), default=Fraction(1))
        self.step = gap / (len(intervals) + 1)

    def _allowed(self, term, bound):
        interval = self.intervals[term]
        upper = (interval.upper, 0)
        return bound <= upper if interval.upper_closed else bound < upper

    def witness(self, constraints):
        # A pair (a, k) represents the lower bound a + k times a positive
        # infinitesimal. A strict edge or a lower-open end adds one step.
        lower = {x: (i.lower, int(not i.lower_closed)) for x, i in self.intervals.items()}
        for _ in self.intervals:
            changed = False
            for left, right, strict in constraints:
                base, steps = lower[left]
                candidate = base, steps + int(strict)
                if candidate > lower[right]:
                    if not self._allowed(right, candidate):
                        return None
                    lower[right] = candidate
                    changed = True
            if not changed:
                break
        else:
            if self.intervals:
                # Improvement after this many passes requires a strict cycle.
                return None
        scores = {x: base + steps * self.step for x, (base, steps) in lower.items()}
        for term, value in scores.items():
            if not self.intervals[term].contains(value):
                raise ArithmeticError(f"Internal order witness violates the interval for {term}")
        for left, right, strict in constraints:
            if scores[left] > scores[right] or (strict and scores[left] == scores[right]):
                raise ArithmeticError(f"Internal order witness violates {left} to {right}")
        return scores


def _ambiguous(order, intervals):
    left, right = order
    if left == right:
        return False
    left_interval, right_interval = intervals[left], intervals[right]
    could_fail = left_interval.upper > right_interval.lower
    could_pass = left_interval.lower < right_interval.upper or (
        left_interval.lower == right_interval.upper and left_interval.lower_closed and right_interval.upper_closed
    )
    return could_pass and could_fail


def validate_witness(real_arms, assisted_arms, intervals, expected, assignment):
    """Validate every assigned variable and the claimed pair of minima."""
    if assignment.keys() != intervals.keys():
        raise ValueError("Witness must assign every local source score once")
    for score, interval in intervals.items():
        if not interval.contains(assignment[score]):
            raise ValueError(f"Witness score {score} is outside its declared interval")
    if evaluate(real_arms, assisted_arms, assignment) != expected:
        raise ValueError("Witness does not reproduce the claimed budget outcome")


def solve(real_arms, assisted_arms, intervals):
    """Return each jointly attainable budget outcome and one validated rational witness.

    Every observed scalar comparison is constant across the box or takes one
    of two states: a non-strict passing order and its strict complement. The
    search checks both possibilities for each ambiguous order under one shared
    assignment. Feasible leaves exhaust the outcome set for the declared box.
    """
    real_arms, assisted_arms = tuple(real_arms), tuple(assisted_arms)
    orders = dict.fromkeys(order for arm in (*real_arms, *assisted_arms)
                           for req in arm.requirements if (order := req.passing_order()) is not None)
    term_intervals = dict(intervals)
    for order in orders:
        for term in order:
            if isinstance(term, str):
                if term not in intervals:
                    raise ValueError(f"Missing interval for observed score {term}")
            else:
                term_intervals[term] = Interval(term, term)
    choices = {order for order in orders if _ambiguous(order, term_intervals)}
    # R1 prune only decisions which cannot affect either minimum. At a
    # definite failure other components cannot rescue this arm. Once a
    # definite pass exists, all strictly higher budgets on that side are moot.
    def next_order(decided):
        for side in (real_arms, assisted_arms):
            cutoff = None
            for arm in sorted(side, key=lambda x: x.budget):
                if cutoff is not None and arm.budget > cutoff:
                    break
                pending = []
                missing = False
                for req in arm.requirements:
                    edge = req.passing_order()
                    if edge is None:
                        missing = True
                    elif edge in choices and edge not in decided:
                        pending.append(edge)
                    elif edge in choices:
                        if not decided[edge]:
                            break
                    elif edge[0] != edge[1]:
                        x, y = map(term_intervals.get, edge)
                        if x.lower > y.upper or (x.lower == y.upper and
                                not (x.lower_closed and y.upper_closed)):
                            break
                else:
                    if pending:
                        return pending[0]
                    if not missing:
                        cutoff = arm.budget
        return None
    system = _OrderSystem(term_intervals)
    outcomes = {}

    def visit(decided, constraints):
        scores = system.witness(constraints)
        if scores is None:
            return
        edge = next_order(decided)
        if edge is not None:
            left, right = edge
            visit({**decided, edge:True}, (*constraints, (left, right, False)))
            visit({**decided, edge:False}, (*constraints, (right, left, True)))
            return
        assignment = {score: scores[score] for score in intervals}
        outcome = evaluate(real_arms, assisted_arms, assignment)
        if outcome not in outcomes:
            validate_witness(real_arms, assisted_arms, intervals, outcome, assignment)
            outcomes[outcome] = assignment

    visit({}, ())
    return outcomes
