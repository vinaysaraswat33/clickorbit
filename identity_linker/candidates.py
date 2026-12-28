"""Scope-aware entity candidate extraction.

Candidates are extracted purely from structural scope metadata, unit kinds,
and transparent lexical patterns. Stable unit IDs are preserved as evidence
pointers and are never used as decision features.
"""

from __future__ import annotations

import re

from .models import Candidate, EvidenceRef, SourceTree, SourceUnit

_ABOUT_RE = re.compile(r"^about\s+(.+)$", re.IGNORECASE)
_BOOK_PREFIX_RE = re.compile(r"^book\s+(.+)$", re.IGNORECASE)
_OPERATED_BY_RE = re.compile(r"\boperated by\s+([A-Z][A-Za-z0-9'&-]+(?:\s+[A-Z][A-Za-z0-9'&-]+)*)")
_GUIDED_TOUR_RE = re.compile(r"\bguided\s+(?:walking\s+|boat\s+|city\s+)?tour\b", re.IGNORECASE)
_PARTICIPANT_ROLE_RE = re.compile(
    r"\b(?:my|your|our|the|a)\s+(guide|host|driver|skipper|instructor)\b",
    re.IGNORECASE,
)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "unnamed"


def _to_ref(unit: SourceUnit) -> EvidenceRef:
    return EvidenceRef(
        unit_id=unit.unit_id,
        scope_id=unit.scope_id,
        text=unit.text,
        role=unit.kind,
        href=unit.href,
    )


def _strip_book_prefix(text: str) -> str:
    match = _BOOK_PREFIX_RE.match(text.strip())
    return match.group(1).strip() if match else text.strip()


def _has_multiple_child_offering_cards(tree: SourceTree, scope_id: str) -> bool:
    smap = tree.scope_map()
    card_scopes = [
        desc_id
        for desc_id in tree.descendant_scopes(scope_id)
        if smap[desc_id].kind == "card"
    ]
    offering_cards = set()
    for unit in tree.units:
        if unit.scope_id in card_scopes and unit.kind in {"h1", "heading", "product_link", "booking_link"}:
            offering_cards.add(unit.scope_id)
    return len(offering_cards) >= 2


def _enclosing_offerings(
    tree: SourceTree, scope_id: str, offerings: list[Candidate]
) -> list[Candidate]:
    chain = set(tree.ancestor_chain(scope_id))
    return [c for c in offerings if c.scope_id in chain and not c.is_category_heading]


