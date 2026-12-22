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
