"""Exact transcription of the six exercise source trees (pages 3-4).

F1, F2, F4, and F6 are the core implemented cases.
F3 and F5 are transcribed here for completeness and reasoned-decision coverage.
"""

from __future__ import annotations

from .models import Claim, ScopeNode, SourceTree, SourceUnit


def build_f1() -> tuple[SourceTree, Claim]:
    tree = SourceTree(
        fixture_id="F1",
        title="A clearly scoped offering",
        page_id="page-A",
        page_title="North Harbour Walk",
        description=(
            "Main section A-S1 explicitly describes this offering. "
            "FAQ A-Q1 belongs to A-S1; it is not a site-wide FAQ."
        ),
        is_core=True,
        scopes=(
            ScopeNode("page-A", "page", None, "North Harbour Walk"),
            ScopeNode("A-S1", "section", "page-A", "Main offering section"),
            ScopeNode("A-Q1", "faq", "A-S1", "Offering FAQ"),
        ),
        units=(
            SourceUnit("A1", "h1", "A-S1", "North Harbour Walk"),
            SourceUnit("A2", "paragraph", "A-S1", "A guided walking tour operated by Seabird Tours."),
            SourceUnit("A3", "faq_question", "A-Q1", "How long does this tour last?"),
            SourceUnit("A4", "faq_answer", "A-Q1", "This tour lasts two hours."),
            SourceUnit(
                "A5",
                "booking_link",
                "A-S1",
                "Book North Harbour Walk",
                href="/offers/north-harbour-walk",
            ),
        ),
    )
    claim = Claim(
        claim_id="C1",
        fixture_id="F1",
        subject_verbatim="This tour",
        claim_text="This tour lasts two hours.",
        source_unit_id="A4",
    )
    return tree, claim


def build_f2() -> tuple[SourceTree, Claim]:
    tree = SourceTree(
        fixture_id="F2",
        title="Two offerings in one section",
        page_id="page-B",
        page_title="Walking experiences",
        description=(
            "B-S1 contains two sibling product cards and then a paragraph "
            "belonging to the shared section, not either card."
        ),
        is_core=True,
        scopes=(
            ScopeNode("page-B", "page", None, "Walking experiences"),
            ScopeNode("B-S1", "section", "page-B", "Walking experiences section"),
            ScopeNode("B-CA", "card", "B-S1", "Product card A"),
            ScopeNode("B-CB", "card", "B-S1", "Product card B"),
        ),
        units=(
            SourceUnit("B1", "h1", "B-S1", "Walking experiences"),
            SourceUnit("B2", "heading", "B-CA", "Harbour Walk"),
            SourceUnit("B3", "product_link", "B-CA", "Book Harbour Walk", href="/offers/harbour"),
            SourceUnit("B4", "heading", "B-CB", "Hill Walk"),
            SourceUnit("B5", "product_link", "B-CB", "Book Hill Walk", href="/offers/hill"),
            SourceUnit("B6", "paragraph", "B-S1", "This tour includes a guide."),
        ),
    )
    claim = Claim(
        claim_id="C2",
        fixture_id="F2",
        subject_verbatim="This tour",
        claim_text="This tour includes a guide.",
        source_unit_id="B6",
    )
    return tree, claim


def build_f3() -> tuple[SourceTree, Claim]:
    tree = SourceTree(
        fixture_id="F3",
        title="A pronoun with an explicit antecedent",
        page_id="page-C",
        page_title="City activities",
        description=(
            "C-R1 is one review card. The name and review text are separate units "
            "in that same card."
        ),
        is_core=False,
        scopes=(
            ScopeNode("page-C", "page", None, "City activities"),
            ScopeNode("C-R1", "review_card", "page-C", "Review card"),
            ScopeNode("C-NAV", "navigation", "page-C", "Separate navigation block"),
        ),
        units=(
            SourceUnit("C1", "review_byline", "C-R1", "Mira"),
            SourceUnit("C2", "review_text", "C-R1", "I took the Harbour Walk yesterday."),
            SourceUnit("C3", "review_text", "C-R1", "It lasted two hours."),
            SourceUnit("C4", "nav_label", "C-NAV", "Hill Walk"),
        ),
    )
    claim = Claim(
        claim_id="C3-claim",
        fixture_id="F3",
        subject_verbatim="It",
        claim_text="Mira reports that it lasted two hours.",
        source_unit_id="C3",
    )
    return tree, claim


