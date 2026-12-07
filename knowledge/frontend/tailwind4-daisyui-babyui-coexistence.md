---
title: Tailwind v4 + daisyUI 5 + baby-ui coexistence
kind: guide
status: current
created: 2026-12-03
updated: 2026-12-07
sources:
  - "shinjuterasu/frontend/tailwind4-daisyui-babyui-coexistence.md"
tags: [tailwind, daisyui, baby-ui, css, theming, svelte]
---

# Tailwind v4 + daisyUI 5 + baby-ui coexistence

A SvelteKit app that runs two component systems on one Tailwind v4 CSS-first config needs precedence rules, or pages drift and the global stylesheet grows two parallel token vocabularies. This guide sets those rules: who wins where.

The three names, in one line each: **Tailwind** is the utility-class CSS framework; **daisyUI** is a Tailwind plugin that adds themed semantic component classes (`btn`, `card`); **baby-ui** is a shadcn-style set of Svelte 5 components that a CLI copies into your repo, so you own and edit the source.

## The three layers

| Layer | What it is | Source of truth |
| --- | --- | --- |
| Tailwind v4 | Utility classes; **CSS-first config**, meaning no `tailwind.config.js`: everything lives in the global stylesheet (say `src/routes/layout.css`) via `@import 'tailwindcss'`, `@plugin`, `@theme` | the global stylesheet |
| daisyUI 5 | Semantic component classes (`btn`, `card`, `badge`) themed by one named daisyUI theme; loaded with `@plugin 'daisyui' { themes: <theme> --default; }` | daisyUI theme variables (`--color-base-*`, `bg-base-200`, `text-base-content`) |
| baby-ui | Svelte 5 components vendored by the shadcn CLI into `src/lib/components/ui/`; styled by shadcn-style tokens (`--background`, `--primary`, `--muted-foreground`) via `@theme inline` | `variants.ts` per component + the token block in the global stylesheet |

## Precedence rules

1. **Interactive/animated widgets → baby-ui** (button, card, badge, and whatever else is vendored). They carry accessibility and motion work you should not re-implement.
2. **Page scaffolding and one-off semantic pieces → daisyUI** (`navbar`, `footer`, `hero`, alerts). Cheap, themed, no vendored code to maintain.
3. **Layout and spacing → raw Tailwind utilities**, always.
4. **Never mix the two token vocabularies in one element.** A daisyUI class (`bg-base-200`) and a shadcn token class (`bg-card`) resolve to *different* color systems that merely look similar. Pick the component's native vocabulary.
5. **New colors/tokens** go into the global stylesheet once: in the shadcn `:root`/`.dark` block only if baby-ui components consume them; otherwise prefer daisyUI's theme.

## The dead-weight pattern: a theme you never render

The shadcn CLI scaffolds a full **light theme** in `:root`, a `.dark` override block, and a `@custom-variant dark`. A site whose hard rule is single-theme (for example `<html class="dark" data-theme="...">` hardcoded) carries all of that for nothing. The options are always the same two:

- **A (recommended):** collapse the `.dark` values into `:root`, delete the unused theme values and the `dark` variant. Less file, no risk of a "wrong theme flash" from a missed class, honest about the constraint.
- **B:** keep both, record a decision "second theme retained for future opt-in", and accept roughly 200 dead lines.

Either way, record it in the project's own decision log; do not leave it ambient. The reasoning is general; the decision belongs to the project that makes it.

## Vendored component rules

- Add or update components only via the shadcn CLI (`components.json` holds the registry); the CLI's state folder (`.baby-ui/`) is never hand-edited.
- `cn()` (the class-merging helper) is defined once in the CLI-managed file (`src/lib/cn.ts`) and re-exported from `utils.ts`. One implementation; do not add another.
- Vendored components may violate house lint rules; an ESLint override for `src/lib/components/ui/**` exists for that. Do not widen it to app code.

## Quick reference

- Widget → baby-ui; scaffold → daisyUI; layout → utilities; one vocabulary per element.
- All theme config in the global stylesheet; no `tailwind.config.js` will ever exist here.
- Decide the unused-theme question (A above) and record it.

## See also

- [Svelte 5 runes patterns](svelte5-runes-patterns.md)
- [Accessibility checklist](a11y-checklist.md)
