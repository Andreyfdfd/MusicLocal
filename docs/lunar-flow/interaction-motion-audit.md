# Lunar interaction and motion — research baseline 0.1
Date: 2026-12-22. Status: research / proposed acceptance criteria, not implementation approval.

## Scope and ownership
This document supplements design-system.md and ../Lunar-ColorOS17-Design-Reference.md; it does not replace brand tokens or existing approved motion durations. Music Local is the pilot. Later extract validated cross-platform rules into shared Lunar skills. No Apple assets or third-party skill text are imported.

## Primary sources
- Apple WWDC18 Designing Fluid Interfaces: https://developer.apple.com/videos/play/wwdc2018/803/
- Apple WWDC24 Enhance your UI animations and transitions: https://developer.apple.com/videos/play/wwdc2024/10145/
- HIG Motion: https://developer.apple.com/design/human-interface-guidelines/motion
- UIKit fluid transitions: https://developer.apple.com/documentation/uikit/enhancing-your-app-with-fluid-transitions
- Responsiveness: https://developer.apple.com/documentation/xcode/understanding-user-interface-responsiveness/
- Accessibility: https://developer.apple.com/design/human-interface-guidelines/accessibility

## Findings and Lunar adaptation
1. Input feedback and action commitment are separate. Highlight on pointer down; commit ordinary buttons on valid release. Cancel on drag outside, restore on reentry, handle pointer cancel and focus loss. Keyboard activation remains native. No duplicate commands.
2. Interactive transitions must accept a new target before settling. Retarget from current presentation position and velocity, not previous endpoint. A reverse gesture must not jump or wait. Separate visual transition state from authoritative application state.
3. Direct manipulation: use continuous gesture displacement and velocity; choose target using distance and velocity at release, with bounded projection. Resolve scroll/tap/drag conflicts explicitly; avoid delaying initial feedback while waiting for recognition. Preserve native scrolling and accessibility.
4. Spring model: x'' + 2*zeta*omega*x' + omega^2*(x-target)=0. Use critical damping as initial candidate for ordinary transitions, modest underdamping only when meaningful. Preserve velocity on retarget. Apple illustrates different damping for tap versus swipe; do not treat its example as universal token values. Prefer platform-native animation engines; if custom integration is necessary use stable time-based integration, bounded steps and settling thresholds.
5. Spatial continuity: album artwork expands from its visible source, returns toward it, handles missing/offscreen source with fade fallback. Keep geometry, clipping, focus and hit testing synchronized. Navigation remains usable during motion.
6. Purposeful motion: frequent actions should be brief and subtle. Decorative wave is independent of list updates and audio engine. Stop decorative rendering when hidden/minimized. Respect reduced motion and disabled motion; no essential information conveyed solely by movement.
7. Hit targets: visual highlight follows rounded shape; interactive target may be larger than visual shape for accessibility but must not overlap adjacent controls. Do not remove keyboard focus outlines to hide rectangular pointer highlights.
8. Asynchronous actions: acknowledge immediately, show pending/error/success accurately; never block UI thread with indexing or IO. Cancel stale transitions and prevent stale callbacks from committing obsolete state.

## Existing Lunar Flow document comparison
Already documented: design_tokens.json as numerical source, 200 ms navigation marker, 230 ms page/artwork transitions, 880 ms decorative impulse, three motion modes, visible-only Windows wave timer. Preserve these as baseline. Missing explicit contracts in the design document: interruption, velocity continuity, gesture arbitration, hit-test synchronization, measurable latency and regression tests. This is a documentation gap, not proof of an implementation defect.

