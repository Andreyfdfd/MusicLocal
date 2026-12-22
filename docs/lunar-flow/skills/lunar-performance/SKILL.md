---
name: lunar-performance
description: "Profile and optimize Lunar UI responsiveness, rendering, resource use and audio continuity."
---
# lunar-performance
Draft 0.1 — Lunar, 2026-12-22.

## Workflow
Read audit stage 6. Baseline before changes; use release-like builds and comparable devices/scenarios. Keep IO and decoding off UI thread, virtualize lists, bound caches, cancel stale work. Stop hidden decorative rendering. Prioritize input/audio over effects. Report frame timing percentiles, misses, latency proxy, resource use and audio regressions; mark unavailable metrics N/A. Proposed budgets are not measured results. Do not install profilers without approval.

## Shared safeguards
Resolve references from the parent lunar-flow directory: interaction-motion-audit.md and design-system.md. Read only relevant sections. Preserve user-approved scope and existing architecture. No automatic network access, installations, telemetry, external uploads or destructive operations. Distinguish source recommendations, provisional Lunar targets and measured evidence. Report changes, tests and limitations. This staged file is not proof of active Codex discovery.
