---
name: "Midnight Current (Neon)"
description: "Sophisticated dark-mode enterprise SaaS design system for VidyaPravah, pairing deep obsidian surfaces with restrained neon magenta, electric cyan, and semantic status accents."
---

## Overview

Midnight Current (Neon) is the official visual identity for **VidyaPravah** ("One Campus. Every Workflow. One Connected Ecosystem."). Designed for a multi-role enterprise campus management and career-readiness platform, it balances high-density operational clarity with a futuristic, restrained dark-mode aesthetic.

- **Audience:** Students, faculty, hostel wardens, security guards, administrative staff, and placement officers.
- **Style:** Corporate / Modern Dark Enterprise SaaS with restrained neon accents, flat dark surfaces, crisp 1px structural borders, and zero decorative clutter.
- **Constraints:** Never revert to a light-mode surface. Keep card backgrounds flat and dark (`#11111F`). Never apply glow to every card, icon, or text element—reserve soft colored glows strictly for primary buttons, active navigation/tabs, and keyboard focus rings. Never use neon colors for small paragraphs or long body text. Every status indicator must pair color with readable text.

## Colors

The palette is anchored on deep obsidian (`#07070F`) and dark slate-indigo (`#11111F`) surfaces, separated by crisp `#2A2A4A` borders. Neon accents carry functional meaning rather than decoration:

- **Primary (`#FF2E97`):** Neon magenta for primary action buttons, active sidebar navigation, and selected tabs.
- **Secondary (`#00E5FF`):** Electric cyan for links, data highlights, secondary actions, and informational accents.
- **Success (`#39FF14`):** Neon green for present attendance, approved gate passes, successful operations, and free courses.
- **Warning (`#FFE600`):** Neon yellow for pending states, SLA warnings, and partner/sponsored labels.
- **Danger (`#E11D48`):** Crimson red for rejected requests, overdue SLA tasks, and errors.
- **Glow Accent (`#B026FF`):** Violet used sparingly for keyboard focus rings and subtle hover accents.

```yaml
colors:
  background: "#07070F"
  on-background: "#F5F3FF"
  surface: "#11111F"
  on-surface: "#F5F3FF"
  surface-elevated: "#18182D"
  on-surface-elevated: "#F5F3FF"
  surface-muted: "#0C0C18"
  on-surface-muted: "#9CA3C7"
  border: "#2A2A4A"
  outline: "#2A2A4A"
  text-muted: "#9CA3C7"
  primary: "#FF2E97"
  on-primary: "#07070F"
  primary-container: "#3B0D27"
  on-primary-container: "#FFD6E8"
  secondary: "#00E5FF"
  on-secondary: "#07070F"
  secondary-container: "#08303B"
  on-secondary-container: "#CCF9FF"
  success: "#39FF14"
  on-success: "#07070F"
  success-container: "#0E3308"
  on-success-container: "#D4FFCC"
  warning: "#FFE600"
  on-warning: "#07070F"
  warning-container: "#332E05"
  on-warning-container: "#FFF9CC"
  danger: "#E11D48"
  on-danger: "#FFFFFF"
  danger-container: "#3B0816"
  on-danger-container: "#FFD6E0"
  glow-accent: "#B026FF"
  on-glow-accent: "#FFFFFF"
```

## Typography

**Inter** serves as the unified sans-serif family for both dashboard titles and body copy, paired with **JetBrains Mono** for roll numbers, registration IDs, timestamps, and verification codes. Typography emphasizes scannable hierarchy, medium-weight section headings, and `tabular-nums` on all metrics and tables.

```yaml
typography:
  display-lg:
    fontFamily: "Inter"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.75px
  display-lg-mobile:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Inter"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 32px
    letterSpacing: -0.4px
  headline-md:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.2px
  headline-sm:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Inter"
    fontSize: 11px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.4px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "JetBrains Mono"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

The authenticated application shell uses a fixed `260px` collapsible left sidebar on desktop paired with a fluid main content area (`max-w-[1440px]`) and a sticky `64px` top header. On mobile viewports (`< 768px`), the sidebar collapses into a slide-over drawer, multi-column KPI grids stack vertically, and data tables scroll horizontally or convert to compact cards. Spacing adheres strictly to a `4px`/`8px` base grid.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 32px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is achieved through **Tonal Layers and Low-Contrast Outlines** rather than heavy drop shadows. The base canvas sits at `#07070F`, cards and panels sit at `#11111F` with `1px solid #2A2A4A` borders, and interactive hover surfaces step subtly to `#18182D`. Soft neon glow shadows (`0 0 18px rgba(255, 46, 151, 0.28)` for primary CTAs and `0 0 0 2px rgba(176, 38, 255, 0.45)` for keyboard focus rings) are restricted strictly to interactive focus and primary action emphasis.

## Shapes

Structured, enterprise-grade geometry with restrained corner radii. Cards, modals, and panels use `12px` (`md`), inputs and buttons use `8px` (`DEFAULT`), and status badges use `9999px` (`full`) or `6px` (`sm`) depending on density.

```yaml
rounded:
  sm: 6px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

Interactions are crisp, immediate, and functional. Hover and focus transitions resolve within `150ms`, while drawers and modal overlays enter over `220ms` with a decelerating curve. Motion honors `prefers-reduced-motion` and animates only `transform`, `opacity`, and color/border properties.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.4, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone:** Direct, operational, and trustworthy. Avoid marketing fluff, exclamation marks, or playful slang.
- **Capitalisation:** Sentence case for headings, labels, and table headers; title case only for proper nouns (e.g., VidyaPravah, Hosteler, Day Scholar).
- **Action Labels:** Use specific verb-object phrases (`Submit Complaint`, `Apply for Gate Pass`, `Verify QR Pass`, `Export Attendance CSV`).
- **Status Copy:** Always pair a semantic indicator with an explicit text label (`Present`, `Pending Approval`, `SLA Overdue`, `Approved`).
- **Numbers & Dates:** Use `tabular-nums` for all percentages, scores, IDs, and timestamps (e.g., `88.4%`, `14:30 IST`, `12 Dec 2026`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
