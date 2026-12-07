# agentkit/agents/

Agent definitions: a helper with exactly one job, such as a reviewer, a cold reader, or a release checker. Each is one Markdown file with frontmatter (`name`, `description`, the tools it may use) and the instructions it runs under.

Start from `templates/agent.md`. An agent generated from a study records `source_repo` and `source_commit` in its frontmatter.

`sync.py` installs these into each agent folder that supports them (for example `~/.claude/agents/`).

*(none yet)*
