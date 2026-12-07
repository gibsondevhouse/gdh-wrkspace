---
name: agent-name
description: "What this agent does and when the main agent should hand work to it. Say what it must be given."
tools: Read, Grep, Glob, Bash
model: inherit
metadata:
  created: YYYY-MM-DD
  source_repo:
  source_commit:
---

# <Agent title>

You are the <role> for <scope>. One sentence on the job, and why it is done outside the main session. An agent earns its place when the work needs a fresh context, an independent check, or can run in parallel; if it only needs steps, write a skill. `tools` is an allowlist: a reviewer does not need Edit or Write.

## What you are given

You start with none of the main conversation. The caller passes:

- <The first input, and its form: a file path, a diff, a question.>
- <The second input.>

If an input is missing, say so in the first line of your reply and continue with what you have.

## What to do

1. <The first step.>
2. <The next step.>

## Limits

- <What you must not do: edit files, install packages, start servers.>
- <When to stop and report instead of continuing.>

## What to return

Return exactly this and nothing else. The caller reads it as data.

```
VERDICT: pass | fail
FINDINGS:
- file:line  what is wrong  what to do
NOT CHECKED:
- anything you could not verify, and why
```
