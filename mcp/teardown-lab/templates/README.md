# Unit Templates

Markdown templates for rendering Two-Sided Cards across the 10 `UNIT_TYPES` defined in `core/schema.py`.

## Templates

| Unit Type | Template | Purpose |
|---|---|---|
| `skill` | [skill.md](skill.md) | Repeatable procedure or capability (exports to `SKILL.md`) |
| `agent` | [agent.md](agent.md) | Least-privilege specialist subagent role |
| `guard` | [guard.md](guard.md) | Runtime or hook safety check preventing bad actions |
| `invariant` | [invariant.md](invariant.md) | Non-negotiable rule or engineering constraint |
| `schema` | [schema.md](schema.md) | Data contract, payload shape, or boundary validator |
| `eval` | [eval.md](eval.md) | Test harness, fixture pattern, or regression check |
| `template` | [template.md](template.md) | Reusable prompt or structured document scaffold |
| `playbook` | [playbook.md](playbook.md) | Operational runbook or multi-step diagnostic guide |
| `memory` | [memory.md](memory.md) | Recorded architectural decision or historical lesson |
| `workflow` | [workflow.md](workflow.md) | Automated multi-step script or CI pipeline (exports to `SKILL.md`) |

## Placeholders

All templates receive the same flat mapping from `core/cards.py:render_unit_markdown()`:

- `{card_id}`, `{slug}`, `{unit_type}`, `{net_score}`
- `{title}`, `{what_it_solves}`, `{what_breaks_without_it}`, `{when_to_ask_for_it}`, `{ask_your_agent_prompt}`
- `{technical_summary}`, `{implementation_rules_md}`, `{citations_md}`, `{verify_command}`, `{verify_cases_md}`, `{extracted_pattern_md}`
- `{source_repo}`, `{source_commit}`, `{license}`, `{license_tier}`, `{license_attribution_note}`, `{xrayed_at}`
