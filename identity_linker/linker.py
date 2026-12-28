"""Bounded scope-aware claim-to-entity linker.

Design notes:
- Uses structural scope hierarchy and transparent lexical rules only.
- Preserves verbatim subject wording and exact supporting text.
- Keeps competing candidates visible.
- Evaluates referent identity and bookable-product association separately.
- Never hard-codes stable unit IDs or fixture names.
"""

from __future__ import annotations

import re

from .candidates import extract_candidates
from .models import (
    Candidate,
    Claim,
    DecisionRecord,
    EvidenceRef,
    IdentityDecision,
    OfferAssociation,
    SourceTree,
    SourceUnit,
)

_DEMONSTRATIVE_OFFERING_RE = re.compile(
    r"^(?:this|that|the)\s+(?:tour|walk|cruise|visit|trip|experience|activity)$",
    re.IGNORECASE,
)
_POSSESSIVE_OFFERING_RE = re.compile(
    r"^(?:my|our|their|his|her)\s+(?:tour|walk|cruise|visit|trip|experience|activity)$",
    re.IGNORECASE,
)
_PARTICIPANT_SUBJECT_RE = re.compile(
    r"^(?:your|my|the|our|a|an)\s+(guide|host|driver|skipper|instructor)$",
    re.IGNORECASE,
)
_PRONOUN_RE = re.compile(r"^(?:it|they|this|that|he|she)$", re.IGNORECASE)
_CORPORATE_SELF_REF_RE = re.compile(
    r"\b(?:our company|our organisation|our organization|our team|our business)\b",
    re.IGNORECASE,
)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _dedupe_refs(refs: list[EvidenceRef]) -> tuple[EvidenceRef, ...]:
    seen: set[str] = set()
    out: list[EvidenceRef] = []
    for ref in refs:
        if ref.unit_id not in seen:
            seen.add(ref.unit_id)
            out.append(ref)
    return tuple(out)


def _source_ref(unit: SourceUnit) -> EvidenceRef:
    return EvidenceRef(
        unit_id=unit.unit_id,
        scope_id=unit.scope_id,
        text=unit.text,
        role=unit.kind,
        href=unit.href,
    )


def _offer_from_offering(
    offering: Candidate,
    *,
    allow_sponsored: bool = False,
) -> OfferAssociation:
    direct_links = [
        lnk
        for lnk in offering.booking_links
        if lnk.href and (allow_sponsored or lnk.role != "sponsored_link")
    ]
    if len(direct_links) == 1:
        link = direct_links[0]
        return OfferAssociation(
            status="established",
            bookable_product_href=link.href,
            bookable_product_label=link.text,
            explanation=(
                f"Booking/product link '{link.text}' ({link.href}) sits inside the "
                f"same scope ({link.scope_id}) as the resolved offering '{offering.label}'."
            ),
            evidence=(link,),
            candidate_offers=(link.href,),
        )
    if len(direct_links) > 1:
        return OfferAssociation(
            status="unresolved",
            bookable_product_href=None,
            bookable_product_label=None,
            explanation=(
                f"Multiple booking/product links exist in scope {offering.scope_id}; "
                "cannot select a single bookable product."
            ),
            evidence=tuple(direct_links),
            candidate_offers=tuple(lnk.href for lnk in direct_links if lnk.href),
        )
    return OfferAssociation(
        status="unresolved",
        bookable_product_href=None,
        bookable_product_label=None,
        explanation=(
            f"Referent '{offering.label}' has no direct non-sponsored booking/product "
            f"link inside scope {offering.scope_id}; offer association is not inferred "
            "from referent identity alone."
        ),
        evidence=(),
        candidate_offers=(),
    )


