"""Tolerance profiles for the topic scheduler.

Tolerance is how much noise and duplication a topic accepts. Each level
maps to one concrete pipeline profile:

- ``low`` — strict: high relevance bar, aggressive dedup, few results.
- ``moderate`` — the default balance.
- ``high`` — permissive: low bar, only near-identical items dropped,
  more results kept.

The profile is applied at run time by ``app.services.topic_service``:
``min_relevance`` filters results below the query-overlap bar,
``duplicate_similarity`` drops results whose title+summary is too
similar to an already stored one, and ``max_results`` caps how many
results the provider is asked for per run.
"""

from dataclasses import dataclass

from app.models.topic import TopicTolerance


@dataclass(frozen=True)
class ToleranceProfile:
    """Concrete thresholds for one tolerance level.

    Attributes:
        min_relevance: Results below this query-overlap score are
            filtered out (0..1).
        duplicate_similarity: A result whose title+summary has Jaccard
            similarity at or above this against a stored summary is a
            duplicate (0..1).
        max_results: Maximum results requested from the provider per
            run.
    """

    min_relevance: float
    duplicate_similarity: float
    max_results: int


PROFILES: dict[TopicTolerance, ToleranceProfile] = {
    TopicTolerance.LOW: ToleranceProfile(
        min_relevance=0.45, duplicate_similarity=0.60, max_results=5
    ),
    TopicTolerance.MODERATE: ToleranceProfile(
        min_relevance=0.30, duplicate_similarity=0.75, max_results=8
    ),
    TopicTolerance.HIGH: ToleranceProfile(
        min_relevance=0.15, duplicate_similarity=0.85, max_results=12
    ),
}


def get_profile(tolerance: TopicTolerance) -> ToleranceProfile:
    """Return the pipeline profile for a tolerance level.

    Args:
        tolerance: The topic's tolerance level.

    Returns:
        The frozen :class:`ToleranceProfile` for that level.
    """
    return PROFILES[tolerance]
