---
title: Motion tokens and scaffolding for a monochrome design system
kind: guide
status: current
created: 2026-12-10
updated: 2026-12-10
sources:
  - baby-ui README (provided with the request)
  - kanakkholwal developer profile (provided with the request)
  - the system's DESIGN.md v1.0 (provided with the request)
tags: [design-systems, motion, tokens, state, scaffolding, accessibility]
---

# Motion tokens and scaffolding for a monochrome design system

A design system is two products: a written contract and a working library. baby-ui is a large public library with two ports, a CLI and a registry. This system serves one editorial application with one port. This guide takes baby-ui's discipline, not its surface area, and turns it into concrete motion and interaction tokens for a monochrome editorial system, plus a scaffolding ladder for a plain TypeScript and CSS stack.

The two attached documents are the evidence. The baby-ui README describes its scope and its motion promise. The developer profile describes how it is built: one spec, measured contrast, parity tests, CSS-only springs, and deprecation by emptying. Those habits transfer. The 240 components do not.

## The short answer: how deep the scaffolding goes

You do not need ten packages, a CLI, a registry, or two ports. You need six layers and one honest port.

| Scope | Layers | Approximate size | Components | Calendar | When it is right |
|---|---|---|---|---|---|
| Prototype | contract, tokens | 1,200 lines | 6 | 1 week | this month |
| Disciplined v1 | contract to proof | 3,500–4,200 lines | 12 | 6 weeks part-time | now, for this system |
| Portable system | v1 plus distribution | 10,000+ lines | 40+ | 4–6 months | a second consumer exists |
| baby-ui class | all layers, two ports, CLI, docs site | 100,000+ lines | 240 × 2 | 12+ months | it is the product |

The expensive part of baby-ui is not its taste. It is its distribution model: two hand-written ports, a component CLI, a registry, 368 component folders, and a public documentation site. For one application, that surface is a second job. The discipline behind it is cheap and fits in six weeks.

The rest of this guide gives the motion layer, the state layer and the scaffolding plan.

## Two systems, side by side

| | baby-ui | This system |
|---|---|---|
| Consumer | public library, many apps | one application, then the house stack |
| Ports | React and Svelte, hand-written from one spec | one plain TypeScript and CSS port |
| Components | 240+ | 12 primitives, 5 behaviors |
| Distribution | CLI copies source; registry; docs site | copy the files into the app |
| Compatibility | shadcn/ui and shadcn-svelte API | its own names; no compatibility layer |
| Styling | Tailwind v4 and CSS variables | plain CSS cascade and CSS variables |
| Motion | CSS only, springs as `linear()` | CSS first, one tiny spring for direct manipulation |
| Contract | `DESIGN.md`, parity harness, design auditor | `DESIGN.md`, token contract test, motion lab |
| Visual language | playful, tactile, physical | printed, editorial, no overshoot |

The lesson is not "be smaller." It is "be complete at the scale you actually ship." A 12-component system with a real contract, real state rules and real proof is more disciplined than a 240-component system whose discipline you have not adopted.

## What baby-ui gets right

These are the principles worth carrying across, with the evidence from the README and profile.

| Principle | baby-ui evidence | Translation into this system |
|---|---|---|
| One spec is the source | 240+ components are "built once from a shared spec"; the profile records an 18.7 KB design contract with dated decisions | `DESIGN.md` owns the laws; this guide is its motion chapter; the code is a consequence |
| Components never name a colour | "Components read CSS variables and never name a colour" | Components name `--ink`, `--panel`, `--state-*`; no hex or OKLCH in a component |
| Motion is part of the API | "same props, same motion, same accessibility"; presses squish and popovers zoom | Motion is a token contract, not a per-page decision |
| CSS first | "All CSS, all tokens, all honouring reduced motion"; springs as CSS `linear()` curves; no JS animation library | CSS transitions and animations for every declarative case; one small spring only where velocity must survive a drag |
| Measure contrast | The profile records failed and rejected candidates; hairline edges justified at 1.16:1; adjacent surfaces at 1.15:1 | The nine-tone table is measured; motion never lowers a contrast result |
| One primitive per concern | One token file, one `tv()` contract per component, one `ActionResult` | One reveal, one popover, one focus ring, one spring module |
| Deprecation by emptying | Retired button effects remain as empty class strings; shadcn part names stay | Rename by adding an alias; retire by emptying the alias, never by deleting a public name |
| Proof in CI | `node --test`, a parity harness, a probe harness, a design auditor, a comment gate | A token contract test, a build-stamp hash, a motion lab, a manual accessibility probe |
| A written reason next to the code | "There is a written reason for most non-obvious choices" | A short `/* why */` above every non-obvious timer, clamp or exception |
| Design around the tool's limits | The type scale is reordered because `tailwind-merge` only knows certain names; the API follows the tool | Design around the cascade and the CSP: tokens are the bridge; no inline style blocks, no framework reactivity to hide a state |
| A comment gate | CI fails a comment over two lines | A review rule and, if needed, a script: one line of why, not a paragraph |

The profile also records a useful reversal: baby-ui moved from a JS animation library to CSS-only springs. That is the same direction this system already takes. The reversal is the point: motion is a property of the system, not a dependency.

## What not to copy

