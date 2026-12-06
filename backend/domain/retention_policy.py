"""Apply the archive's internal retention schedule and the model-review threshold."""
from datetime import date
from enum import StrEnum

from core.errors import DomainError


class Retention(StrEnum):
    SHORT = "short"
    EXTENDED = "extended"
    PERMANENT = "permanent"


class DispositionState(StrEnum):
    SHELVED = "shelved"
    PROPOSED = "proposed"
    SIGNED = "signed"


MIN_CONFIDENCE = 0.60
RETENTION_YEARS = {Retention.SHORT: 2, Retention.EXTENDED: 5}


def eligible_on(closed_on: date, category: Retention) -> date:
    years = RETENTION_YEARS.get(category)
    if years is None:
        raise DomainError(409, "Permanent boxes are excluded from disposition")
    year = closed_on.year + years
    day = 28 if (closed_on.month, closed_on.day) == (2, 29) else closed_on.day
    return closed_on.replace(year=year, day=day)


def check_review(assessment: dict, category: Retention, note: str | None):
    if assessment["matched_terms"] == 0 or assessment["confidence"] < MIN_CONFIDENCE:
        if not note:
            raise DomainError(409, "Low-evidence assessment requires a documented review")
    if assessment["category"] != category and not note:
        raise DomainError(409, "Changed model category requires a documented review")