def extract_candidates(tree: SourceTree) -> list[Candidate]:
    """Extract typed entity candidates across a SourceTree with exact citations."""
    offerings: list[Candidate] = []
    organisations: list[Candidate] = []
    category_headings: list[Candidate] = []
    participants: list[Candidate] = []

    offerings_by_scope_and_slug: dict[tuple[str, str], int] = {}
    orgs_by_scope_and_slug: dict[tuple[str, str], int] = {}

    # Pass 1: Headings and structural offerings/organisations.
    for unit in tree.units:
        if unit.kind not in {"h1", "heading"}:
            continue

        about_match = _ABOUT_RE.match(unit.text.strip())
        if about_match:
            org_name = about_match.group(1).strip()
            key = (unit.scope_id, _slug(org_name))
            if key not in orgs_by_scope_and_slug:
                cand = Candidate(
                    candidate_id=f"cand:organisation:{_slug(org_name)}@{unit.scope_id}",
                    kind="organisation",
                    label=org_name,
                    proper_name=org_name,
                    scope_id=unit.scope_id,
                    evidence=(_to_ref(unit),),
                )
                orgs_by_scope_and_slug[key] = len(organisations)
                organisations.append(cand)
            continue

        if _has_multiple_child_offering_cards(tree, unit.scope_id):
            category_headings.append(
                Candidate(
                    candidate_id=f"cand:category:{_slug(unit.text)}@{unit.scope_id}",
                    kind="offering",
                    label=unit.text.strip(),
                    proper_name=None,
                    scope_id=unit.scope_id,
                    evidence=(_to_ref(unit),),
                    is_category_heading=True,
                )
            )
            continue

        offering_slug = _slug(unit.text)
        key = (unit.scope_id, offering_slug)
        if key not in offerings_by_scope_and_slug:
            cand = Candidate(
                candidate_id=f"cand:offering:{offering_slug}@{unit.scope_id}",
                kind="offering",
                label=unit.text.strip(),
                proper_name=unit.text.strip(),
                scope_id=unit.scope_id,
                evidence=(_to_ref(unit),),
            )
            offerings_by_scope_and_slug[key] = len(offerings)
            offerings.append(cand)

    # Pass 2: Attach booking/product/sponsored links strictly within their own scope.
    for unit in tree.units:
        if unit.kind not in {"booking_link", "product_link", "sponsored_link"}:
            continue

        link_label = _strip_book_prefix(unit.text)
        link_slug = _slug(link_label)
        key = (unit.scope_id, link_slug)
        ref = _to_ref(unit)

        if key in offerings_by_scope_and_slug and unit.kind != "sponsored_link":
            idx = offerings_by_scope_and_slug[key]
            existing = offerings[idx]
            offerings[idx] = Candidate(
                candidate_id=existing.candidate_id,
                kind=existing.kind,
                label=existing.label,
                scope_id=existing.scope_id,
                evidence=existing.evidence,
                proper_name=existing.proper_name,
                parent_offering_id=existing.parent_offering_id,
                booking_links=existing.booking_links + (ref,),
                is_category_heading=existing.is_category_heading,
            )
        else:
            cand = Candidate(
                candidate_id=f"cand:offering:{link_slug}@{unit.scope_id}",
                kind="offering",
                label=link_label,
                proper_name=link_label,
                scope_id=unit.scope_id,
                evidence=(ref,),
                booking_links=(ref,),
            )
            if key not in offerings_by_scope_and_slug:
                offerings_by_scope_and_slug[key] = len(offerings)
                offerings.append(cand)

    # Pass 3: Inline organisation mentions ("operated by <Name>").
    for unit in tree.units:
        if unit.kind not in {"paragraph", "faq_answer"}:
            continue
        match = _OPERATED_BY_RE.search(unit.text)
        if not match:
            continue
        org_name = match.group(1).strip()
        key = (unit.scope_id, _slug(org_name))
        ref = _to_ref(unit)
        if key not in orgs_by_scope_and_slug:
            orgs_by_scope_and_slug[key] = len(organisations)
            organisations.append(
                Candidate(
                    candidate_id=f"cand:organisation:{_slug(org_name)}@{unit.scope_id}",
                    kind="organisation",
                    label=org_name,
                    proper_name=org_name,
                    scope_id=unit.scope_id,
                    evidence=(ref,),
                )
            )
        else:
            idx = orgs_by_scope_and_slug[key]
            existing = organisations[idx]
            organisations[idx] = Candidate(
                candidate_id=existing.candidate_id,
                kind=existing.kind,
                label=existing.label,
                scope_id=existing.scope_id,
                evidence=existing.evidence + (ref,),
                proper_name=existing.proper_name,
            )

    # Pass 4: Role-bearing unnamed participant mentions (e.g., "guide").
    participant_evidence: dict[tuple[str, str], list[EvidenceRef]] = {}
    participant_offering: dict[tuple[str, str], str] = {}
    for unit in tree.units:
        if unit.kind in {"h1", "heading", "booking_link", "product_link", "sponsored_link", "nav_label"}:
            continue
        roles: set[str] = set()
        if _GUIDED_TOUR_RE.search(unit.text):
            roles.add("guide")
        for role_match in _PARTICIPANT_ROLE_RE.finditer(unit.text):
            roles.add(role_match.group(1).lower())
        if not roles:
            continue

        enclosing = _enclosing_offerings(tree, unit.scope_id, offerings)
        if len(enclosing) != 1:
            continue
        parent_offering = enclosing[0]
        for role in roles:
            key = (parent_offering.scope_id, role)
            participant_evidence.setdefault(key, []).append(_to_ref(unit))
            participant_offering[key] = parent_offering.candidate_id

    for (scope_id, role), refs in participant_evidence.items():
        offering_id = participant_offering[(scope_id, role)]
        offering_label = next(o.label for o in offerings if o.candidate_id == offering_id)
        participants.append(
            Candidate(
                candidate_id=f"cand:participant:{role}-of-{_slug(offering_label)}@{scope_id}",
                kind="participant",
                label=f"{role} of {offering_label}",
                proper_name=None,
                scope_id=scope_id,
                parent_offering_id=offering_id,
                evidence=tuple(refs),
            )
        )

    return category_headings + offerings + organisations + participants
