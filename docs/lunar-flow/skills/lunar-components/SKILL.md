---
name: lunar-components
description: "Implement or review Lunar buttons, hit targets, gestures, controls and interaction states."
---
# lunar-components
Draft 0.1 — Lunar, 2026-12-22.

## Workflow
Read audit stage 3 and relevant stage 7 mechanics. Separate hit region, highlight mask, focus and visual geometry. Feedback on down, ordinary commit on valid release. Cancel on scroll ownership, pointer cancellation and focus loss. Preserve keyboard and native gesture behavior. Prevent duplicate activation and modal click-through. For seek controls separate preview and acknowledged engine position; reject stale events. Test all interaction states and competing gestures.

## Shared safeguards
Resolve references from the parent lunar-flow directory: interaction-motion-audit.md and design-system.md. Read only relevant sections. Preserve user-approved scope and existing architecture. No automatic network access, installations, telemetry, external uploads or destructive operations. Distinguish source recommendations, provisional Lunar targets and measured evidence. Report changes, tests and limitations. This staged file is not proof of active Codex discovery.