## Proposed acceptance targets (Lunar, not Apple mandates)
- Input-to-first-visible-feedback p95 <= 50 ms on reference hardware, aim for next available frame. Measure end-to-end where possible; distinguish event-to-render from display latency.
- At 60 Hz frame budget 16.67 ms; at 120 Hz 8.33 ms. Report frame-time distribution and missed frames, not average FPS alone. Measure actual display refresh rate.
- Initial tuning ranges: press feedback 70–120 ms, small state transitions 120–200 ms, navigation 180–300 ms; existing 200/230 ms values remain baseline. Spring settling is not a fixed-duration guarantee.
- Reversal tests at 25/50/75% of transition, rapid repeated input, pointer leave/reenter/cancel, scroll competing with tap, resize/rotation, keyboard navigation, reduced/off motion, background/restore, slow IO, audio playback during UI stress.
- Pass only with no visible jump, stale callback, duplicate action, blocked navigation or audio interruption. Record before/after video, frame timing, device, build and test results. No claim of pass without evidence.

## Platform strategy
Windows: inspect actual toolkit before choosing animation API; avoid full-list redraw and UI-thread IO. Android Compose: evaluate Animatable/spring, gesture cancellation, nested scroll and system motion settings. Web: prefer transform/opacity for simple transitions, use retargetable motion for direct manipulation, pointer capture/cancel and prefers-reduced-motion. Do not prohibit CSS transitions categorically; select according to interaction requirements.

## Future own skills
lunar-motion: state/gesture/physics rules and tests.
lunar-components: accessible interaction contracts.
lunar-ui-audit: evidence-first review, severity and regression matrix.
lunar-design: brand tokens and platform adaptation.
Skills should reference this research and platform-specific implementation docs, load selectively, contain no network/install commands by default. Review licenses and provenance before importing any external material. No skill installed yet.

## Next research
Read full WWDC transcripts and third-party skill repositories, compare claims against primary sources, inspect actual Music Local implementation and measure baseline. Then approve numerical tokens and prototype on player expansion, seek bar, navigation and buttons. Only after acceptance extract shared skills.