| baby-ui feature | Why it does not transfer | Trigger to revisit |
|---|---|---|
| Two ports | The system has one consumer and no framework. A second port doubles every test for no present user | A second app on a different renderer ships |
| 240 components | Surface area, not discipline. Every component costs a spec, CSS, a behaviour, a test and a doc | The same pattern is requested three times |
| shadcn drop-in API | The app does not use shadcn, Tailwind or `data-slot` | A public distribution is the goal |
| CLI and registry | Distribution infrastructure for many consumers | A second team consumes the system |
| Tailwind type workarounds | No Tailwind in the current stack | The portability target adopts Tailwind v4 |
| Agent UI, emails, OG images | Different media with different constraints | A real product surface needs them |
| A parity harness | There is nothing to compare until a second port exists | The second port exists |
| A public docs site | The specimen and the motion lab are enough for one team | External consumers arrive |

A design system becomes a product when it has consumers it does not control. Until then, distribution is overhead.

## The motion grammar

The system has three registers. Motion follows them.

| Mode | Motion | Durations | Rule |
|---|---|---|---|
| **Plate** (read) | none | 0 ms | Reading is the default state. If a transition can be removed, remove it |
| **Panel** (operate) | state changes only | 90–260 ms | Reversible, interruptible, never an entrance |
| **Broadcast** (data) | reveal and draw once | 520–780 ms | One shot, no loop, no bounce |

The four laws:

1. **Motion belongs to the data and the state, never the box.** A module does not animate. Its chart does. A button changes state; the page does not slide in.
2. **Enter from the trigger, leave to the trigger.** A popover starts at its trigger edge. A disclosure grows from its header. A toast enters from the edge that owns it. If the origin is lost, the motion is decoration.
3. **No overshoot.** Springs are critically damped. Data never springs. A chart that wobbles is a chart that jokes.
4. **Every animation is one-shot or interruptible.** Nothing loops. Nothing animates twice. The one exception is a determinate progress indicator, and this system uses a static status instead.

### Springs in a print world

baby-ui's motion promise is physical: "presses squish, popovers zoom from their trigger, panels grow instead of popping." That is right for a tactile component library. This system is a printed record. The translation is deliberately quieter:

| baby-ui | This system | Why |
|---|---|---|
| Press squish (scale) | 1 px downward shift, 90 ms | The page is paper; paper does not squash |
| Popover zoom from the trigger | Fade plus 4 px from the trigger edge, 120 ms in, 90 ms out | Zoom is an entrance; the system forbids entrances |
| Panel grows instead of popping | Height or grid-row reveal, 260 ms, no bounce | Growth is allowed when it explains where the content came from |
| Bouncy spring | Critically damped settle, no overshoot | The world never overshoots |
| JS animation library | CSS transitions; one 1.4 KB spring module for drag release | No dependency, no runtime for the common case |

A spring is still useful. It gives a panel a physical settle, and it gives a dragged drawer the velocity it already had. The difference is that the spring is tuned to arrive, not to wobble.

### The duration scale

Eight steps, roughly a 1.4–1.6 ratio, all on round numbers. The current tokens already use five of them; the scale adds the missing rungs.

| Token | Value | Semantic alias | Use |
|---|---|---|---|
| `--t-1` | 90 ms | `--t-press`, `--t-close` | Press feedback, popover exit |
| `--t-2` | 120 ms | `--t-state`, `--t-open` | Hover, focus, selection, popover entry |
| `--t-3` | 180 ms | `--t-tap`, `--t-collapse` | Toggle, tap confirmation, quick close |
| `--t-4` | 260 ms | `--t-panel` | Disclosure, panel open |
| `--t-5` | 420 ms | `--t-settle` | Drawer or panel settle with the spring |
| `--t-6` | 520 ms | `--t-reveal` | Block reveal on scroll |
| `--t-7` | 780 ms | `--t-draw` | Chart series draw |
| `--t-8` | 960 ms | `--t-hero` | Masthead only, once, if it ever moves |

Rules for the scale:

- A component uses the semantic alias, never a raw millisecond.
- Nothing below 90 ms is perceptible; nothing above 960 ms is a state change.
- Exit is never slower than entry. The popover enters at 120 and leaves at 90. The disclosure enters at 260 and leaves at 180.
- A duration is not a delay. Stagger is a separate token (`--stagger: 60 ms`) and is used only for a group that arrives together.

### The easing family

One primary curve, one exit curve, one linear curve, two springs. That is the whole family.

| Token | Value | Use |
|---|---|---|
| `--ease-register` | `cubic-bezier(0.16, 1, 0.3, 1)` | The house curve: fast start, long settle, no overshoot |
| `--ease-exit` | `cubic-bezier(0.4, 0, 1, 1)` | Leaving: starts slower, gets out of the way |
| `--ease-linear` | `linear` | Only for a mechanical reveal, such as a rule that wipes |
| `--spring-settle` | `linear(0, 0.085, 0.215, 0.354, 0.483, 0.595, 0.688, 0.762, 0.821, 0.866, 0.9, 0.927, 0.946, 0.961, 0.971, 0.979, 0.985, 0.989, 0.992, 0.994, 1)` | Panels and drawers, 420 ms, critical damping |
| `--spring-snap` | `linear(0, 0.104, 0.264, 0.426, 0.567, 0.681, 0.769, 0.836, 0.884, 0.919, 0.944, 0.961, 1)` | Short physical settle, 180 ms. Reserved; the drawer uses `spring.ts` |

The two springs are **critically damped**. They approach 1 and never cross it. They are sampled from:

```
x(t) = 1 − e^(−ωt) · (1 + (ω − v₀)t)
```

with `ω = 18`, `v₀ = 2` over 420 ms for the settle, and `ω = 30`, `v₀ = 3` over 180 ms for the snap. The initial velocity is why the curve rises faster than an exponential ease while still arriving flat.

The `linear()` function maps the curve over the transition's duration. The same token used at 180 ms feels quicker than at 420 ms; the shape does not change.

Do not use an underdamped spring. A spring with `ζ < 1` crosses 1 and comes back. The README does not state baby-ui's damping ratio; the profile only records that its springs are CSS `linear()` curves. This system chooses critical damping, because the rule is "no overshoot." If a reviewer asks for "more bounce," the correct answer is "that is a different world."

### Distance, not scale

| Token | Value | Use |
|---|---|---|
| `--press-shift` | 1 px | Active button or row |
| `--popover-shift` | 4 px | Popover entry offset |
| `--reveal-shift` | 10 px | Block reveal |
| `--parallax-max` | 8 px | The most any decorative layer may move |
| `--scale-none` | 1 | The only scale in the system |

Opacity may go from 0 to 1 for a reveal. Scale stays at 1. Blur stays at 0. Rotation is allowed only for a disclosure chevron, 90 degrees, 180 ms.

## The token layer, v1.1

This block is additive. It keeps the existing names and adds the missing rungs, the semantic aliases, the springs and the state tokens. It assumes the nine-tone ramp from `DESIGN.md` and the current curve.

```css
:root {
  /* 01 · TIME
     One scale. Components use the semantic aliases, never these numbers. */
  --motion-scale: 1;

  --t-1: 90ms;   /* press, close */
  --t-2: 120ms;  /* state, open */
  --t-3: 180ms;  /* tap */
  --t-4: 260ms;  /* panel */
  --t-5: 420ms;  /* settle */
  --t-6: 520ms;  /* reveal */
  --t-7: 780ms;  /* draw */
  --t-8: 960ms;  /* hero */

  --t-press:  calc(var(--t-1) * var(--motion-scale));
  --t-state:  calc(var(--t-2) * var(--motion-scale));
  --t-open:   calc(var(--t-2) * var(--motion-scale));
  --t-close:  calc(var(--t-1) * var(--motion-scale));
  --t-tap:    calc(var(--t-3) * var(--motion-scale));
  --t-collapse: calc(var(--t-3) * var(--motion-scale));
  --t-panel:  calc(var(--t-4) * var(--motion-scale));
  --t-settle: calc(var(--t-5) * var(--motion-scale));
  --t-reveal: calc(var(--t-6) * var(--motion-scale));
  --t-draw:   calc(var(--t-7) * var(--motion-scale));
  --t-hero:   calc(var(--t-8) * var(--motion-scale));

  /* 02 · CURVES
     One house curve, one exit, two no-overshoot springs. */
  --ease-register: cubic-bezier(0.16, 1, 0.3, 1);
  --ease-exit:     cubic-bezier(0.4, 0, 1, 1);
  --ease-linear:   linear; /* reserved for a mechanical reveal */
  --spring-settle: linear(0, 0.085, 0.215, 0.354, 0.483, 0.595, 0.688,
    0.762, 0.821, 0.866, 0.9, 0.927, 0.946, 0.961, 0.971, 0.979,
    0.985, 0.989, 0.992, 0.994, 1);
  /* Reserved: a 180 ms settle for a future physical control.
     The drawer uses spring.ts because velocity must survive the drag. */
  --spring-snap:   linear(0, 0.104, 0.264, 0.426, 0.567, 0.681, 0.769,
    0.836, 0.884, 0.919, 0.944, 0.961, 1);

  /* 03 · DISTANCE */
  --press-shift: 1px;
  --popover-shift: 4px;
  --reveal-shift: 10px;
  --parallax-max: 8px;
  --stagger: 60ms;

  /* 04 · FOCUS */
  --focus-width: 2px;
  --focus-offset: 2px;

  /* 05 · STATE
     Achromatic. Every component reads these, never a hex. */
  --state-hover-bg: var(--panel);
  --state-invert-bg: var(--ink-strong);
  --state-invert-ink: var(--paper);
  --state-selected-bg: var(--ink-strong);
  --state-selected-ink: var(--paper);
  --state-disabled-ink: var(--ink-3);
  --state-disabled-border: var(--line);
  --state-focus: var(--ink-strong);
  --state-invalid: var(--ink-strong);
}
```

Why `--motion-scale` exists: the motion lab needs a 4× mode. Every duration is multiplied in one place. A duration that is not wrapped in `calc()` cannot be slowed down, which is a useful test in itself.

Why no `transition: all`: it animates properties nobody chose, including layout. List the properties: `opacity`, `transform`, `background-color`, `color`, `border-color`, `outline-color`, `clip-path` (rarely). Never `width`, `height`, `top`, `left`, `margin` or `font-size`.

### The spring generator

The samples are not magic. Regenerate them when the response changes:

```python
import math

def critical(t, w=18, v0=2.0):
    # Critically damped step response with initial velocity v0.
    return 1 - math.exp(-w * t) * (1 + (w - v0) * t)

def linear_curve(duration, w, v0, n=21):
    values = [0.0]
    for i in range(1, n - 1):
        values.append(round(critical(duration * i / (n - 1), w, v0), 3))
    values.append(1.0)
    if any(v > 1.0001 for v in values):
        raise ValueError("spring overshoot: retune damping")
    if any(b < a for a, b in zip(values, values[1:])):
        raise ValueError("spring is not monotonic")
    return "linear(" + ", ".join(f"{v:g}" for v in values) + ")"

print(linear_curve(0.42, 18, 2.0))
print(linear_curve(0.18, 30, 3.0, 13))
```

The check is the contract: a spring that overshoots or moves backwards fails the generator. A silent clamp hides a bad tune.

### The drift this guide fixed

When this guide was written, `DESIGN.md` said the house curve was `cubic-bezier(0.2, 0, 0, 1)` and the reveal was 480 ms, the draw 720 ms. The tokens already used `cubic-bezier(0.16, 1, 0.3, 1)`, `--t-reveal: 520ms` and `--t-draw: 780ms`. The code was ahead of the document.

The spec was reconciled to the code on 2026-12-10. The old curve and durations belong in the changelog as superseded values, never as an alternative in the spec. If you copy an older spec, reconcile it before adding v1.1. A system with two truths is already broken.

## Interaction state patterns

Motion is the visible part of state. A state token is the contract underneath it. The system has no colour to signal state, so every state must be legible as tone, rule, weight or text.

### The state tokens

| State | Background | Ink | Border | Extra signal |
|---|---|---|---|---|
| Default | `--paper` | `--ink` | `--line-strong` | none |
| Hover | `--state-hover-bg` (`--panel`) or invert | `--ink-strong` or `--paper` | `--line-strong` | The whole control changes, never a 2 px hint |
| Focus | unchanged | unchanged | `--ink-strong` | `outline: 2px solid var(--ink-strong); outline-offset: 2px` |
| Active (press) | invert or unchanged | invert | `--ink-strong` | `translateY(1px)`, 90 ms |
| Selected | `--ink-strong` | `--paper` | `--ink-strong` | `aria-pressed` or `aria-selected`; no tick mark |
| Disabled | `--paper` | `--ink-3` | `--line` | native `disabled`, or `aria-disabled` plus a key guard; never opacity alone |
| Busy | unchanged | `--ink-2` | `--line-strong` | `aria-busy` plus a static `Loading` label; no spinner, no shimmer |
| Invalid | `--paper` | `--ink` | `--ink-strong` | 2 px rule, message, `aria-invalid`; no red |
| Success | `--paper` | `--ink` | `--line-strong` | A solid square and a status sentence; no green |

Two rules sit above the table:

1. **Hover is not a state on touch.** Put every hover rule behind `@media (hover: hover) and (pointer: fine)`. A tablet must not keep a hover after a tap.
2. **Focus is never removed.** `:focus-visible` is the only focus selector. The outline uses `outline`, not `box-shadow`, so it survives overflow and forced colours.

### The component matrix

| Component | Hover | Press | Selected | Notes |
|---|---|---|---|---|
| Button | Fill inverts to `--ink-strong`, text `--paper` | 1 px down | n/a | 34 px medium, 28 px small, 44 px touch |
| Icon button | Same as button | 1 px down | n/a | 16 px stroked icon, accessible name |
| Input | Border `--line-strong` | n/a | n/a | Focus: 1 px `--ink-strong` border plus the 2 px outline |
| Select | Same as input | n/a | n/a | Native select; no custom menu unless required |
| Segment | Cell background `--panel` | 1 px down | Active cell inverts | A group of buttons with `aria-pressed`; no sliding indicator |
| Link | Underline 1 px to 2 px | n/a | n/a | Focus outline around the text, 2 px offset |
| Row | Fill `--panel` | n/a | 2 px left rule | The rule is a `::before`, not a shadow |
| Tab | Text `--ink` | n/a | Text `--ink-strong` plus 2 px bottom rule | No sliding pill. Panels change instantly |
| Popover trigger | Same as button | Same as button | `aria-expanded="true"` | Focus returns to the trigger on close |
| Plate | none | none | none | Reading has no interactive state |
| Chart | none | none | none | One annotation; no hover tooltip as the only label |
| Toast | n/a | n/a | n/a | Enters from the owning edge; pauses on hover and focus |

### The button recipe

```css
.btn {
  min-height: var(--ctrl-md);
  padding: 0 14px;
  border: 1px solid var(--line-strong);
  border-radius: 0;
  background: var(--paper);
  color: var(--ink);
  font: 500 13px/1 var(--font-ui);
  transition:
    background-color var(--t-state) var(--ease-register),
    border-color var(--t-state) var(--ease-register),
    color var(--t-state) var(--ease-register),
    transform var(--t-press) var(--ease-register);
}

@media (hover: hover) and (pointer: fine) {
  .btn:hover {
    background: var(--state-invert-bg);
    border-color: var(--state-invert-bg);
    color: var(--state-invert-ink);
  }
}

.btn:active { transform: translateY(var(--press-shift)); }

.btn:focus-visible {
  outline: var(--focus-width) solid var(--state-focus);
  outline-offset: var(--focus-offset);
}

.btn[disabled],
.btn[aria-disabled="true"] {
  color: var(--state-disabled-ink);
  border-color: var(--state-disabled-border);
  pointer-events: none;
}
```

The transition lists four properties. It does not list `all`, and it does not animate `width` or `height`.