def _invalid_decision(
    claim: Claim,
    source_text: str,
    reason: str,
    candidates: list[Candidate],
) -> DecisionRecord:
    return DecisionRecord(
        claim_id=claim.claim_id,
        fixture_id=claim.fixture_id,
        subject_verbatim=claim.subject_verbatim,
        claim_text=claim.claim_text,
        source_unit_id=claim.source_unit_id,
        source_unit_text=source_text,
        candidate_ids=tuple(c.candidate_id for c in candidates),
        candidates=tuple(candidates),
        source_unit_ids=(),
        supporting_text=(),
        identity_decision=IdentityDecision(
            selected_referent=None,
            selected_label=None,
            status="invalid",
            method="structural",
            explanation=reason,
            competing_candidates=(),
            supporting_evidence=(),
        ),
        offer_association=OfferAssociation(
            status="not_applicable",
            bookable_product_href=None,
            bookable_product_label=None,
            explanation="Offer association cannot be evaluated for an invalid claim input.",
        ),
    )


def link_claim(tree: SourceTree, claim: Claim) -> DecisionRecord:
    """Resolve one claim against a SourceTree without altering source wording."""
    candidates = extract_candidates(tree)
    umap = tree.unit_map()

    if not claim.subject_verbatim.strip():
        return _invalid_decision(
            claim,
            source_text=umap[claim.source_unit_id].text if claim.source_unit_id in umap else "",
            reason="Claim subject is empty.",
            candidates=candidates,
        )

    if claim.source_unit_id not in umap:
        return _invalid_decision(
            claim,
            source_text="",
            reason=f"Source unit '{claim.source_unit_id}' does not exist in fixture '{tree.fixture_id}'.",
            candidates=candidates,
        )

    source_unit = umap[claim.source_unit_id]
    src_ref = _source_ref(source_unit)
    ancestor_chain = tree.ancestor_chain(source_unit.scope_id)
    ancestor_set = set(ancestor_chain)
    descendant_set = set(tree.descendant_scopes(source_unit.scope_id))

    offerings = [c for c in candidates if c.kind == "offering" and not c.is_category_heading]
    organisations = [c for c in candidates if c.kind == "organisation"]
    participants = [c for c in candidates if c.kind == "participant"]

    subject_norm = _norm(claim.subject_verbatim)

    # 1. Explicit named subject check (guards cross-scope attribution, e.g., company vs product).
    named_offering_matches = [o for o in offerings if _norm(o.label) == subject_norm]
    if named_offering_matches:
        local_orgs = [o for o in organisations if o.scope_id in ancestor_set]
        has_corp_cue = bool(_CORPORATE_SELF_REF_RE.search(source_unit.text))

        # Check if the named offering is outside the source unit's enclosing scopes.
        enclosing_matches = [o for o in named_offering_matches if o.scope_id in ancestor_set]
        sibling_matches = [o for o in named_offering_matches if o.scope_id not in ancestor_set]

        if has_corp_cue and local_orgs and not enclosing_matches:
            proposed = sibling_matches[0]
            alt_org = local_orgs[0]
            evidence = _dedupe_refs([src_ref, *proposed.evidence, *alt_org.evidence])
            competing = (proposed.candidate_id, alt_org.candidate_id)
            return DecisionRecord(
                claim_id=claim.claim_id,
                fixture_id=claim.fixture_id,
                subject_verbatim=claim.subject_verbatim,
                claim_text=claim.claim_text,
                source_unit_id=claim.source_unit_id,
                source_unit_text=source_unit.text,
                candidate_ids=tuple(c.candidate_id for c in candidates),
                candidates=tuple(candidates),
                source_unit_ids=tuple(r.unit_id for r in evidence),
                supporting_text=tuple(r.text for r in evidence),
                identity_decision=IdentityDecision(
                    selected_referent=None,
                    selected_label=None,
                    status="unresolved",
                    method="structural",
                    explanation=(
                        f"Rejected proposed link from source unit '{source_unit.unit_id}' to "
                        f"offering '{proposed.label}' (scope {proposed.scope_id}). The source text "
                        f"sits in sibling scope {source_unit.scope_id} ('{alt_org.label}') and uses "
                        "corporate self-reference wording matching the organisation, not the product. "
                        "Claim text is preserved without silent rewriting."
                    ),
                    competing_candidates=competing,
                    supporting_evidence=evidence,
                ),
                offer_association=OfferAssociation(
                    status="not_applicable",
                    bookable_product_href=None,
                    bookable_product_label=None,
                    explanation=(
                        f"Source unit '{source_unit.unit_id}' belongs to organisation scope "
                        f"{source_unit.scope_id}, not product scope {proposed.scope_id}; booking "
                        "links in the sibling product scope are not attached to this claim."
                    ),
                    evidence=proposed.booking_links,
                    candidate_offers=tuple(lnk.href for lnk in proposed.booking_links if lnk.href),
                ),
                notes=(
                    "Alternative candidate identified without rewriting the proposed claim.",
                ),
            )

        if len(enclosing_matches) == 1:
            chosen = enclosing_matches[0]
            evidence = _dedupe_refs([*chosen.evidence, src_ref])
            return DecisionRecord(
                claim_id=claim.claim_id,
                fixture_id=claim.fixture_id,
                subject_verbatim=claim.subject_verbatim,
                claim_text=claim.claim_text,
                source_unit_id=claim.source_unit_id,
                source_unit_text=source_unit.text,
                candidate_ids=tuple(c.candidate_id for c in candidates),
                candidates=tuple(candidates),
                source_unit_ids=tuple(r.unit_id for r in evidence),
                supporting_text=tuple(r.text for r in evidence),
                identity_decision=IdentityDecision(
                    selected_referent=chosen.candidate_id,
                    selected_label=chosen.label,
                    status="established",
                    method="structural",
                    explanation=(
                        f"Subject '{claim.subject_verbatim}' matches the unique offering "
                        f"'{chosen.label}' in enclosing scope {chosen.scope_id}."
                    ),
                    competing_candidates=tuple(
                        o.candidate_id for o in offerings if o.candidate_id != chosen.candidate_id
                    ),
                    supporting_evidence=evidence,
                ),
                offer_association=_offer_from_offering(chosen),
            )

        evidence = _dedupe_refs([src_ref, *(e for o in named_offering_matches for e in o.evidence)])
        return DecisionRecord(
            claim_id=claim.claim_id,
            fixture_id=claim.fixture_id,
            subject_verbatim=claim.subject_verbatim,
            claim_text=claim.claim_text,
            source_unit_id=claim.source_unit_id,
            source_unit_text=source_unit.text,
            candidate_ids=tuple(c.candidate_id for c in candidates),
            candidates=tuple(candidates),
            source_unit_ids=tuple(r.unit_id for r in evidence),
            supporting_text=tuple(r.text for r in evidence),
            identity_decision=IdentityDecision(
                selected_referent=None,
                selected_label=None,
                status="unresolved",
                method="structural",
                explanation=(
                    f"Subject '{claim.subject_verbatim}' is not supported inside enclosing "
                    f"scope chain {ancestor_chain}."
                ),
                competing_candidates=tuple(
                    c.candidate_id for c in named_offering_matches + local_orgs
                ),
                supporting_evidence=evidence,
            ),
            offer_association=OfferAssociation(
                status="unresolved",
                bookable_product_href=None,
                bookable_product_label=None,
                explanation="Cannot establish a bookable product without an established referent in scope.",
            ),
        )

    # 2. Supported unnamed participant subject (e.g., "Your guide").
    part_match = _PARTICIPANT_SUBJECT_RE.match(claim.subject_verbatim.strip())
    if part_match:
        role = part_match.group(1).lower()
        matching_participants = [
            p
            for p in participants
            if p.scope_id in ancestor_set and p.label.lower().startswith(f"{role} of ")
        ]
        if len(matching_participants) == 1:
            participant = matching_participants[0]
            # Require at least one supporting unit strictly outside the claim unit itself.
            external_support = [r for r in participant.evidence if r.unit_id != source_unit.unit_id]
            enclosing_offerings = [o for o in offerings if o.scope_id in ancestor_set]
            if external_support and len(enclosing_offerings) == 1:
                host_offering = enclosing_offerings[0]
                evidence = _dedupe_refs([*host_offering.evidence, *participant.evidence, src_ref])
                return DecisionRecord(
                    claim_id=claim.claim_id,
                    fixture_id=claim.fixture_id,
                    subject_verbatim=claim.subject_verbatim,
                    claim_text=claim.claim_text,
                    source_unit_id=claim.source_unit_id,
                    source_unit_text=source_unit.text,
                    candidate_ids=tuple(c.candidate_id for c in candidates),
                    candidates=tuple(candidates),
                    source_unit_ids=tuple(r.unit_id for r in evidence),
                    supporting_text=tuple(r.text for r in evidence),
                    identity_decision=IdentityDecision(
                        selected_referent=participant.candidate_id,
                        selected_label=participant.label,
                        status="established",
                        method="structural",
                        explanation=(
                            f"Unnamed participant '{claim.subject_verbatim}' is supported as "
                            f"'{participant.label}' (no proper name invented) within unique "
                            f"offering scope {host_offering.scope_id}, distinct from the tour "
                            f"'{host_offering.label}' itself."
                        ),
                        competing_candidates=(host_offering.candidate_id,),
                        supporting_evidence=evidence,
                    ),
                    offer_association=OfferAssociation(
                        status="not_applicable",
                        bookable_product_href=None,
                        bookable_product_label=None,
                        explanation=(
                            f"The resolved referent ('{participant.label}') is a participant, "
                            "not a bookable product. The hosting offering's booking link is "
                            "recorded for context only and not inferred onto the participant."
                        ),
                        evidence=host_offering.booking_links,
                        candidate_offers=tuple(
                            lnk.href for lnk in host_offering.booking_links if lnk.href
                        ),
                    ),
                    notes=(
                        "Proper name intentionally left null; participant kept distinct from offering.",
                    ),
                )

        # Missing external antecedent or ambiguous across multiple offerings.
        evidence = _dedupe_refs([src_ref, *(r for p in matching_participants for r in p.evidence)])
        return DecisionRecord(
            claim_id=claim.claim_id,
            fixture_id=claim.fixture_id,
            subject_verbatim=claim.subject_verbatim,
            claim_text=claim.claim_text,
            source_unit_id=claim.source_unit_id,
            source_unit_text=source_unit.text,
            candidate_ids=tuple(c.candidate_id for c in candidates),
            candidates=tuple(candidates),
            source_unit_ids=tuple(r.unit_id for r in evidence),
            supporting_text=tuple(r.text for r in evidence),
            identity_decision=IdentityDecision(
                selected_referent=None,
                selected_label=None,
                status="unresolved",
                method="structural",
                explanation=(
                    f"Participant subject '{claim.subject_verbatim}' lacks unambiguous prior "
                    f"support inside enclosing scopes {ancestor_chain}."
                ),
                competing_candidates=tuple(p.candidate_id for p in matching_participants),
                supporting_evidence=evidence,
            ),
            offer_association=OfferAssociation(
                status="not_applicable",
                bookable_product_href=None,
                bookable_product_label=None,
                explanation="Participant claim does not directly establish a bookable product.",
            ),
        )

    # 3. Demonstrative offering reference (e.g., "This tour").
    if _DEMONSTRATIVE_OFFERING_RE.match(claim.subject_verbatim.strip()):
        # Search innermost scope outward across enclosing ancestor scopes only.
        for scope_id in ancestor_chain:
            in_scope = [o for o in offerings if o.scope_id == scope_id]
            if len(in_scope) == 1:
                chosen = in_scope[0]
                context_orgs = [org for org in organisations if org.scope_id == scope_id]
                evidence_refs = list(chosen.evidence)
                # Include paired FAQ question if source is an faq_answer in the same FAQ scope.
                if source_unit.kind == "faq_answer":
                    faq_questions = [
                        _source_ref(u)
                        for u in tree.units
                        if u.scope_id == source_unit.scope_id and u.kind == "faq_question"
                    ]
                    evidence_refs.extend(faq_questions)
                for org in context_orgs:
                    evidence_refs.extend(org.evidence)
                evidence_refs.append(src_ref)
                evidence = _dedupe_refs(evidence_refs)

                return DecisionRecord(
                    claim_id=claim.claim_id,
                    fixture_id=claim.fixture_id,
                    subject_verbatim=claim.subject_verbatim,
                    claim_text=claim.claim_text,
                    source_unit_id=claim.source_unit_id,
                    source_unit_text=source_unit.text,
                    candidate_ids=tuple(c.candidate_id for c in candidates),
                    candidates=tuple(candidates),
                    source_unit_ids=tuple(r.unit_id for r in evidence),
                    supporting_text=tuple(r.text for r in evidence),
                    identity_decision=IdentityDecision(
                        selected_referent=chosen.candidate_id,
                        selected_label=chosen.label,
                        status="established",
                        method="structural",
                        explanation=(
                            f"Searching innermost scope outward ({' -> '.join(ancestor_chain)}) "
                            f"finds a unique offering candidate '{chosen.label}' in enclosing "
                            f"scope {scope_id}."
                        ),
                        competing_candidates=tuple(
                            o.candidate_id for o in offerings if o.candidate_id != chosen.candidate_id
                        ),
                        supporting_evidence=evidence,
                    ),
                    offer_association=_offer_from_offering(chosen),
                )
            if len(in_scope) > 1:
                evidence = _dedupe_refs([src_ref, *(r for o in in_scope for r in o.evidence)])
                links = [lnk for o in in_scope for lnk in o.booking_links]
                return DecisionRecord(
                    claim_id=claim.claim_id,
                    fixture_id=claim.fixture_id,
                    subject_verbatim=claim.subject_verbatim,
                    claim_text=claim.claim_text,
                    source_unit_id=claim.source_unit_id,
                    source_unit_text=source_unit.text,
                    candidate_ids=tuple(c.candidate_id for c in candidates),
                    candidates=tuple(candidates),
                    source_unit_ids=tuple(r.unit_id for r in evidence),
                    supporting_text=tuple(r.text for r in evidence),
                    identity_decision=IdentityDecision(
                        selected_referent=None,
                        selected_label=None,
                        status="unresolved",
                        method="structural",
                        explanation=(
                            f"Scope {scope_id} contains multiple competing offering candidates; "
                            "cannot disambiguate without guessing."
                        ),
                        competing_candidates=tuple(o.candidate_id for o in in_scope),
                        supporting_evidence=evidence,
                    ),
                    offer_association=OfferAssociation(
                        status="unresolved",
                        bookable_product_href=None,
                        bookable_product_label=None,
                        explanation="Multiple competing bookable offers remain unlinked.",
                        evidence=_dedupe_refs(links),
                        candidate_offers=tuple(lnk.href for lnk in links if lnk.href),
                    ),
                )

        # No enclosing offering: check descendant cards to surface competing entities visibly.
        child_offerings = [o for o in offerings if o.scope_id in descendant_set]
        if child_offerings:
            evidence = _dedupe_refs([src_ref, *(r for o in child_offerings for r in o.evidence)])
            links = [lnk for o in child_offerings for lnk in o.booking_links]
            return DecisionRecord(
                claim_id=claim.claim_id,
                fixture_id=claim.fixture_id,
                subject_verbatim=claim.subject_verbatim,
                claim_text=claim.claim_text,
                source_unit_id=claim.source_unit_id,
                source_unit_text=source_unit.text,
                candidate_ids=tuple(c.candidate_id for c in candidates),
                candidates=tuple(candidates),
                source_unit_ids=tuple(r.unit_id for r in evidence),
                supporting_text=tuple(r.text for r in evidence),
                identity_decision=IdentityDecision(
                    selected_referent=None,
                    selected_label=None,
                    status="unresolved",
                    method="structural",
                    explanation=(
                        f"Source unit '{source_unit.unit_id}' sits in shared scope "
                        f"{source_unit.scope_id} outside {len(child_offerings)} descendant "
                        "offering card(s). Preserving scope boundaries: cannot move this unit "
                        "into a card or guess among competing candidates."
                    ),
                    competing_candidates=tuple(o.candidate_id for o in child_offerings),
                    supporting_evidence=evidence,
                ),
                offer_association=OfferAssociation(
                    status="unresolved",
                    bookable_product_href=None,
                    bookable_product_label=None,
                    explanation=(
                        "Multiple descendant product offers are visible, none explicitly linked "
                        f"to shared-scope unit '{source_unit.unit_id}'."
                    ),
                    evidence=_dedupe_refs(links),
                    candidate_offers=tuple(lnk.href for lnk in links if lnk.href),
                ),
            )

        return DecisionRecord(
            claim_id=claim.claim_id,
            fixture_id=claim.fixture_id,
            subject_verbatim=claim.subject_verbatim,
            claim_text=claim.claim_text,
            source_unit_id=claim.source_unit_id,
            source_unit_text=source_unit.text,
            candidate_ids=tuple(c.candidate_id for c in candidates),
            candidates=tuple(candidates),
            source_unit_ids=(src_ref.unit_id,),
            supporting_text=(src_ref.text,),
            identity_decision=IdentityDecision(
                selected_referent=None,
                selected_label=None,
                status="unresolved",
                method="structural",
                explanation=(
                    f"No offering antecedent is available in enclosing scopes {ancestor_chain}."
                ),
                competing_candidates=tuple(o.candidate_id for o in offerings),
                supporting_evidence=(src_ref,),
            ),
            offer_association=OfferAssociation(
                status="unresolved",
                bookable_product_href=None,
                bookable_product_label=None,
                explanation="No bookable product can be linked without a resolved referent.",
            ),
        )

    # 4. Bare pronouns or possessive narrator references (core prototype leaves these unresolved).
    if _PRONOUN_RE.match(claim.subject_verbatim.strip()) or _POSSESSIVE_OFFERING_RE.match(
        claim.subject_verbatim.strip()
    ):
        return DecisionRecord(
            claim_id=claim.claim_id,
            fixture_id=claim.fixture_id,
            subject_verbatim=claim.subject_verbatim,
            claim_text=claim.claim_text,
            source_unit_id=claim.source_unit_id,
            source_unit_text=source_unit.text,
            candidate_ids=tuple(c.candidate_id for c in candidates),
            candidates=tuple(candidates),
            source_unit_ids=(src_ref.unit_id,),
            supporting_text=(src_ref.text,),
            identity_decision=IdentityDecision(
                selected_referent=None,
                selected_label=None,
                status="unresolved",
                method="structural",
                explanation=(
                    f"Core structural prototype does not resolve pronoun/possessive subject "
                    f"'{claim.subject_verbatim}' without an explicit coreference step or "
                    "same-scope antecedent link."
                ),
                competing_candidates=tuple(o.candidate_id for o in offerings),
                supporting_evidence=(src_ref,),
            ),
            offer_association=OfferAssociation(
                status="unresolved",
                bookable_product_href=None,
                bookable_product_label=None,
                explanation="Offer association is not inferred from an unresolved reference.",
                candidate_offers=tuple(
                    lnk.href for o in offerings for lnk in o.booking_links if lnk.href
                ),
            ),
        )

    # Fallback: preserve uncertainty honestly.
    return DecisionRecord(
        claim_id=claim.claim_id,
        fixture_id=claim.fixture_id,
        subject_verbatim=claim.subject_verbatim,
        claim_text=claim.claim_text,
        source_unit_id=claim.source_unit_id,
        source_unit_text=source_unit.text,
        candidate_ids=tuple(c.candidate_id for c in candidates),
        candidates=tuple(candidates),
        source_unit_ids=(src_ref.unit_id,),
        supporting_text=(src_ref.text,),
        identity_decision=IdentityDecision(
            selected_referent=None,
            selected_label=None,
            status="unresolved",
            method="structural",
            explanation=(
                f"No deterministic structural rule matched subject '{claim.subject_verbatim}' "
                f"in scope {source_unit.scope_id}."
            ),
            competing_candidates=tuple(c.candidate_id for c in candidates),
            supporting_evidence=(src_ref,),
        ),
        offer_association=OfferAssociation(
            status="unresolved",
            bookable_product_href=None,
            bookable_product_label=None,
            explanation="Offer association cannot be established when referent identity is unresolved.",
        ),
    )