## Stage 2 — spring physics (2026-12-22)
Primary transcripts inspected: WWDC18 Designing Fluid Interfaces and WWDC23 Animate with springs (https://developer.apple.com/videos/play/wwdc2023/10158/). Apple emphasizes continuity of position and velocity, interruption and natural settling. Its duration/bounce controls are a design abstraction, not a universal mapping to other frameworks.

### Mathematical contract
m*x'' + c*x' + k*(x-target)=0; omega=sqrt(k/m), zeta=c/(2*sqrt(k*m)). Positive mass and stiffness, nonnegative damping. For critical damping and constant target, y=x-target, y(t)=(y0+(v0+omega*y0)*t)*exp(-omega*t). Velocity is the derivative. This analytic solution is frame-rate independent for a constant target. Retarget by sampling current x and v, then resetting target and time. Underdamped springs may overshoot; critical damping does not guarantee no crossing for arbitrary initial velocity. Clamp bounded properties such as opacity separately. Never silently reuse Apple bounce values as damping ratios.

### Proposed motion profiles
- Press: immediate state feedback, short ease-out, no decorative bounce.
- Toggle / navigation: critically damped spring candidate, preserve current velocity on reversal.
- Drag release / player expansion: initial velocity from recent timestamped pointer samples; bounded velocity projection selects destination; spring settles to target.
- Opacity and color: simple bounded interpolation, no overshoot.
- Decorative wave: existing independent 880 ms effect; do not attach to interaction physics.
- Reduced motion: replace spatial travel with immediate state or short fade according to user settings.

### Engineering and verification
Use native framework springs when they satisfy continuity requirements. For custom springs prefer analytic solution or bounded substeps; never integrate an entire suspend/resume interval as a single step. Stop when both position and velocity are below documented tolerances, snap only within tolerance. Candidate normalized thresholds: position 0.001 of travel and velocity 0.01 travel units/s; tune per property. Test 30/60/90/120/144 Hz and irregular frame intervals, zero and nonzero initial velocity, reversal at 25/50/75%, repeated retargeting, long frame gaps, zero distance, resize, reduced motion. Assert finite values, continuity at retarget, eventual convergence, no duplicate action, no lingering animation timer. Compare real rendered motion and frame timing; mathematical correctness alone is insufficient.

Status: source-based design research, no implementation or runtime tests. Next: gesture arbitration, hit targets and cancellation.


## Stage 3 — input, gesture arbitration and hit testing (2026-12-22)
Verified primary sources: Apple HIG Gestures (https://developer.apple.com/design/human-interface-guidelines/gestures.md, updated 2026-10-28), Buttons (https://developer.apple.com/design/human-interface-guidelines/buttons.md), WWDC18 Designing Fluid Interfaces (https://developer.apple.com/videos/play/wwdc2018/803/). Apple recommends responsive predictable gestures, alternative inputs, custom press states, and generally 44x44 pt hit regions (60x60 pt visionOS). WWDC demonstrates acceleration-based pause recognition and compliant boundaries; these are examples, not mandatory algorithms.

### Lunar interaction contract
Separate visible geometry, hit region, highlight mask and keyboard focus. Enlarged hit regions must not overlap competing controls; clip pointer highlight to intended shape but preserve accessible focus. Proposed platform targets: Android 48dp, desktop mouse 32–40 logical px, desktop touch 44 logical px, mobile web 44 CSS px. Validate against native accessibility and actual layout; these are Lunar proposals, not Apple mandates.
States: idle, hover, pressed, focused, disabled, pending, selected; focus and selection can coexist with other states. Immediate feedback on down, ordinary activation on valid release; native keyboard/assistive activation supported without duplicate handlers. Pointer leave may disarm; reentry may rearm only before cancellation. Cancel on scroll ownership, pointercancel, capture loss, window deactivation or disposal. Destructive actions use explicit confirmation or undo where appropriate.
Gesture ownership: pending -> tap/drag/scroll/long press -> committed or canceled. Use native touch slop and recognizers where possible; avoid hardcoded cross-platform thresholds. Direction and velocity resolve ambiguity; acceleration is optional, filtered and validated, not a required classifier. Do not steal system edge gestures. Provide buttons for important gesture-only shortcuts. Preserve native scrolling; optional bounded rubberband only for custom surfaces. No global pointer suppression.
During animated transitions hit testing must follow presentation geometry, not stale destination bounds. Retarget from current position and velocity. Modal layers prevent click-through, restore focus on close. Decorative canvases are input-transparent except explicit interaction regions.

### Music Local pilot
Seek bar: local preview follows pointer; separate preview, requested seek and acknowledged engine position. Coalesce expensive seek operations, commit final position on release, discard stale acknowledgments using generation IDs, reset on track change. Cancel restores authoritative position unless a documented live-seek policy applies. Preserve keyboard seek and accessible value. Never block audio thread.
Track cards: scrolling cancels tap; context menu and favorite controls must not bubble into playback. Play/pause rapid input follows latest valid intent; destructive commands must not repeat accidentally. Wave rendering independent of input and audio state.

### Regression matrix
Test press/release, leave/reenter, scroll starting on track, diagonal drag, long press, second pointer, pointercancel, lost capture, window blur, rapid toggles, keyboard activation, disabled and pending states, animated hit targets, modal click-through, system back, resize/rotation, screen reader and reduced motion. For seek: stale engine events, track change mid-drag, rapid seeks, cancellation, audio continuity. Measure event-to-first-render and frame timing; target p95 <=50ms remains provisional. Record device/build and actual evidence. No runtime tests performed in this research stage.


## Stage 4 — spatial continuity and navigation (2026-12-22)
Verified source: WWDC24 Enhance your UI animations and transitions, transcript https://developer.apple.com/videos/play/wwdc2024/10145/ (zoom transitions, lifecycle, gesture-driven animation). Apple demonstrates interactive zoom from a source cell, stable model identifiers rather than recycled view references, resolving the current source on return, and minimizing transient transition state. UIKit interrupted push completes its logical lifecycle before pop; this is platform-specific, not a universal Lunar requirement.

### Lunar transition contract
Choose shared-element zoom for meaningful source/detail relationships, directional navigation for hierarchy, short fade for unrelated content or missing source. Do not morph every control. Preserve stable semantic identity (track/album ID), aspect ratio and crop policy; interpolate bounds, clipping, radius and opacity independently as needed. Resolve source and destination in a common coordinate space including scroll, DPI, safe areas and window resize. Animate a temporary presentation layer if needed, hide duplicate visual copies without duplicating accessibility nodes. Keep actual hit regions aligned with presentation geometry; decorative proxies must not intercept input. Use a single logical navigation owner and separate transient presentation state. Accept new valid intents during transitions; sample current position/velocity and retarget, cancel stale completion callbacks via generation ID. Restore focus, scroll and selection on return. Do not rely on animation completion for audio, persistence or business logic. Clean up temporary layers on cancel, dispose, background and reduced-motion changes.

### Music Local pilot
Mini-player to listening view: preserve track identity, artwork aspect, playback state and seek position. Existing 230ms duration is baseline, not a requirement for gesture-driven settling. Track change during transition updates artwork without returning to previous track; resolve current source on close, use fade if absent/offscreen. Keep text readable; crossfade text rather than stretching glyphs. Navigation marker follows current route, not stale animation callback. Modal sheet owns input while visible; no click-through. Preserve reduced/off modes. Windows toolkit to be verified; Compose shared transitions and Web View Transitions/FLIP are candidates, not mandated dependencies. Use native APIs where suitable; fallback to simple transition when unsupported.

### Acceptance matrix
Open/close at 25/50/75% progress; repeated reverse; drag cancel; change track mid-transition; source removed/recycled/offscreen; resize/DPI/rotation; keyboard back and focus restoration; reduced motion; slow artwork load; background/resume; simultaneous audio playback. Check no jumps at retarget, duplicated artwork, stale navigation, invisible input blockers, stretched text or audio interruption. Record frame timing and before/after video. Proposed geometry tolerance at endpoints <=1 logical pixel where layout allows; no hardcoded absolute screen coordinates. No runtime tests performed. Next: materials, blur and layering.


### Stage 4 supplementary transition taxonomy and acceptance details
Primary source inspected: WWDC24 Enhance your UI animations and transitions, https://developer.apple.com/videos/play/wwdc2024/10145/ (sections 1:34–8:10 and 11:20 onward). Apple demonstrates interactive zoom, stable model identifiers for reusable source cells, current destination context on return, minimal temporary state and continuous velocity. UIKit's specific lifecycle callback sequence is platform-specific and must not be copied as a universal state machine.

### Lunar transition contract (proposed)
Types: Shared Element, Morph, Slide, Crossfade, Expand/Collapse, Instant. Choose based on semantic relationship, not decoration. Preserve stable item identity; resolve source and destination geometry in a common coordinate space at transition start and after layout changes. Animate position, size, corner radius, clipping and opacity coherently. Preserve artwork aspect ratio; crossfade incompatible crops or content. Avoid double-rendered artwork, stretched text and stale hit regions.
Separate authoritative navigation/application state, intended destination, presentation geometry and temporary animation resources. Allow valid navigation during transition; sample current position/velocity when retargeting. Use generation IDs to reject stale completion callbacks. Release snapshots, listeners, timers and temporary layers on completion, cancellation or disposal. Maintain focus and accessibility semantics; transition overlays must not duplicate accessible controls or permit click-through. Restore scroll and selection on return where valid.
Resolve shared source by stable item ID, not recycled view pointer. If source is missing, filtered, deleted or offscreen, use a short fade or platform-native fallback; never animate to stale coordinates. Recalculate or safely settle on resize, DPI change, rotation or layout invalidation. Respect reduced motion and disabled motion. Existing 230 ms transition token remains baseline, not a mandatory spring settling duration.

### Music Local pilot
Mini-player to listening screen: shared artwork, synchronized geometry and controls, uninterrupted playback and seek state; reverse mid-transition. Track change during expansion: update artwork identity safely, use crossfade when necessary. Lyrics panel and Atmosphere: preserve primary controls and readable layout, avoid sudden reflow. Album navigation: stable album IDs and scroll restoration. Decorative wave remains independent of navigation and audio lifecycle. Do not instantiate or restart audio engine as a side effect of view mounting.
Platform options to evaluate after toolkit inspection: native Windows composition/animation facilities; Compose shared transitions and Animatable; Web View Transition API or FLIP/overlay approach with fallback. Native API support and interruption behavior must be tested, not assumed.

### Acceptance matrix
Open/close normally; reverse at 25/50/75%; rapid repeated open/back; drag then cancel; change track mid-transition; source recycled/deleted/filtered/offscreen; resize/DPI/rotation; missing artwork; keyboard and screen reader; reduced/off motion; background/restore; slow asset loading. Assert stable identity, no geometry jump, no duplicate controls, correct final navigation/focus, no stale callbacks or leaked resources, uninterrupted audio. Capture before/after video and frame timing on actual hardware. No runtime tests or application source modifications in this stage.
Next: materials, blur and layering.


## Stage 5 — materials, transparency and depth (2026-12-22)
Primary sources reviewed: Apple HIG Materials https://developer.apple.com/design/human-interface-guidelines/materials ; WWDC25 Meet Liquid Glass https://developer.apple.com/videos/play/wwdc2025/219/ ; Get to know the new design system https://developer.apple.com/videos/play/wwdc2025/356/ .
Apple separates functional controls/navigation from content, discourages stacked glass, adapts tint/shadow/contrast to background, uses optical lensing and geometry-aware highlights, and provides reduced transparency, increased contrast and reduced motion adaptations. Clear material is intended for limited media-rich contexts with appropriate dimming. These are design principles, not disclosure of Apple's proprietary renderer.

### Proposed Lunar semantic materials
Solid: library, dense text, ordinary content. Frost: menus and side panels. Glass: selected floating navigation/control surfaces. Ambient: listening backgrounds, nonessential decoration. Focus: modal/task surfaces with appropriate scrim. Preserve existing Lunar palette and design_tokens.json; no new numeric tokens approved yet. Avoid glass-on-glass and blur on every list row. Apply material to surface, not separately to every child. Use coherent nested radii, restrained borders, consistent elevation and localized scroll-edge separation only where controls overlap content.
Adaptive contrast: evaluate composited background, use stable bounded tint/scrim and hysteresis rather than flickering foreground. Candidate WCAG AA contrast targets for web: 4.5:1 normal text, 3:1 large text and relevant non-text controls; use analogous checks for native apps. Test actual composite under bright/dark/busy artwork, not nominal token values. Do not rely on color alone. Keep accessibility focus visible.
Implementation candidates: native compositor/backdrop where available, bounded cached/downsampled blur for custom rendering, optional subtle refraction only after profiling. No full-screen capture per frame or nested blur by default. Invalidate cache on relevant content/geometry changes. Do not blur foreground labels. Keep input hit testing independent of visual effects.
Quality tiers: full (adaptive effects), light (limited blur/static shadows), minimal (opaque surfaces). Respect OS accessibility and user settings; fallback must preserve semantics and contrast. Avoid rapid quality oscillation; do not infer performance from GPU model alone. Measure actual render costs in stage 6.
Music Local pilot: solid library, glass mini-player candidate, frost menus, ambient listening background, focus dialogs. Preserve artwork and Lunar yellow accent. Keep audio and list virtualization independent. No requirement to reproduce Apple optical appearance.
Acceptance: bright/dark/high-frequency artwork, scrolling under controls, rapid track changes, resize/DPI/rotation, modal layering, reduced transparency/motion, high contrast, unsupported GPU effects, low performance, keyboard focus. Check contrast, no flicker, no invisible controls, no clipping artifacts, no leaked render resources, no audio interruption. Record frame timing and before/after evidence. No runtime tests or implementation changes yet.
Next: performance and optimization, then third-party skill audit and own skill design.


## Stage 6 — performance and optimization (2026-12-22)
Verified Apple sources: https://developer.apple.com/documentation/xcode/improving-app-responsiveness ; https://developer.apple.com/documentation/xcode/understanding-user-interface-responsiveness/ ; https://developer.apple.com/documentation/xcode/understanding-hitches-in-your-app ; https://developer.apple.com/videos/play/tech-talks/10855/ .
Apple distinguishes discrete response delays (hangs) from missed animation deadlines (hitches). Main-thread continuous interaction work around 5ms or less is a useful guideline, not an end-to-end guarantee. Stable lower refresh is preferable to unstable higher refresh. Older Tech Talk recommends under 5ms/s hitch ratio, investigate 5–10, urgently investigate above 10; current Xcode Organizer guidance differs (good <=10, warning <=25, critical <=50, above 50 immediate attention). Lunar proposes stricter older thresholds for controlled interaction benchmarks, not a claim of current Apple universal requirements.

### Budgets and measurement
Frame intervals: 60Hz 16.67ms, 90Hz 11.11ms, 120Hz 8.33ms, 144Hz 6.94ms, 165Hz 6.06ms. These are presentation intervals, not guaranteed app CPU budgets. Measure actual refresh and variable refresh behavior. Proposed input-to-visible feedback p95 <=50ms; distinguish event-to-render proxy from physical input-to-photon. Continuous UI CPU work target <=5ms where feasible; report p50/p95/p99/max, deadline misses and hitch duration per active animation second. Do not equate FPS or long-task count with hitch ratio. Use native frame timeline where possible, explicitly label approximation and denominator otherwise. Record CPU/GPU utilization, memory, allocations, idle wakeups, energy/thermal conditions, audio underruns. No universal RAM or wattage targets until baseline.

### Architecture and degradation
Separate input, motion, rendering, background IO and audio responsibilities; not necessarily five threads. Keep disk scans, artwork decoding and database work off UI thread with bounded concurrency, cancellation and backpressure. Batch incremental list updates, virtualize large lists, bound image caches by bytes, cancel stale loads, preserve stable keys. Invalidate only changed regions/components; avoid full-list rebuild on audio position tick. Audio callback must not wait on UI or blocking IO; use existing engine-safe communication. Stop decorative rendering when hidden, minimized or disposed, retain necessary playback and system media controls. Prefer native compositor transforms/opacity where appropriate, avoid unbounded layers and nested blur. Reduce decorative particles, blur resolution, ambient refresh and lighting complexity before essential interaction quality. Use hysteresis and sustained measurements to avoid oscillation; respect reduced motion and power settings. Do not force high refresh or disable OS power management.

### Test protocol
Baseline existing release before modification; compare same device, build mode, library, display refresh, power/thermal state and scenario. Reference Windows PC and Android device plus a weaker device when available. Run release-like builds, warm and cold cases separately, at least five repetitions per scenario, record raw traces and variation. Scenarios: idle 5min, library scroll 60s, repeated navigation and player expansion 30 cycles, seek and track changes, indexing concurrent with playback, bright/busy artwork, resize, background/restore, 30min sustained playback and UI stress. Include low-memory/thermal constraints where safe. Check no audio regressions, stale state, leaks or unnecessary idle animation. Report unsupported metrics as N/A. Proposed hitch target <=5ms/s, investigate 5–10, optimize >10 on active interaction traces. Final acceptance thresholds after baseline and owner review.
Tools to evaluate: Windows WPR/WPA and PresentMon (verify compositor visibility), Android Perfetto FrameTimeline, Macrobenchmark and JankStats, Web DevTools Performance and Long Animation Frames (support varies). Apple Instruments/MetricKit are references, not required on Windows. Do not install profilers or launch Codex without approval.
Status: source research and proposed protocol only; no application profiling or code modifications. Stage 4 duplicate sections remain pending consolidation. Next: third-party Apple skills audit.


## Stage 7 — third-party skill comparison (2026-12-22)
Direct GitHub inspection: emilkowalski/skills (skills/apple-design/SKILL.md, first 12000 characters and tree); BDEfvox/apple-design-skill (apple-design/SKILL.md, first 12000 characters and tree); carlosziegler/apple-hig-skills (README excerpt, complete foundations and inputs SKILL.md, tree). This is a representative static content review, not exhaustive source/security/license audit. No scripts executed or skills installed.

### Findings
Emil: strong web-specific gesture mechanics, grab offset, pointer capture, velocity handoff, momentum projection, compliant boundaries, independent axis springs. Correct overly broad statements: CSS transitions can retarget but do not inherently guarantee velocity continuity; critical damping may cross target with arbitrary initial velocity; spring parameter mappings differ by library; normalize velocity only for APIs requiring it and guard zero distance. Fixed 10px gesture threshold is not a universal rule. Compositor friendliness is not guaranteed by property name. Preserve native scroll and cancellation.
BDEfvox: strong task framing, selective references, state completeness, provenance labels and review workflow. Contains executable Python scripts for HIG/API fetching, audit and contrast, plus shell/evaluation tooling. Do not execute or import without separate review. Apple-specific visual rules, fonts, colors and platform dimensions are not Lunar mandates. Validate version-sensitive claims against primary sources.
Carlos: 21 modular skills, README declares Codex support and 158 HIG topic references. Foundations and inputs explicitly require selective reading, platform adaptation, canceled/repeated input, accessibility and evidence limitations. Good structural reference; not proof of actual Codex discovery or quota savings. Installer invokes npx skills@latest; do not execute mutable remote installer by default.

### Additional engineering candidates
Grab offset: element position = pointer position minus initial local grab offset; account for coordinate transforms. Estimate release velocity from recent timestamped samples, handle stale samples and cancellation. Exponential momentum projection example: displacement = (v/1000)*r/(1-r), where v is units/s and r is per-ms decay factor, 0<r<1. Bound projection to meaningful snap points and validate r; not universal scroll physics. Compliant boundary example f(d)=d*L*a/(L+a*abs(d)), L>0, a>0; bounded signed displacement, optional only for custom surfaces. Use native scrolling when possible. Independent x/y state preserves vector velocity, but synchronize endpoints and constraints where geometry demands it. These are candidate mathematical adaptations, not approved tuning constants.

### Lunar skill requirements
Own concise instructions with name/description metadata, scope, task routing, mandatory invariants, evidence requirements, links to relevant research sections and platform-specific references. Do not duplicate entire audit into every skill. Preserve current project architecture, brand and user-authorized scope. Distinguish source fact, Lunar proposal and measured result. No automatic external network access, package install, telemetry, upload, destructive operations or third-party scripts. Review provenance/license before copying any external content; write original instructions. Pin reviewed revisions if adopting dependencies later. Test explicit and automatic discovery in installed Codex version only with permission; compare token cost and quality on representative tasks. No claim of savings or security certification yet.
Next: consolidate duplicate stage 4, author own modular skill set and index, keep deployment/installation separate.

## Stage 8 — Lunar Skills 0.1
Seven original draft skills are stored under docs/lunar-flow/skills/<name>/SKILL.md. This is a staging location, not automatic Codex installation. Each skill loads relevant sections of this audit and existing design-system.md only as needed. Numerical targets remain provisional. Validate discovery, actual application behavior and token overhead before promotion to a shared ecosystem repository or active agent skill directory. No external scripts or dependencies required. Stage 4 supplementary material retained; no research deleted.