`aria-disabled` is not a disabled control. Prefer the native `disabled` attribute on a button. If the control must stay focusable, keep `aria-disabled` and cancel activation in the event handler; CSS alone cannot stop Enter.

### The error pattern without colour

```html
<div class="field" data-invalid>
  <label class="field__label" for="docket">Docket number</label>
  <input class="ui-input" id="docket" name="docket"
         aria-invalid="true" aria-describedby="docket-error" />
  <p class="field__error" id="docket-error">
    <span class="field__mark" aria-hidden="true"></span>
    Use the form EPA-HQ-2026-0412.
  </p>
</div>
```

```css
.field[data-invalid] .ui-input { border-color: var(--state-invalid); }
.field__error {
  margin-top: 6px;
  padding-left: 10px;
  border-left: 2px solid var(--ink);
  font: 400 12px/1.4 var(--font-ui);
  color: var(--ink-2);
}
.field__mark {
  display: inline-block;
  width: 6px;
  height: 6px;
  margin-right: 6px;
  background: var(--ink);
}
```

The message is announced through `aria-describedby`, not through a colour change alone. The 2 px left rule is the visual signal. A screen reader user hears the sentence; a colour-blind user sees the rule and the square; a print reader sees the same.

### Busy, empty, success

- **Busy.** Set `aria-busy="true"` on the region. Replace the content with a centred `Loading` stamp and a 1 px rule. Do not shimmer. A shimmer is ambient motion, and the system forbids ambient motion. If the wait has a known length, use a determinate 1 px bar that fills once.
- **Empty.** One rule, one sentence, one action. No illustration, no mascot, no exclamation mark. Example: `No dockets match this filter.` followed by a text button `Clear filters`.
- **Success.** A solid 6 px square, the word `Saved`, and the time. `role="status"` with `aria-live="polite"`. No checkmark animation, no green.

### Why no sliding indicator

A segmented control with a sliding pill is a popular component and a poor fit here. The pill is an entrance on every selection, it animates a box that has no data meaning, and it adds a second geometry to keep in sync. The system inverts the active cell. The state change is 120 ms of background and ink. The content changes instantly. That is the whole interaction.

## Interaction choreography

A pattern is a small timeline. Write it down once, then reuse it.

| Pattern | Enter | Exit | Curve | Rules |
|---|---|---|---|---|
| Popover | 120 ms | 90 ms | standard | Fade plus 4 px from the trigger edge; no scale; focus moves in; Escape and outside click close; focus returns |
| Disclosure | 260 ms (`--t-panel`) | 180 ms (`--t-collapse`) | standard | Grid rows from `0fr` to `1fr`; `aria-expanded`; the header stays put |
| Drawer drag | none | 420 ms | spring | No transition while the pointer is down; the release carries velocity; clamp 280–520 px |
| Toast | 120 ms | 90 ms | standard | One at a time; 5 s; pause on hover and focus; `role="status"` |
| Reveal | 520 ms | none | standard | Opacity 0 to 1, 10 px up, 60 ms stagger, once; the default state is visible |
| Chart line | 780 ms | none | standard | Dash offset from 1 to 0; begins after the axes |
| Chart bars | 780 ms | none | standard | Grow from the baseline, 60 ms stagger, once |
| Copy status | immediate | 2 s | none | Text appears and is announced; no icon animation |
| Mode switch | 120 ms | none | standard | The segment state changes; the text changes instantly; focus stays |

### The popover

```css
.popover {
  position: absolute;
  z-index: var(--z-popover);
  min-width: 240px;
  padding: 16px;
  border: 1px solid var(--line-strong);
  background: var(--panel);
  color: var(--ink);
  opacity: 0;
  transform: translateY(var(--popover-shift));
  transform-origin: var(--origin, top left);
  transition:
    opacity var(--t-open) var(--ease-register),
    transform var(--t-open) var(--ease-register);
}

.popover[data-open="true"] {
  opacity: 1;
  transform: translateY(0);
}

.popover[data-closing="true"] {
  opacity: 0;
  transform: translateY(var(--popover-shift));
  transition-duration: var(--t-close);
  transition-timing-function: var(--ease-exit);
}
```

The `transform-origin` is set from the trigger rectangle at open time. The popover does not scale. The shadow is the one allowed elevation; on black it is nearly invisible, so the `--panel` tone and the border do the separating.

A popover is not a modal dialog. Move focus into it when it opens, close on `Escape` or an outside pointer event, and return focus to the trigger. If the task must block the page, use a modal dialog instead: add `aria-modal="true"`, make the rest of the page inert, and trap `Tab`. Do not pull in a library for either case.

### The drawer spring

CSS cannot inherit the velocity of a pointer. A drawer that is thrown needs a small physics loop. This is the one place where a tiny JS animation is justified.

```ts
const STIFFNESS = 180;
const DAMPING = 27; // >= 2 * sqrt(180) ≈ 26.8: critical, no overshoot

export function springTo(
  from: number,
  to: number,
  velocity: number,
  onUpdate: (value: number) => void,
  reduced: boolean,
): void {
  if (reduced) { onUpdate(to); return; }
  let x = from;
  let v = velocity;
  let last = performance.now();
  const tick = (now: number) => {
    const dt = Math.min((now - last) / 1000, 1 / 30);
    last = now;
    v += (-STIFFNESS * (x - to) - DAMPING * v) * dt;
    x += v * dt;
    if (Math.abs(x - to) < 0.5 && Math.abs(v) < 5) { onUpdate(to); return; }
    onUpdate(x);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
```

