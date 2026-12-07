# knowledge/

What you know, by topic. Guides, standards, checklists, runbooks and references, each marked by its `kind:` in the frontmatter. One file per subject; a subject that outgrows one file gets a folder with a `README.md`.

| Topic | Holds |
|---|---|
| [`ai-agents/`](ai-agents/README.md) | Working with coding agents: the system that makes them careful, rubrics, tool inventories |
| [`architecture/`](architecture/README.md) | How systems are shaped: repo structures, boundaries, branching, data modeling |
| [`backend/`](backend/README.md) | Servers, APIs, workers, auth implementation, jobs |
| [`data/`](data/README.md) | Databases, search, vectors, migrations, caching |
| [`frontend/`](frontend/README.md) | UI frameworks, styling, accessibility, design systems |
| [`generative-media/`](generative-media/README.md) | Image, video, audio generation; ComfyUI, Blender, local models, GPU work |
| [`infrastructure/`](infrastructure/README.md) | Hosting, DNS, SSL, CI, drives and machines, local runtimes |
| [`process/`](process/README.md) | How work moves: done, review, baselines, cadences |
| [`security/`](security/README.md) | Baselines, threat models, auth pitfalls, safe rendering, crypto |
| [`testing/`](testing/README.md) | Strategy, standards by project class, what to leave untested |

## Rules

- Describe the pattern, never the instance. No project, client, person or private host is named here. The instance goes in `private/projects/`.
- Every file starts from `templates/<kind>.md` (`python tools/new.py <kind> <topic> "<Title>"`), carries frontmatter, and is linked from `INDEX.md`.
- A claim cites evidence: a URL, a `studies/` folder, a commit. No evidence, write `n/a`.
- A new topic folder needs a decision record. These ten are meant to last.
