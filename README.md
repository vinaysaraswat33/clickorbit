# Tourism City DNA Stage 1 — Claim-to-Entity Linker Prototype

A small, offline, standard-library Python prototype implementing the core cases (`F1`, `F2`, `F4`, `F6`) of the **NLP and ML Engineer Identity Assessment**, with reasoned decisions for `F3` and `F5`, automated tests, and explicit uncertainty tracking.

## Execution Instructions

Requires Python 3.10+ (standard library only; no external packages or API calls).

```bash
# Run the core cases (F1, F2, F4, F6) and write outputs/decisions.json & outputs/evaluation.json
python -m identity_linker

# Run the unit test suite (10 tests)
python -m unittest discover -s tests -v
```

### Project Layout

- `identity_linker/models.py` — immutable dataclasses for scopes, source units, claims, candidates, evidence references, identity decisions, and separate offer associations.
- `identity_linker/fixtures.py` — exact transcription of all six source trees (`F1`–`F6`). Core implemented set: `F1`, `F2`, `F4`, `F6`.
- `identity_linker/candidates.py` — scope-aware candidate extractor (headings, booking/product/sponsored links, inline/heading organisations, and supported unnamed participants). Unit IDs are preserved strictly as evidence pointers, never as hard-coded features.
- `identity_linker/linker.py` — deterministic structural linker returning one traceable decision per claim with separate referent identity and bookable-product association.
- `identity_linker/evaluate.py` — evaluation summary reporting **public brief expectations** separately from **provisional judgements**, with explicit denominators.
- `identity_linker/__main__.py` — CLI entry point generating `outputs/decisions.json` and `outputs/evaluation.json`.
- `tests/test_linker.py` — unit tests covering public expectations, provisional judgements, competing candidates, altered scope boundaries, unavailable antecedents, referent/offer separation, unit-ID invariance, and invalid inputs.

---

## Task 1 — Design Critique (<= 400 words)

The proposal rightly preserves structural boundaries before splitting, separates referent identity from bookable-product identity, and restricts the semantic step to cited candidates. However, treating it as a closed candidate-selection pipeline introduces key failure modes.