During the drag, set `transition: none` and write the width to a CSS variable. On release, call `springTo(width, target, velocity, ...)`. Clamp before the animation, not during it. Persist the width only after the settle, not on every frame.

Keep a generation token and cancel the previous `requestAnimationFrame` loop when a new release starts. A second release must not fight the first one.

A bouncy spring would use `DAMPING < 26.8`. Do not. The drawer is a tool, not a performance.

### Reduced motion

The final state is the default state. The media query removes motion; it does not hide content.

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }

  .reveal { opacity: 1; transform: none; }
  .chart .series-line { stroke-dashoffset: 0; }
  .chart .area, .chart .series-dot, .chart .hbar__fill { opacity: 1; transform: none; }
  .popover { opacity: 1; transform: none; }
}
```

This block belongs in the base layer, not in each component. A component that adds an animation must also add its final state here, or the default-visible rule fails.

### The motion lab

A design system needs a place to watch motion. The specimen is a page; the motion lab is a tool.

- One row per pattern: press, focus, popover, disclosure, drawer release, toast, reveal, line draw, bar draw.
- A `Replay` button per row.
- A `4×` switch that sets `--motion-scale: 4` on the root.
- A `Reduced motion` switch that applies the same styles as the media query.
- A `Freeze` switch that sets `animation-play-state: paused` and `transition: none`, so a frame can be judged like a printed page.
- A text note under each row: duration, curve, and what must not happen.

The lab is static HTML, CSS and a small script. It is the cheapest regression test for motion, and it gives reviewers a shared vocabulary.

## Scaffolding depth

The ladder has six layers. Each layer has a minimum artifact and a mature artifact. baby-ui is at the mature end of every row; this system needs the minimum plus proof.

| Layer | What done means | Minimum artifact | Mature artifact | baby-ui equivalent |
|---|---|---|---|---|
| 0. Contract | Laws, non-goals, acceptance tests, dated decisions | `DESIGN.md` 8–10 KB | Contract plus a decision log and a changelog | 18.7 KB contract, dated decisions |
| 1. Tokens | One source, semantic aliases, no raw values in components | `01_tokens.css` | Generated CSS plus typed token map plus a contract test | Token packages, two themes |
| 2. Primitives | The shared shapes and states | 12 CSS recipes | 40+ recipes with variants | 240+ React and Svelte components |
| 3. Behaviours | Focus, popover, reveal, spring, toast | 5 typed modules | 20 modules with tests | Base UI and bits-ui, parity harness |
| 4. Patterns | Page and data recipes | 6 examples | A pattern library | Blocks, charts, agent UI |
| 5. Proof | The system is testable by someone else | Motion lab, token test, accessibility checklist, build stamp | Visual regression, probe harness, design auditor | `node --test`, parity, probe, auditor, CI gates |
| 6. Distribution | Another consumer can adopt it | Copy the files | Package, CLI, registry, docs site | 10 packages, CLI, registry, docs site |

### The budget

| Layer | Lines (order of magnitude) | Time |
|---|---|---|
| Contract | 400 | 2 days |
| Tokens plus contract test | 250 + 80 | 3 days |
| 12 primitives | 700 | 8 days |
| 5 behaviours | 600 | 8 days |
| Pattern recipes | 900 | 6 days |
| Motion lab, specimen, docs | 800 | 4 days |
| Tests and a11y probe | 400 | 4 days |
| **Total** | **≈4,100** | **≈6 weeks part-time** |

The numbers are a budget, not a promise. The point is the shape: 12 components and 5 behaviours, not 240 components and 2 ports.

### Fit to the stack

The consumer is a Vite 8, strict TypeScript, framework-free app with a plain CSS cascade and a strict CSP. Four constraints shape the motion layer:

| Constraint | Consequence |
|---|---|
| Strict CSP: no `<style>` blocks and no inline JS handlers | Motion lives in external CSS and typed modules. Dynamic values go through `element.style.setProperty` on existing nodes. Never inject a `<style>` tag, `eval`, or an inline handler. |
| No framework | Behaviours are typed DOM controllers with a cleanup function. The app owns state and markup; the controller only binds events and classes. |
| Static build with a build stamp | The token CSS is imported first in the cascade. `build-stamp.json` should include a hash of `01_tokens.css`. The existing build-stamp test fails when the CSS changes without a new stamp. |
| No CDN and no polyfill budget | Fonts and CSS are self-hosted. `linear()` is native; older engines get the cubic-bezier fallback below. |

The app already owns the state module and an HTML escape helper. Motion modules receive elements and never build HTML strings, so they cannot bypass that boundary.

Browser baseline: `linear()` ships in Chrome 113+, Safari 17.2+ and Firefox 112+. `:focus-visible` and animatable `grid-template-rows` are available in the same range. Declare a fallback first, then upgrade:

```css
:root { --spring-settle: cubic-bezier(0.16, 1, 0.3, 1); }
@supports (transition-timing-function: linear(0, 1)) {
  :root {
    --spring-settle: linear(0, 0.085, 0.215, 0.354, 0.483, 0.595, 0.688,
      0.762, 0.821, 0.866, 0.9, 0.927, 0.946, 0.961, 0.971, 0.979,
      0.985, 0.989, 0.992, 0.994, 1);
  }
}
```

The token contract test is a Node test in a Python-tested build. One test file is enough; do not add a frontend test framework for it.

### The file tree

```text
design-system/
  DESIGN.md
  CHANGELOG.md
  decisions/
    0001-motion-scale.md
  tokens/
    01_tokens.css
    02b_primitives.css
  specimen.html
  motion-lab.html

