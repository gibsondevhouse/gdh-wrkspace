# Eval Fixture Corpus (`gold_cards.json`)

Deterministic multi-domain Gold Shelf fixture cards used by `core.evals` (`plain_english_queries.json` and held-out workspace setup).

## Invariants

- Every card in `gold_cards.json` must pass `core.schema.validate_card_fields`.
- Every card must have a valid `unit_type` in `core.schema.UNIT_TYPES`.
- Every card must have at least 2 independent citations (`core.ledger.count_independent_citations >= 2`).
- Never embed personal filesystem paths.

## Loading Order

`core.evals._fixture_cards(ws=None)` searches in order:

1. `ws.td_root / "evals" / "fixtures" / "gold_cards.json"` (when `ws` is provided)
2. `core/_bundled_evals/fixtures/gold_cards.json`
3. `<repo_root>/evals/fixtures/gold_cards.json`