def build_f4() -> tuple[SourceTree, Claim]:
    tree = SourceTree(
        fixture_id="F4",
        title="A supported unnamed participant",
        page_id="page-D",
        page_title="Cathedral Visit",
        description=(
            "D-S1 contains one offering and its own FAQ. "
            "No other offering appears on this page."
        ),
        is_core=True,
        scopes=(
            ScopeNode("page-D", "page", None, "Cathedral Visit"),
            ScopeNode("D-S1", "section", "page-D", "Main offering section"),
            ScopeNode("D-Q1", "faq", "D-S1", "Offering FAQ"),
        ),
        units=(
            SourceUnit("D1", "h1", "D-S1", "Cathedral Visit"),
            SourceUnit("D2", "paragraph", "D-S1", "The Cathedral Visit is a guided tour."),
            SourceUnit("D3", "faq_question", "D-Q1", "Where will I meet my guide?"),
            SourceUnit("D4", "faq_answer", "D-Q1", "Your guide meets you at the north entrance."),
            SourceUnit("D5", "booking_link", "D-S1", "Book Cathedral Visit", href="/offers/cathedral"),
        ),
    )
    claim = Claim(
        claim_id="C4",
        fixture_id="F4",
        subject_verbatim="Your guide",
        claim_text="Your guide meets you at the north entrance.",
        source_unit_id="D4",
    )
    return tree, claim


def build_f5() -> tuple[SourceTree, Claim]:
    tree = SourceTree(
        fixture_id="F5",
        title="A narrator and several booking options",
        page_id="page-E",
        page_title="My coastal weekend",
        description=(
            "E-S1 is a personal account. E-S2 contains booking options; "
            "no source explicitly connects the account to either option."
        ),
        is_core=False,
        scopes=(
            ScopeNode("page-E", "page", None, "My coastal weekend"),
            ScopeNode("E-S1", "section", "page-E", "Personal account"),
            ScopeNode("E-S2", "section", "page-E", "Booking options"),
        ),
        units=(
            SourceUnit("E1", "paragraph", "E-S1", "I joined a boat tour after lunch."),
            SourceUnit("E2", "paragraph", "E-S1", "My tour departed at three."),
            SourceUnit("E3", "sponsored_link", "E-S2", "Book Bay Cruise", href="/offers/bay"),
            SourceUnit("E4", "sponsored_link", "E-S2", "Book Island Cruise", href="/offers/island"),
        ),
    )
    claim = Claim(
        claim_id="C5",
        fixture_id="F5",
        subject_verbatim="My tour",
        claim_text="My tour departed at three.",
        source_unit_id="E2",
    )
    return tree, claim


def build_f6() -> tuple[SourceTree, Claim]:
    tree = SourceTree(
        fixture_id="F6",
        title="Company content beside a product",
        page_id="page-F",
        page_title="North Harbour Walk",
        description=(
            "F-S1 is the product section. F-S2 is a sibling 'About Seabird Tours' "
            "section, not part of the product description."
        ),
        is_core=True,
        scopes=(
            ScopeNode("page-F", "page", None, "North Harbour Walk"),
            ScopeNode("F-S1", "section", "page-F", "Product section"),
            ScopeNode("F-S2", "section", "page-F", "About Seabird Tours section"),
        ),
        units=(
            SourceUnit("F1", "h1", "F-S1", "North Harbour Walk"),
            SourceUnit(
                "F2",
                "product_link",
                "F-S1",
                "Book North Harbour Walk",
                href="/offers/north-harbour",
            ),
            SourceUnit("F3", "heading", "F-S2", "About Seabird Tours"),
            SourceUnit("F4", "paragraph", "F-S2", "Our company has welcomed 20,000 travellers."),
        ),
    )
    claim = Claim(
        claim_id="C6",
        fixture_id="F6",
        subject_verbatim="North Harbour Walk",
        claim_text="North Harbour Walk has welcomed 20,000 travellers.",
        source_unit_id="F4",
    )
    return tree, claim


def get_core_fixtures() -> list[tuple[SourceTree, Claim]]:
    """Return the four core implemented cases: F1, F2, F4, and F6."""
    return [build_f1(), build_f2(), build_f4(), build_f6()]


def get_all_fixtures() -> list[tuple[SourceTree, Claim]]:
    """Return all six transcribed source trees: F1 through F6."""
    return [
        build_f1(),
        build_f2(),
        build_f3(),
        build_f4(),
        build_f5(),
        build_f6(),
    ]