app/src/
  styles/
    01_tokens.css
    02_base.css
    02b_primitives.css
  motion/
    spring.ts
    reveal.ts
    popover.ts
    disclosure.ts
    toast.ts
  tests/
    motion-tokens.test.mjs
    spring.test.mjs
```

The system folder is the source. The app copies the files. There is no package to publish and no version resolver to debug.

### The token contract test

This is the cheapest guard against drift. It checks the names, not the values; values change with design review.

```js
// app/tests/motion-tokens.test.mjs
import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

const css = readFileSync(new URL("../src/styles/01_tokens.css", import.meta.url), "utf8");
const required = [
  "--motion-scale", "--t-press", "--t-state", "--t-open", "--t-close",
  "--t-panel", "--t-settle", "--t-reveal", "--t-draw",
  "--ease-register", "--spring-settle", "--spring-snap",
  "--focus-width", "--focus-offset", "--press-shift",
];

test("motion tokens are present", () => {
  const missing = required.filter((name) => !css.includes(`${name}:`));
  assert.deepEqual(missing, []);
});

test("durations are scaled, not raw", () => {
  assert.match(css, /--t-state:\s*calc\(var\(--t-2\) \* var\(--motion-scale\)\)/);
});
```

Add the SHA-256 of `01_tokens.css` to `build-stamp.json`. The build-stamp test then proves the shipped CSS is the reviewed CSS. This is the same principle as the app's existing build stamp, applied to the token file.

### The test ladder

1. **Pure functions** with `node --test`: spring clamp, duration scale, focus order helper, id generation.
2. **The motion lab** by hand, at 1× and 4×, with reduced motion.
3. **The accessibility checklist** by keyboard only: every control reachable, every focus visible, every error announced.
4. **A browser probe** when the system has a stable page: one Playwright script for reveal-once, popover focus return, and reduced motion. One script, not a framework.
5. **Visual regression** only after the layout freezes. Two sizes, dark, grayscale. A pixel diff is a tool, not a goal.

The order matters. A visual diff on a moving target teaches nothing.

### Governance

- **Version.** Stay at `0.x` until the tokens freeze at the first integration. `1.0` means the names are stable. A breaking rename needs a major version and a migration note.
- **Aliases.** Add a new name, keep the old one as an alias, change the call sites, then empty the alias. Never delete a public name in the same release that introduces the replacement.
- **Changelog.** One line per token or component change. Say why, not just what. "Popover exit shortened to 90 ms so it does not lag the click" is a line.
- **Decisions.** Every reversal gets a dated decision note, like baby-ui's dated design decisions. The reversal is part of the record.
- **Comments.** One line of why above a non-obvious timer, clamp or exception. Do not restate the code.
- **One owner.** A system with no owner becomes a style guide. One person accepts changes and runs the checklist.

### The 30/60/90 plan

| Window | Deliverable | Exit criterion |
|---|---|---|
| Days 1–3 | Audit for new drift (the 2026-12-10 motion drift is fixed); inventory the existing primitives; motion lab skeleton | `DESIGN.md` section 5.4 matches the code; the lab opens |
| Week 1 | Token v1.1, semantic aliases, contract test, 4× switch | The contract test fails when a token is removed |
| Weeks 2–3 | 12 primitives with all states; keyboard pass | Every control has hover, focus, press, disabled and error where relevant |
| Weeks 4–5 | Reveal, popover, disclosure, toast, drawer spring; tests | Popover returns focus; drawer settles without overshoot; reveal fires once |
| Week 6 | Motion lab, specimen, docs, changelog | A newcomer can replay every pattern and read its rules |
| Weeks 7–8 | Integrate into the app; measure; fix | Build stamp includes the token hash; no console or a11y regressions |
| Day 90 | Freeze v1.0; decide the second-consumer trigger | The changelog is current; the deprecation policy is written |

## Worked example: a popover and a reveal

The pattern is the same in plain TypeScript or Svelte. The markup owns the state; the script owns the behaviour; the CSS owns the motion.

```html
<button class="btn" type="button" id="cite-toggle"
        aria-expanded="false" aria-controls="cite-popover">Cite this</button>

<div class="popover" id="cite-popover" role="dialog" tabindex="-1"
     aria-labelledby="cite-title" hidden>
  <p class="mono" id="cite-title">5 U.S.C. § 553</p>
  <p class="caption">Rulemaking. Final rule.</p>
