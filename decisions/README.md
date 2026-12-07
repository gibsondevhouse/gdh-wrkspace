# decisions/

One short record per real decision about *how work is done here*, so the next person or agent knows why things are the way they are. Agents forget everything between sessions. This folder is the memory.

A decision that belongs to one project goes in `private/projects/<project>/decisions/`, not here.

## When to write one

- A choice between two or more approaches.
- A change to a rule in `AGENTS.md`, or to the layout.
- An idea that was considered and rejected, when someone is likely to suggest it again.

Mechanical edits, typo fixes and small local changes do not get a record.

## Rules

- File name: `NNNN-<slug>.md`. Four digits, never reused, in the order written. `python tools/new.py decision "<Title>"` picks the next number.
- A record is never edited after the day it is written. When a decision changes, write a new record and set the old one's `status` to `superseded` with `superseded_by:` pointing at the new file. That one line is the only edit allowed.
- `status` is `proposed`, `accepted`, `rejected` or `superseded`.
- Plain language. Explain a technical term the first time it appears.
- Every record is linked from `INDEX.md`.

Start from [TEMPLATE.md](TEMPLATE.md).
