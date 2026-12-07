# Third-party skills

Skills someone else maintains. They are **not** copied into this repo: each installer writes its own variant per agent and the copies go stale. Install them with their own tool on each machine. `tools/sync.py` manages only what is under `agentkit/`, so it never touches these.

| Skill | Install with | Kept up to date by | Notes |
|---|---|---|---|
| `comfy` | `comfy-cli` (writes to its own agent folder, for example `~/.gemini/config/skills/`) | `comfy-cli` | ComfyUI core workflows |
| `comfy-build` | `comfy-cli` | `comfy-cli` | |
| `comfy-custom-nodes` | `comfy-cli` | `comfy-cli` | |
| `comfy-debug` | `comfy-cli` | `comfy-cli` | |
| `comfy-deploy` | `comfy-cli` | `comfy-cli` | |
| `comfy-director` | `comfy-cli` | `comfy-cli` | |
| `comfy-relay` | `comfy-cli` | `comfy-cli` | |
| `microsoft-foundry` | `npx skills add microsoft/azure-skills` | `npx skills update` | Lock file at `~/.agents/.skill-lock.json` |
| `hatch-pet` | Codex (lands in `~/.codex/skills/`) | Codex | `~/.codex/skills/` is Codex's own folder, not a `skill_targets` entry; other agents see it only if you point them there |

These nine were first recorded on 2026-12-05, when the previous workspace imported them from the one agent folder each installer wrote to. Here they are listed, not vendored.

## Template row

| `skill-name` | `npx skills add owner/repo` | `npx skills update` | Lock file at `~/.agents/.skill-lock.json` |

## Left out on purpose

| Skill | Why |
|---|---|
| `impeccable` | Its installer writes a different variant into each agent's folder; one shared copy would break it. Update it with its own installer. |
| Skills a tool installs for itself (`~/.claude/skills/synced/`, `~/.codex/skills/.system/`, Antigravity `builtin/`, plugin skills) | Managed by the tool itself |
| Skills belonging to an upstream project you study (for example a large project's own `.agents/skills/`) | They belong to that repo; a study in `studies/<owner>__<repo>/` may reference them |