</div>
```

```ts
export function bindPopover(trigger: HTMLElement, panel: HTMLElement): () => void {
  let open = false;
  let lastFocus: HTMLElement | null = null;
  let closeTimer: number | undefined;

  const show = () => {
    if (closeTimer) { window.clearTimeout(closeTimer); closeTimer = undefined; }
    lastFocus = document.activeElement as HTMLElement;
    panel.hidden = false;
    delete panel.dataset.closing;
    void panel.offsetWidth; // render the closed state before the open state
    panel.dataset.open = "true";
    trigger.setAttribute("aria-expanded", "true");
    open = true;
    (panel.querySelector<HTMLElement>("button, [href], input, [tabindex]") ?? panel).focus();
  };

  const hide = () => {
    open = false;
    trigger.setAttribute("aria-expanded", "false");
    panel.dataset.open = "false";
    panel.dataset.closing = "true";
    closeTimer = window.setTimeout(() => {
      panel.hidden = true;
      delete panel.dataset.closing;
      closeTimer = undefined;
      if (panel.contains(document.activeElement) || document.activeElement === document.body) {
        lastFocus?.focus();
      }
    }, 90);
  };

  const onKey = (event: KeyboardEvent) => {
    if (event.key === "Escape" && open) { event.preventDefault(); hide(); }
  };
  const onPointer = (event: PointerEvent) => {
    if (open && !panel.contains(event.target as Node) && !trigger.contains(event.target as Node)) hide();
  };

  const onClick = () => (open ? hide() : show());
  trigger.addEventListener("click", onClick);
  document.addEventListener("keydown", onKey);
  document.addEventListener("pointerdown", onPointer);

  return () => {
    document.removeEventListener("keydown", onKey);
    document.removeEventListener("pointerdown", onPointer);
    trigger.removeEventListener("click", onClick);
    if (closeTimer) window.clearTimeout(closeTimer);
  };
}
```

The forced reflow renders the closed state before the open state; without it, the browser can skip the entry transition. The close waits for the 90 ms exit before hiding. The timeout is the one place where a duration literal is allowed, and it should read from the token in a real implementation (or use `transitionend`). Prefer `transitionend` with a fallback timer.

A reveal is smaller:

```ts
export function reveal(node: HTMLElement): { destroy(): void } {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    node.classList.add("is-in");
    return { destroy() {} };
  }
  const io = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    node.classList.add("is-in");
    io.disconnect();
  }, { rootMargin: "0px 0px -10% 0px" });
  io.observe(node);
  return { destroy: () => io.disconnect() };
}
```

Svelte wraps it as `use:reveal`. The CSS does not change. That is the portability rule: behaviours are adapters, tokens and primitives are the system.

## Pitfalls

- **Copying the surface.** Two ports, a CLI and 240 components are a distribution strategy. Copy the contract, the proof and the state discipline instead.
- **Overshooting springs.** An underdamped spring crosses 1. This system does not. Reject the curve and retune the damping.
- **`transition: all`.** It animates layout and properties nobody chose. List the properties.
- **Animating layout.** Width, height, top and left are expensive and hard to interrupt. Use transform, opacity and grid rows.
- **Hover on touch.** A sticky hover is a bug. Gate it with a hover media query.
- **Removing focus.** The outline is the only focus signal in a monochrome system. Never remove it.
- **Looping motion.** A pulse, shimmer or spinner is ambient motion. Use a static status or a determinate fill.
- **Reduced motion as an afterthought.** The final state must be the default. Add the final-state block when the animation is added.
- **Token drift.** A spec and tokens that disagree are two systems. The 2026-12-10 reconciliation is the model: fix the spec in the same change, and record the superseded values in the changelog.
- **Building distribution early.** A CLI, a registry and a second port are not design work. They are products. Wait for consumers.
- **Naming colour in a component.** A component that says `black` or `white` cannot be themed, printed or audited. It says `--ink`.
- **Testing motion by eye only.** Use the lab at 1× and 4×, with reduced motion, and freeze a frame.
- **Stagger everywhere.** Stagger is for one group arriving in reading order. It is not a page-load effect.
- **Animating the plate.** Reading is still. The reader is already doing the work.

## The checklist

Use this before calling the motion layer done.

- [ ] Every duration is a token; no raw milliseconds in a component.
- [ ] Every duration is wrapped in `calc()` with `--motion-scale`.
- [ ] The house curve is one value, and the spec names the same value.
- [ ] Springs are critically damped; the sample never exceeds 1.
- [ ] No component uses `transition: all`.
- [ ] No transition animates width, height, top or left.
- [ ] Every control has a visible `:focus-visible` outline at 2 px and 2 px offset.
- [ ] Hover rules sit behind `(hover: hover) and (pointer: fine)`.
- [ ] Press moves 1 px; nothing scales.
- [ ] The popover enters from its trigger edge and returns focus on close.
- [ ] The disclosure uses `aria-expanded` and grid rows.
- [ ] The drawer has no transition while dragging and settles without overshoot.
- [ ] Reveal runs once, is visible by default, and respects reduced motion.
- [ ] The chart draws once, in plot order, after the axes.
- [ ] Busy, empty, error and success are achromatic and announced.
- [ ] The reduced-motion block sets final states, not hidden states.
- [ ] The motion lab covers every pattern and a 4× mode.
- [ ] The token contract test passes.
- [ ] `build-stamp.json` carries the token hash.
- [ ] `DESIGN.md` and the code agree.
- [ ] The changelog has a line for every changed token.
- [ ] Deprecated names are emptied, not deleted.

## See also

- [Accessibility checklist](a11y-checklist.md) — the non-negotiables and the keyboard walk.
- [Tailwind v4 + daisyUI 5 + baby-ui coexistence](tailwind4-daisyui-babyui-coexistence.md) — the precedence rules if the portability target adopts Tailwind.
- [Svelte 5 runes patterns](svelte5-runes-patterns.md) — the Svelte side of the same typed contracts.
- [SvelteKit + Cloudflare Pages pnpm scripts](sveltekit-cloudflare-pnpm-scripts.md) — the build and preview runbook for that stack.

