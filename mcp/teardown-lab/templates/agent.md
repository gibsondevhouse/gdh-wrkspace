# Agent Role: {title}

- **Card ID:** `{card_id}`
- **Unit Type:** `{unit_type}`
- **Score:** `{net_score}`
- **Source:** `{source_repo}` @ `{source_commit}` (`{license}`, X-rayed `{xrayed_at}`)

## Front (Plain English)

- **What it solves:** {what_it_solves}
- **What breaks without it:** {what_breaks_without_it}
- **When to ask for it:** {when_to_ask_for_it}
- **Ask your agent:** `{ask_your_agent_prompt}`

## Back (Agent Contract)

{technical_summary}

### Delegation & Least-Privilege Rules

{implementation_rules_md}

### Citations

{citations_md}

### Verify

- **Command:** `{verify_command}`
{verify_cases_md}

## Extracted Pattern

{extracted_pattern_md}

## License & Attribution

- **Source Repository:** `{source_repo}`
- **Source Commit:** `{source_commit}`
- **License:** `{license}` ({license_tier})
{license_attribution_note}
