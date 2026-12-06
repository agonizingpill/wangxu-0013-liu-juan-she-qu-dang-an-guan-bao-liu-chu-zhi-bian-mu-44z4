"""Minimum-weight pair sampling for retention audits.

A fixed-size audit draw (two boxes when the batch is large enough, otherwise the
whole batch) that still gives every box at least half of an even-handed chance.
Permanent scores tilt the draw toward the boxes most likely to be misclassified,
while a probability floor protects the low-score boxes so one mistaken box cannot
inflate the estimate through an unrealistically small inclusion chance.

The draw uses systematic sampling on the cumulative weights with two fixed,
integer-spaced starts (0 and 1). For a two-box draw the method realises each
box's target inclusion probability exactly (a box of weight ``w`` intersects the
two starts in exactly ``w`` of the two unit intervals), so the stored inclusion
chances are the real sampling chances. The starts are fixed rather than random,
which makes the draw fully deterministic: both auditors submit against the same
batch and receive the same list, the same per-box inclusion chances and the same
Horvitz-Thompson representative weights (``1 / inclusion chance``).
"""
from dataclasses import dataclass

SAMPLE_SIZE = 2
FLOOR_FACTOR = 0.5


@dataclass(frozen=True)
class DrawBox:
    accession: str
    permanent_score: float
    draw_weight: float
    inclusion_probability: float
    selected: bool
    selection_rank: int | None

    @property
    def representative_weight(self) -> float:
        """How many population boxes this sampled box stands for (HT weight)."""
        return 1.0 / self.inclusion_probability


def floor_for(population: int) -> float:
    """Half of the even-handed inclusion chance for a fixed two-box draw."""
    return FLOOR_FACTOR * (SAMPLE_SIZE / population)


def draw_weights(scores: list[float]) -> list[float]:
    """PPS weights clipped to the inclusion window ``[floor, 1]``.

    This is a constrained water-filling allocation. Each box's weight tracks its
    permanent score through a shared level ``w_i = clip(floor + c * score_i, floor,
    1)``, but zero-score boxes are not stranded: when the score-bearing boxes
    cannot absorb the whole draw budget, the leftover mass is spread evenly so the
    total always equals the fixed draw size. The result keeps every box inside
    ``[floor, 1]`` (half of an even-handed chance at the low end, certainty at the
    high end), favours high permanent scores, and is monotone in each score.
    """
    population = len(scores)
    floor = floor_for(population)
    if population <= SAMPLE_SIZE:
        return [1.0] * population

    positive = [score for score in scores if score > 0]
    if not positive:
        return [SAMPLE_SIZE / population] * population

    # Water-fill the score-bearing boxes between floor and 1, then distribute any
    # unspent budget evenly across the zero-score boxes (which start at the floor).
    order = sorted(range(population), key=lambda i: scores[i])
    weights = [floor] * population
    budget = float(SAMPLE_SIZE) - population * floor  # mass above the floor baseline
    active = [i for i in order if scores[i] > 0]
    level = 0.0  # extra mass per unit of score currently shared by active boxes

    while active:
        # Raise the shared level until the next score reaches certainty (weight 1).
        next_index = max(active, key=lambda i: scores[i])
        step = (1.0 - floor) / scores[next_index] - level
        affordable = budget / sum(scores[i] for i in active)
        if affordable <= step:
            level += affordable
            for i in active:
                weights[i] = floor + level * scores[i]
            budget = 0.0
            break
        for i in active:
            weights[i] = floor + (level + step) * scores[i]
        budget -= step * sum(scores[i] for i in active)
        level += step
        active.remove(next_index)

    # Spare budget after every positive box saturates goes evenly to the rest,
    # respecting the certainty cap; this is what keeps zero-score boxes feasible.
    spare = SAMPLE_SIZE - sum(weights)
    if spare > 1e-12:
        recipients = [i for i in range(population) if weights[i] < 1.0 - 1e-12]
        share = spare / len(recipients)
        for i in recipients:
            weights[i] += share
    return weights


def _systematic_pairs(weights: list[float]) -> set[int]:
    """Pick the indices hit by systematic sampling starts at 0 and 1.

    With integer-spaced starts each unit interval holds one start and a box of
    width ``w`` intersects exactly ``w`` starts, giving inclusion probability equal
    to its weight. A start landing on an interior boundary opens the box that
    starts there (the right-hand box), so a unit-width box cannot swallow both
    starts and force the draw below its fixed size. A tolerance absorbs the drift
    of the running cumulative total so a width of one stored as 1.0000000000000002
    still assigns the next integer start to the following box.
    """
    eps = 1e-12
    chosen: set[int] = set()
    for start in range(SAMPLE_SIZE):
        target = float(start)
        cursor = 0.0
        for index, width in enumerate(weights):
            if target < cursor + width - eps:
                chosen.add(index)
                break
            cursor += width
        else:
            chosen.add(len(weights) - 1)
    return chosen


def draw(members: list[tuple[str, float]]) -> list[DrawBox]:
    """Return the reproducible draw, ordered by accession for stable output."""
    ordered = sorted(members, key=lambda member: member[0])
    population = len(ordered)
    if population == 0:
        return []

    scores = [score for _, score in ordered]
    weights = draw_weights(scores)
    floor = floor_for(population)
    target = min(SAMPLE_SIZE, population)

    if population <= SAMPLE_SIZE:
        return [
            DrawBox(accession, score, weight, 1.0, True, rank + 1)
            for rank, ((accession, score), weight) in enumerate(zip(ordered, weights))
        ]

    chosen = _systematic_pairs(weights)
    # Weight order is the documented sampling priority; ties break on accession.
    priority = sorted(range(population), key=lambda i: (-weights[i], ordered[i][0]))
    ranks = {index: rank + 1 for rank, index in enumerate(priority) if index in chosen}

    result = [
        DrawBox(
            accession=accession,
            permanent_score=score,
            draw_weight=weight,
            inclusion_probability=weight,
            selected=index in chosen,
            selection_rank=ranks.get(index),
        )
        for index, ((accession, score), weight) in enumerate(zip(ordered, weights))
    ]
    assert all(floor - 1e-12 <= box.inclusion_probability <= 1.0 + 1e-12 for box in result)
    assert abs(sum(box.inclusion_probability for box in result) - target) < 1e-9
    assert sum(box.selected for box in result) == target
    return result


def representative_weight(inclusion_probability: float) -> float:
    return 1.0 / inclusion_probability
