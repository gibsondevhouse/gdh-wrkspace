# knowledge/frontend/

UI frameworks, styling systems, accessibility and design systems.

## Belongs here

- Framework patterns (Svelte 5 runes, and whatever comes next).
- Styling-system coexistence and precedence rules.
- Accessibility checklists.
- Build and script runbooks for frontend stacks (`kind: runbook`).

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [Motion tokens and scaffolding for a monochrome design system](motion-tokens-and-scaffolding-for-a-monochrome-design-system.md) — Duration scale, no-overshoot springs, state patterns and the six-layer scaffolding depth for a one-port editorial system.
- [Svelte 5 runes patterns](svelte5-runes-patterns.md) — The house idioms for `$props`, `$derived` vs `$effect`, snippets and typed component contracts in runes mode.
- [Tailwind v4 + daisyUI 5 + baby-ui coexistence](tailwind4-daisyui-babyui-coexistence.md) — Precedence rules for running two component systems on one CSS-first Tailwind config, and the unused-theme pattern.
- [Accessibility checklist](a11y-checklist.md) — Non-negotiables for every page plus the per-PR verification walk.
- [SvelteKit + Cloudflare Pages pnpm scripts](sveltekit-cloudflare-pnpm-scripts.md) — Runbook: what each `pnpm` script runs under the hood and which to run before commit, push or preview.

## Adding a document

```
python tools/new.py guide frontend "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
