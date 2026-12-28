---
name: lunar-motion
description: "Implement or review interruptible Lunar animations, springs, gesture handoff and shared-element transitions."
---
# lunar-motion
Draft 0.1 — Lunar, 2026-12-22.

## Workflow
Read audit stages 2 and 4. Separate authoritative state, target and presentation. Retarget from current position and velocity; use native animation primitives when appropriate. Keep direct manipulation anchored to grab offset. Bound momentum projection and handle zero distance. Use simple interpolation for opacity/color. Respect reduced/off motion. Test reversals at 25/50/75%, repeated retargeting, irregular frame intervals, resize and cancellation. Never restart audio due to view transitions.

## Shared safeguards
Resolve references from the parent lunar-flow directory: interaction-motion-audit.md and design-system.md. Read only relevant sections. Preserve user-approved scope and existing architecture. No automatic network access, installations, telemetry, external uploads or destructive operations. Distinguish source recommendations, provisional Lunar targets and measured evidence. Report changes, tests and limitations. This staged file is not proof of active Codex discovery.
