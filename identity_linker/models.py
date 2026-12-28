"""Data structures for the bounded Tourism City DNA claim-to-entity linker."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Optional

ScopeKind = Literal[
    "page",
    "section",
    "faq",
    "card",
    "review_card",
    "navigation",
]

UnitKind = Literal[
    "h1",
    "heading",
    "paragraph",
    "faq_question",
    "faq_answer",
    "booking_link",
    "product_link",
    "sponsored_link",
    "review_byline",
    "review_text",
    "nav_label",
]

CandidateKind = Literal["offering", "organisation", "participant", "person"]
IdentityStatus = Literal["established", "unresolved", "not_applicable", "invalid"]
OfferStatus = Literal["established", "unresolved", "not_applicable"]
MethodKind = Literal["structural", "semantic"]


@dataclass(frozen=True)
class ScopeNode:
    """A node in a page's structural scope hierarchy."""

    scope_id: str
    kind: ScopeKind
    parent_scope_id: Optional[str] = None
    label: Optional[str] = None


@dataclass(frozen=True)
class SourceUnit:
    """A single preserved source text unit inside a scope.

    unit_id is strictly an evidence identifier and must never be used as a
    hard-coded classification feature.
    """

    unit_id: str
    kind: UnitKind
    scope_id: str
    text: str
    href: Optional[str] = None


@dataclass(frozen=True)
class SourceTree:
    """Complete transcribed input for one fixture page."""

    fixture_id: str
    title: str
    page_id: str
    page_title: str
    description: str
    scopes: tuple[ScopeNode, ...]
    units: tuple[SourceUnit, ...]
    is_core: bool = True

    def scope_map(self) -> dict[str, ScopeNode]:
        return {s.scope_id: s for s in self.scopes}

    def unit_map(self) -> dict[str, SourceUnit]:
        return {u.unit_id: u for u in self.units}

    def ancestor_chain(self, scope_id: str) -> list[str]:
        """Return scope IDs from innermost scope outward to page root."""
        smap = self.scope_map()
        chain: list[str] = []
        current: Optional[str] = scope_id
        seen: set[str] = set()
        while current is not None and current in smap and current not in seen:
            seen.add(current)
            chain.append(current)
            current = smap[current].parent_scope_id
        return chain

    def descendant_scopes(self, scope_id: str) -> list[str]:
        """Return all descendant scope IDs (excluding scope_id itself)."""
        children_by_parent: dict[str, list[str]] = {}
        for s in self.scopes:
            if s.parent_scope_id is not None:
                children_by_parent.setdefault(s.parent_scope_id, []).append(s.scope_id)

        result: list[str] = []
        stack = list(children_by_parent.get(scope_id, []))
        seen: set[str] = set()
        while stack:
            cur = stack.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            result.append(cur)
            stack.extend(children_by_parent.get(cur, []))
        return result


@dataclass(frozen=True)
class Claim:
    """A claim to link against a SourceTree."""

    claim_id: str
    fixture_id: str
    subject_verbatim: str
    claim_text: str
    source_unit_id: str


@dataclass(frozen=True)
class EvidenceRef:
    """Exact citation linking a decision to a source unit."""

    unit_id: str
    scope_id: str
    text: str
    role: str
    href: Optional[str] = None


@dataclass(frozen=True)
class Candidate:
    """An extracted entity candidate with scope and evidence."""

    candidate_id: str
    kind: CandidateKind
    label: str
    scope_id: str
    evidence: tuple[EvidenceRef, ...]
    proper_name: Optional[str] = None
    parent_offering_id: Optional[str] = None
    booking_links: tuple[EvidenceRef, ...] = ()
    is_category_heading: bool = False


@dataclass(frozen=True)
class IdentityDecision:
    """Referent identity resolution result."""

    selected_referent: Optional[str]
    selected_label: Optional[str]
    status: IdentityStatus
    method: MethodKind
    explanation: str
    competing_candidates: tuple[str, ...] = ()
    supporting_evidence: tuple[EvidenceRef, ...] = ()


@dataclass(frozen=True)
class OfferAssociation:
    """Separate bookable-product association result."""

    status: OfferStatus
    bookable_product_href: Optional[str]
    bookable_product_label: Optional[str]
    explanation: str
    evidence: tuple[EvidenceRef, ...] = ()
    candidate_offers: tuple[str, ...] = ()


@dataclass(frozen=True)
class DecisionRecord:
    """Complete output record required by Task 2 for one claim."""

    claim_id: str
    fixture_id: str
    subject_verbatim: str
    claim_text: str
    source_unit_id: str
    source_unit_text: str
    candidate_ids: tuple[str, ...]
    candidates: tuple[Candidate, ...]
    source_unit_ids: tuple[str, ...]
    supporting_text: tuple[str, ...]
    identity_decision: IdentityDecision
    offer_association: OfferAssociation
    notes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
