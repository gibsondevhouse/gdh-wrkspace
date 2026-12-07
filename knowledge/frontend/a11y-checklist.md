---
title: Accessibility checklist
kind: checklist
status: current
created: 2026-12-03
updated: 2026-12-07
sources:
  - "shinjuterasu/frontend/a11y-checklist.md"
tags: [accessibility, a11y, frontend, review]
---

# Accessibility checklist

Generalized from what the strongest code here already does (a vendored button component, one project's written standards) so every project ships it, not just the ones that happened to. "a11y" is the usual abbreviation for accessibility: a, eleven letters, y.

## Non-negotiables (every page, every project)

- [ ] **Contrast:** text at least 4.5:1 against its background (3:1 for text 24px or larger, or 19px bold). A dark theme makes muted-on-dark the usual offender: check `text-base-content/70`-style opacities against real backgrounds, not intuition.
- [ ] **Touch targets:** interactive elements at least 44x44px effective hit area. Small visual buttons get padding, not smaller targets.
- [ ] **Keyboard:** every interaction reachable and operable by keyboard; visible focus ring (never `outline: none` without a replacement); logical tab order; Escape closes overlays. An anchor styled as a button that also activates on Space is the level of care expected.
- [ ] **Reduced motion:** every animation respects `prefers-reduced-motion` (the media query a user sets in their OS to ask for less movement). The global stylesheet zeroes press/enter scales and stagger under that query; new animation tokens must join that block.
- [ ] **Semantics first:** real `<button>`/`<a>`/`<label>`/headings before ARIA; `aria-*` only to fill genuine gaps (`aria-busy` on loading buttons, `sr-only` labels for icon-only controls).
- [ ] **Images and media:** meaningful `alt` (empty `alt=""` for decorative); no autoplaying motion without controls. Galleries and video embeds are where this slips.
- [ ] **Forms:** every input has a programmatic label; errors announced (`role="alert"` or `aria-live`), associated via `aria-describedby`, and never color-only.

## Verification per PR

- [ ] Keyboard-only walk of the changed flows (no mouse).
- [ ] One screen-reader spot check on new interactive components (VoiceOver on macOS, Narrator on Windows; both are built in).
- [ ] Lighthouse accessibility score of 95 or more on changed pages (part of the static-site CI budget in [Testing standards by project class](../testing/testing-standards-by-project-class.md)).
- [ ] `pnpm lint`: eslint-plugin-svelte's a11y warnings are errors, not noise; the vendored-components override is the only sanctioned exception.

## Component-specific reminders

- [ ] **Lightbox / modal:** trap focus, close on Escape, restore scroll position on close.
- [ ] **Masonry or reordered grids:** visual order must match DOM order, so tab order makes sense.
- [ ] **Findings from a keyboard-only audit** on any project flow back into this checklist, not into that project's notes alone.

## See also

- [Tailwind v4 + daisyUI 5 + baby-ui coexistence](tailwind4-daisyui-babyui-coexistence.md)
- [Svelte 5 runes patterns](svelte5-runes-patterns.md)
