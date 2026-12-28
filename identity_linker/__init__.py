"""Tourism City DNA Stage 1 — bounded claim-to-entity linker prototype."""

from .candidates import extract_candidates
from .evaluate import evaluate_records
from .fixtures import get_all_fixtures, get_core_fixtures
from .linker import link_claim

__all__ = [
    "evaluate_records",
    "extract_candidates",
    "get_all_fixtures",
    "get_core_fixtures",
    "link_claim",
]
