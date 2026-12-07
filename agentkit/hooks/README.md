# agentkit/hooks/

Hook definitions. A hook is a script a tool runs by itself at a fixed moment: before a commit, after an edit, before a tool call. Each file here describes one hook: when it fires, what it runs, what it must never do, and how to install it in each tool that supports hooks.

Start from `templates/hook.md`. The hook's script, if it has one, sits beside it as `<name>.py` or `<name>.sh` and uses only what ships with the language.

*(none yet)*
