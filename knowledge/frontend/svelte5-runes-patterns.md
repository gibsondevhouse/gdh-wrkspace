---
title: Svelte 5 runes patterns
kind: guide
status: current
created: 2026-12-03
updated: 2026-12-07
sources:
  - "shinjuterasu/frontend/svelte5-runes-patterns.md"
tags: [svelte, sveltekit, runes, components, typescript]
---

# Svelte 5 runes patterns

The runes idioms repeated across every SvelteKit project here. **Runes** are Svelte 5's reactivity primitives (`$state`, `$derived`, `$effect`, `$props`); they replace the implicit reactivity of Svelte 4. The house rule is to force runes mode in `vite.config.ts` (`runes: true` for everything outside `node_modules`) so the legacy syntax will not compile and these are the only idioms to learn.

## Component contracts: `$props()` + types

A vendored button component (one copied into `src/lib/components/ui/` by a shadcn-style CLI, so you own the source) is the house worked example:

- Declare a `Props` type in a `<script lang="ts" module>` block; export it so consumers can type against it.
- Destructure with defaults and rest: `let { ref = $bindable(null), variant, children, class: classProp, ...rest }: ButtonProps = $props();`
- `class` is reserved in JavaScript, so alias it (`class: classProp`) and merge with a `cn()` helper (a small function that joins class strings and resolves Tailwind conflicts).
- Forward native attributes by extending `HTMLButtonAttributes` (from `svelte/elements`) and spreading `{...rest}`. Never enumerate 40 props by hand.
- Expose the DOM node with `ref = $bindable(null)` + `bind:this={ref}`, not with `onMount` + exports.

## `$derived` vs `$effect`: the discipline

- `$derived(...)` for any value computable from other state. It is pure, lazy, and testable.
- `$effect(...)` **only** for real side effects: DOM APIs, subscriptions, timers, analytics. An `$effect` that just assigns state it computed from other state is a `$derived` wearing a disguise; refactor it. This is the number-one runes smell.
- `$state` for the owned mutable source of truth only; everything downstream derives.

## Snippets replace slots

A **snippet** is Svelte 5's reusable chunk of markup, passed as a value; it replaces the `<slot>` mechanism.

- `children?: Snippet` in props + `{@render children?.()}`. Note the optional call: a missing snippet should not throw.
- Named regions are named snippet props (`header?: Snippet`), not `<slot name>`.
- Internal repeated markup is a local `{#snippet faces()}...{/snippet}` block (a button that renders the same face twice, once as the idle state and once as the loading state, is the classic case). Cheaper than a child component when it shares the parent's scope.

## Small house rules

- Import from lib through a `package.json` `imports` alias such as `#lib/...`, not `$lib`, not relative paths climbing into lib.
- Event handlers are plain props in runes mode (`onclick={fn}`, no `on:` directive). When intercepting (a loading guard on a button), call the consumer's handler through, typed: `(onclick as ((e: MouseEvent) => void) | undefined)?.(event)`.
- `type` defaults: a `<button>` inside a form defaults to submit, so the house pattern pins `type={rest.type ?? 'button'}`.
- State classes via `data-*` attributes styled in CSS (`data-variant`, `data-on`), not class-string juggling.

## Quick reference

- `$props()` typed + rest-spread; `$bindable` for refs; `class` aliased through `cn()`.
- Derive, don't effect; effects touch the outside world only.
- Snippets over slots; optional-call render.
- One lib alias everywhere; `pnpm check` is the arbiter.

## See also

- [Tailwind v4 + daisyUI 5 + baby-ui coexistence](tailwind4-daisyui-babyui-coexistence.md)
- [SvelteKit + Cloudflare Pages pnpm scripts](sveltekit-cloudflare-pnpm-scripts.md)
