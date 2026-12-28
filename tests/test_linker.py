"""Unit tests covering public expectations, provisional judgements, and boundary checks."""

from __future__ import annotations

import unittest

from identity_linker.fixtures import (
    build_f1,
    build_f2,
    build_f4,
    build_f6,
    get_core_fixtures,
)
from identity_linker.linker import link_claim
from identity_linker.models import Claim, ScopeNode, SourceTree, SourceUnit


class TestIdentityLinker(unittest.TestCase):
    def test_f1_public_expectation_and_separate_offer(self) -> None:
        """Public expectation: F1 C1 identifies the North Harbour Walk."""
        tree, claim = build_f1()
        rec = link_claim(tree, claim)

        self.assertEqual(rec.identity_decision.status, "established")
        self.assertEqual(rec.identity_decision.selected_label, "North Harbour Walk")
        self.assertEqual(rec.identity_decision.method, "structural")
        self.assertEqual(rec.subject_verbatim, "This tour")
        self.assertIn("A1", rec.source_unit_ids)
        self.assertIn("A3", rec.source_unit_ids)
        self.assertIn("A4", rec.source_unit_ids)

        # Offer association established separately with A5 evidence.
        self.assertEqual(rec.offer_association.status, "established")
        self.assertEqual(rec.offer_association.bookable_product_href, "/offers/north-harbour-walk")
        self.assertEqual([e.unit_id for e in rec.offer_association.evidence], ["A5"])

    def test_f2_competing_candidates_stay_visible(self) -> None:
        """Provisional judgement: shared-scope claim stays unresolved with both cards visible."""
        tree, claim = build_f2()
        rec = link_claim(tree, claim)

        self.assertEqual(rec.identity_decision.status, "unresolved")
        self.assertIsNone(rec.identity_decision.selected_referent)
        competing = rec.identity_decision.competing_candidates
        self.assertEqual(len(competing), 2)
        self.assertTrue(any("harbour-walk" in c for c in competing))
        self.assertTrue(any("hill-walk" in c for c in competing))

        self.assertEqual(rec.offer_association.status, "unresolved")
        self.assertCountEqual(
            rec.offer_association.candidate_offers,
            ["/offers/harbour", "/offers/hill"],
        )

    def test_f4_supported_unnamed_participant(self) -> None:
        """Provisional judgement: unnamed guide is distinct from Cathedral Visit."""
        tree, claim = build_f4()
        rec = link_claim(tree, claim)

        self.assertEqual(rec.identity_decision.status, "established")
        self.assertTrue(rec.identity_decision.selected_referent.startswith("cand:participant:"))
        self.assertIn("guide", rec.identity_decision.selected_label.lower())
        selected = next(
            c for c in rec.candidates if c.candidate_id == rec.identity_decision.selected_referent
        )
        self.assertIsNone(selected.proper_name)
        self.assertEqual(selected.kind, "participant")
        self.assertTrue(any("cathedral-visit" in c for c in rec.identity_decision.competing_candidates))
        self.assertEqual(rec.offer_association.status, "not_applicable")

    def test_f6_public_expectation_blocks_company_to_product(self) -> None:
        """Public expectation: F6 C6 must not attach company-wide count to North Harbour Walk."""
        tree, claim = build_f6()
        rec = link_claim(tree, claim)

        self.assertEqual(rec.identity_decision.status, "unresolved")
        self.assertIsNone(rec.identity_decision.selected_referent)
        # Verbatim claim preserved without silent rewriting.
        self.assertEqual(rec.claim_text, "North Harbour Walk has welcomed 20,000 travellers.")
        self.assertEqual(rec.subject_verbatim, "North Harbour Walk")
        # Both proposed offering and alternative organisation remain visible.
        competing = rec.identity_decision.competing_candidates
        self.assertTrue(any("north-harbour-walk" in c for c in competing))
        self.assertTrue(any("seabird-tours" in c for c in competing))
        self.assertEqual(rec.offer_association.status, "not_applicable")

    def test_altered_scope_boundary_faq_reparented_to_page(self) -> None:
        """Altered scope boundary: moving FAQ A-Q1 outside A-S1 breaks inheritance."""
        tree, claim = build_f1()
        altered_scopes = tuple(
            ScopeNode(s.scope_id, s.kind, "page-A", s.label) if s.scope_id == "A-Q1" else s
            for s in tree.scopes
        )
        altered = SourceTree(
            fixture_id=tree.fixture_id,
            title=tree.title,
            page_id=tree.page_id,
            page_title=tree.page_title,
            description="Altered: FAQ moved to site-wide page scope.",
            scopes=altered_scopes,
            units=tree.units,
        )
        rec = link_claim(altered, claim)
        self.assertEqual(rec.identity_decision.status, "unresolved")
        self.assertIsNone(rec.identity_decision.selected_referent)

    def test_altered_scope_boundary_paragraph_moved_into_card(self) -> None:
        """Altered scope boundary: moving B6 into B-CA resolves C2 to Harbour Walk."""
        tree, claim = build_f2()
        altered_units = tuple(
            SourceUnit(u.unit_id, u.kind, "B-CA", u.text, u.href) if u.unit_id == "B6" else u
            for u in tree.units
        )
        altered = SourceTree(
            fixture_id=tree.fixture_id,
            title=tree.title,
            page_id=tree.page_id,
            page_title=tree.page_title,
            description="Altered: B6 moved into card B-CA.",
            scopes=tree.scopes,
            units=altered_units,
        )
        rec = link_claim(altered, claim)
        self.assertEqual(rec.identity_decision.status, "established")
        self.assertEqual(rec.identity_decision.selected_label, "Harbour Walk")
        self.assertEqual(rec.offer_association.status, "established")
        self.assertEqual(rec.offer_association.bookable_product_href, "/offers/harbour")

    def test_referent_remains_established_without_booking_link(self) -> None:
        """Referent identity and bookable-product association must not be conflated."""
        tree, claim = build_f1()
        altered = SourceTree(
            fixture_id=tree.fixture_id,
            title=tree.title,
            page_id=tree.page_id,
            page_title=tree.page_title,
            description="Altered: booking link removed.",
            scopes=tree.scopes,
            units=tuple(u for u in tree.units if u.kind != "booking_link"),
        )
        rec = link_claim(altered, claim)
        self.assertEqual(rec.identity_decision.status, "established")
        self.assertEqual(rec.identity_decision.selected_label, "North Harbour Walk")
        self.assertEqual(rec.offer_association.status, "unresolved")
        self.assertIsNone(rec.offer_association.bookable_product_href)

    def test_unavailable_antecedent_for_pronoun_and_unsupported_participant(self) -> None:
        """Unavailable antecedent must yield unresolved rather than guessing."""
        pronoun_tree = SourceTree(
            fixture_id="SYN-1",
            title="Synthetic unavailable pronoun antecedent",
            page_id="page-S",
            page_title="Activities",
            description="Pronoun with no antecedent in its card or enclosing scopes.",
            scopes=(
                ScopeNode("page-S", "page", None, "Activities"),
                ScopeNode("S-R1", "review_card", "page-S", "Review"),
                ScopeNode("S-NAV", "navigation", "page-S", "Nav"),
            ),
            units=(
                SourceUnit("S1", "review_byline", "S-R1", "Sam"),
                SourceUnit("S2", "review_text", "S-R1", "It lasted two hours."),
                SourceUnit("S3", "nav_label", "S-NAV", "Hill Walk"),
            ),
        )
        pronoun_claim = Claim(
            claim_id="SC1",
            fixture_id="SYN-1",
            subject_verbatim="It",
            claim_text="Sam reports that it lasted two hours.",
            source_unit_id="S2",
        )
        rec_p = link_claim(pronoun_tree, pronoun_claim)
        self.assertEqual(rec_p.identity_decision.status, "unresolved")
        self.assertIsNone(rec_p.identity_decision.selected_referent)

        # Remove D2 and D3 from F4 so 'Your guide' has no external antecedent support.
        f4_tree, f4_claim = build_f4()
        stripped_f4 = SourceTree(
            fixture_id=f4_tree.fixture_id,
            title=f4_tree.title,
            page_id=f4_tree.page_id,
            page_title=f4_tree.page_title,
            description="Altered: prior guide support removed.",
            scopes=f4_tree.scopes,
            units=tuple(u for u in f4_tree.units if u.unit_id not in {"D2", "D3"}),
        )
        rec_g = link_claim(stripped_f4, f4_claim)
        self.assertEqual(rec_g.identity_decision.status, "unresolved")
        self.assertIsNone(rec_g.identity_decision.selected_referent)

    def test_unit_id_invariance(self) -> None:
        """Renaming stable unit IDs must not change decisions (no hard-coded IDs)."""
        for tree, claim in get_core_fixtures():
            mapping = {u.unit_id: f"U-{i + 100}" for i, u in enumerate(tree.units)}
            renamed_tree = SourceTree(
                fixture_id=tree.fixture_id,
                title=tree.title,
                page_id=tree.page_id,
                page_title=tree.page_title,
                description=tree.description,
                scopes=tree.scopes,
                units=tuple(
                    SourceUnit(mapping[u.unit_id], u.kind, u.scope_id, u.text, u.href)
                    for u in tree.units
                ),
            )
            renamed_claim = Claim(
                claim_id=claim.claim_id,
                fixture_id=claim.fixture_id,
                subject_verbatim=claim.subject_verbatim,
                claim_text=claim.claim_text,
                source_unit_id=mapping[claim.source_unit_id],
            )
            orig = link_claim(tree, claim)
            alt = link_claim(renamed_tree, renamed_claim)
            self.assertEqual(orig.identity_decision.status, alt.identity_decision.status)
            self.assertEqual(orig.identity_decision.selected_label, alt.identity_decision.selected_label)
            self.assertEqual(orig.offer_association.status, alt.offer_association.status)

    def test_invalid_inputs(self) -> None:
        """Invalid claim inputs return status 'invalid'."""
        tree, claim = build_f1()
        missing_unit = Claim("BAD1", "F1", "This tour", "claim", "DOES_NOT_EXIST")
        empty_subj = Claim("BAD2", "F1", "   ", "claim", claim.source_unit_id)

        self.assertEqual(link_claim(tree, missing_unit).identity_decision.status, "invalid")
        self.assertEqual(link_claim(tree, empty_subj).identity_decision.status, "invalid")


if __name__ == "__main__":
    unittest.main()