**Failure modes:**
1. **Missing candidates from headings and links alone.** Non-offering participants (F4's `"Your guide"`), review-text antecedents (F3's `"Harbour Walk"` in `C2`), narrator experiences (F5's `"My tour"`), and inline operators (`"operated by Seabird Tours"`) do not appear in headings or links. Forcing a semantic step to choose *only* from heading/link candidates drops valid referents or forces wrong links to the nearest offering.
2. **False inheritance from innermost-outward search.** Blind outward traversal treats parent or sibling context as valid support when it is not: F2's paragraph `B6` sits above sibling cards `B-CA`/`B-CB`, F6's sibling `"About Seabird Tours"` section uses `"Our company"` beside a product section, and site-wide FAQs lack offering scope. Scope membership supports relationships; it never proves every unit shares one entity.
3. **Closed-world forced choice.** Without explicit `unresolved`/`abstain` outcomes and visible competing candidates, a semantic chooser turns ambiguity (F2, F5) into overconfident links, especially near sponsored links.
4. **Conflating referent, product, and claim validity.** Referent resolution alone must not promote a participant (F4), reported past event (F5), or organisation statistic (F6) into a bookable-product attribute or publishable claim.

**Deterministic vs. uncertain steps:**
Building the scope tree, preserving verbatim text, recording parent/child edges, extracting explicit links/headings, and enforcing citation schemas are **deterministic**. Classifying scope types (product vs. site-wide/sponsored), extracting unnamed participants, detecting corporate self-reference, resolving pronouns, and judging evidence *sufficiency* depend on **uncertain input or judgement**.

**Detecting a missing candidate:**
Flag claims whose candidate set is empty or fails type checks (e.g., an animate role like `"Your guide"` with only offerings available, a bare pronoun lacking typed antecedents, or `"Our company"` without an organisation candidate). Track abstentions by subject pattern, audit samples manually against raw trees, and let the semantic step emit `missing_candidate`.

**Improvement:** Extract candidates from body text too (roles, inline entities, narrator/review mentions), add explicit `unresolved`/`missing_candidate` outcomes, guard outward traversal with scope-kind and deictic checks, and preserve competing candidates verbatim.

---

## Reasoned Decisions for Optional Cases (`F3` and `F5`)

Neither `F3` nor `F5` is forced through the core structural linker; both are transcribed in `identity_linker/fixtures.py` and documented below.

### F3 — A pronoun with an explicit antecedent (`C3-claim`)
- **Source tree:** `C-R1` (`review_card`) contains `C1` (`"Mira"`, byline), `C2` (`"I took the Harbour Walk yesterday."`), and `C3` (`"It lasted two hours."`). `C-NAV` (separate navigation block) contains `C4` (`"Hill Walk"`).
- **Claim:** Subject `"It"`; attributed claim `"Mira reports that it lasted two hours."`; source quote `C3`.
- **Antecedent & method:** `"It"` resolves to **Harbour Walk** mentioned inside the immediately preceding sentence `C2` within the *same* `review_card` (`C-R1`). This association is **semantic (anaphoric/discourse coreference) constrained by structural scope**: scope `C-R1` blocks `C-NAV` (`"Hill Walk"`) from competing merely by proximity, while sentence-level discourse linking connects singular inanimate `"It"` (matching `"lasted two hours"`) to `"the Harbour Walk"` rather than `"Mira"`.
- **Identity vs. offer:** Referent identity is **established** (Harbour Walk, as the experience named in `C2`, attributed to Mira via `C1`). **Offer association is `unresolved` / `not_applicable`**: no booking link exists in `C-R1` (or anywhere on Page C), so no bookable product or booking condition can be inferred.
- **Note:** Identity approval does not validate `"two hours"` as a current official duration—it remains a reported reviewer experience.

### F5 — A narrator and several booking options (`C5`)
- **Source tree:** `E-S1` (`section`, personal account) contains `E1` (`"I joined a boat tour after lunch."`) and `E2` (`"My tour departed at three."`). Sibling section `E-S2` contains two sponsored links: `E3` (`"Book Bay Cruise"`, `/offers/bay`) and `E4` (`"Book Island Cruise"`, `/offers/island`).
- **Claim:** Subject `"My tour"`; claim `"My tour departed at three."`; source quote `E2`.
- **Narrator's referent:** **Identifiable as an unnamed, event-scoped experience** — *"the boat tour the narrator joined after lunch"* (anchored to `E1` + `E2`, no proper name, no external operator link). It is **not** linked to Bay Cruise or Island Cruise because no source connects `E-S1` to `E-S2`.
- **Bookable product association:** **`unresolved`** — `E3` and `E4` sit in a separate sponsored-links section and must remain visible as competing, *unlinked* booking options.
- **Policy constraint:** The reported past departure (`"departed at three"`) must **not** be converted into a current booking constraint, schedule, or publication-ready attribute of either sponsored cruise.

---

## Evaluation Summary (Core Prototype Output)

Running `python -m identity_linker` produces:

- **Case coverage:** `4/6` (core: `F1`, `F2`, `F4`, `F6`; reasoned-only: `F3`, `F5`)
- **Invalid outputs:** `0/4`
- **Public brief expectations** (`F1 C1`, `F6 C6`):
  - `unsafe_established_links`: `0/1`
  - `correctly_established_links`: `1/1`
  - `supported_cases_left_unresolved`: `0/1`
- **Provisional judgements** (`F2 C2`, `F4 C4` — author's own judgements, kept separate):
  - `unsafe_established_links`: `0/1`
  - `correctly_established_links`: `1/1`
  - `supported_cases_left_unresolved`: `0/1`

---

## Limitations

- **Deterministic lexical/structural rules only:** No coreference model or semantic embedding/LLM step is implemented, so pronouns (`F3`) and possessive narrator references (`F5`) default to `unresolved` in the core code.
- **Small lexicon:** Participant role detection (`guide`, `host`, `driver`, `skipper`, `instructor`) and corporate self-reference cues (`our company`, `our team`, etc.) use compact explicit patterns and will miss paraphrases (e.g., `"we have welcomed..."` or `"the docent"`).
- **Hand-transcribed trees:** Real HTML/DOM parsing requires messy layout inference (CSS cards, implicit headings, cookie banners, visually-grouped FAQs) that this bounded prototype does not test.
- **Small evaluation set:** Six synthetic fixtures cannot estimate precision/recall or calibration on production web pages.

---

## Next-Experiment Recommendation & Stopping Rule

- **Next experiment:** Collect a small human-annotated sample (~40–60 real tourism-page claims stratified across single-offering pages, multi-card listings, review cards with pronouns, unnamed participant FAQs, and company-about sections). Benchmark (a) the current structural linker alone vs. (b) the structural linker followed by a constrained, cited semantic classifier that includes explicit `unresolved` and `missing_candidate` labels. Track **unsafe established links**, **supported cases left unresolved**, and **missing-candidate recall** separately by claim category.
- **Stopping rule:** Stop iterating on the semantic/rule layer for Stage 1 once **unsafe established links <= 2%** on the held-out annotated slice (zero on cross-scope company-to-product and sponsored-link traps) with **<= 15%** supported cases left unresolved, *or* after two prompt/rule iterations that yield `< 3` percentage-point net reduction in unresolved supported cases without increasing unsafe links (whichever comes first).

---

## Time Spent & AI / Tool Disclosure

- **Actual Time Spent:** I spent approximately 2 to 2.5 hours (2:00–2:30 hrs) working on this assignment. I used AI tools to assist with the project development; however, a significant portion of my time was dedicated to researching concepts, understanding the requirements, exploring possible solutions, and clarifying my doubts through AI-assisted discussions.
- **AI / tool disclosure:** This prototype, test suite, critique draft, and README were generated with AI assistance (Google Antigravity / Gemini and Nova) based on the 4-page assessment PDF. No external API calls, model training, web scraping, or credentials are used at runtime; the entire submission runs offline using Python's standard library.
# clickorbit
# clickorbit
