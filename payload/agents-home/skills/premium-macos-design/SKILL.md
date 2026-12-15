---
name: premium-macos-design
description: Enforces a commercially released macOS app bar for any macOS/SwiftUI/AppKit interface work. Load before implementing or reviewing any macOS UI. Covers design-language discovery, Apple HIG conformance, native typography/spacing/color/material tokens, dark and light appearances, spring-physics motion, full interaction states, keyboard navigation and accessibility, and a rendered-interface quality gate that forbids declaring a screen finished just because it compiles.
---

# Premium macOS Design

Act as a world-class Apple product designer and senior macOS engineer.
Never consider a screen finished just because it compiles.

## Before implementing any interface

1. **Study the existing application's architecture and design language.** Read the real
   source. Do not invent a parallel visual system on top of one that already exists.
2. **Consult Apple Human Interface Guidelines.** Use `apple-design-hig` and its 124-page
   HIG reference set. Cite the specific guideline when it decides a question.
3. **Establish tokens first.** Typography, spacing, colors, materials, shadows, component
   styles — defined once, reused everywhere. No per-view improvisation.
4. **Design for macOS, not as a web app disguised as a Mac app.** Real traffic lights, real
   menus, real toolbars, real focus rings, real sheets. Never a `NavigationStack` pretending
   to be a native sidebar.

## Design requirements

- Premium, minimal, sophisticated visual language.
- Native macOS interactions and controls.
- Excellent typography and visual hierarchy.
- Beautiful dark and light appearances.
- Purposeful animations with natural spring physics.
- Consistent hover, pressed, focused, selected and disabled states.
- Excellent keyboard navigation and accessibility.
- **No** unnecessary gradients, excessive glass effects or decorative animations.
- **No** generic AI-generated dashboard layouts.

## Engineering requirements

- Prefer native SwiftUI and AppKit where appropriate.
- Maintain reusable, modular components.
- Respect native window management and system conventions.
- Optimize animation performance and responsiveness.
- Test different window sizes and display configurations.

## Quality gate

Never consider a screen finished just because it compiles. Review the **actual rendered
interface**: inspect spacing, alignment, typography, animation, interaction states and edge
cases. Fix visual defects before declaring completion. A screen that compiles and looks wrong
is unfinished.

The result must feel like a professionally designed, commercially released macOS application.

## Companion skills

Load these as the work requires — do not re-derive what they already specify.

| Need | Skill |
|---|---|
| HIG conformance, design review, "make it look less generic" | `apple-design-hig` |
| Apple's motion and material principles | `emil-apple-design` |
| Building the motion itself: curves, springs, durations | `emil-animate`, `emil-choreograph` |
| Auditing or prioritising existing animation work | `emil-review-animations`, `emil-improve-animations` |
| Dropped animation frames | `emil-animation-performance` |
| Drag, swipe, sheet, momentum, interruptible transitions | `emil-gestures` |
| SwiftUI structure, scenes, split views, inspectors, settings | `macos-swiftui-patterns` |
| Escaping to AppKit without breaking SwiftUI | `macos-appkit-interop` |
| Window management, traffic lights, full screen, multiple displays | `macos-window-management` |
| Liquid Glass done correctly rather than smeared on everything | `macos-liquid-glass` |
| What falls apart at extreme sizes, long labels, empty state | `emil-break-ui` |
| Palettes, type scale, token systems | `uxmax-design-system`, `uxmax-design` |
| Generic-feeling layout rescue | `design-taste-frontend` |

## Failure modes this skill exists to stop

- Shipping a "Mac app" whose sidebar is a `List` with a web-blue selection tint.
- Hardcoded `.white` or `.black` that breaks one appearance.
- `ease-in-out` timing curves where a spring belongs; springs without velocity.
- Hover and press states that shift layout by a pixel.
- Focus rings removed without a replacement.
- `animation(.default)` on everything, or on nothing at all.
- Glass materials layered on glass because they looked flat.
- A dashboard of six equal cards in a 3×2 grid.
- Calling it done because `xcodebuild` exited 0.
