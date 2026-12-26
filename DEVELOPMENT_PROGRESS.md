# AIRDESK

## Implementation record

1. Initialized the empty workspace. Kept the system Python 3.14 intact. Created a uv-managed Python 3.12 environment, resolved dependencies before installation and checked 48 installed packages. Stored resolved versions in requirements.lock.
2. Added DirectShow and MediaPipe workers, normalized geometry, handedness tracking, calibrated bounds and a Qt skeleton renderer. The MediaPipe wheel includes model assets.
3. Added time-based arbitration and a Windows adapter behind a practice gate. The single-click test exposed movement during double-click resolution. Pinch release now sends one click and Windows handles double-click timing. Pausing releases held input.
4. Integrated seven Qt pages, profiles, guided calibration, tray controls and an optional HUD. Verified native Windows text rendering on the standby dashboard. The offscreen Qt backend alone produced missing glyphs on this host.
5. Removed custom recording, training and model inference. Existing local user data remains untouched.
6. Implemented software 3D projection and translucent mesh picking in Qt with desktop dispatch disarmed. Wrist twist, two-pinch scaling and second-hand V depth control need a person to validate.
7. Measured camera 0 on 100 frames per mode. Balanced 7.49 FPS, Economy 7.48 FPS. No detected hands in either run. Median Economy read 125 ms. Performance target unmet. CPU inference time fell in Economy while capture remained slow. No justification yet for Cython.
8. README includes a real standby image, architecture, mathematical rationale, controls, troubleshooting and test protocol. Both launcher smoke paths exercised all pages. Pytest covers geometry, timing, safety, cleanup, and UI routing using mocks or synthetic data.

## Browser demo

Added Qt WebEngine using matching PySide6 Addons. All 49 dependencies passed compatibility checks. Browser Demo opens a local scroll exercise and supports HTTP(S) navigation. A synthetic V gesture scrolled the real embedded page, verified through Chromium scroll position with mocked OS input. The restricted sandbox prevented Chromium page loading, so this integration test ran outside it.

## Next validation session

Browser Demo now routes gestures to an embedded tab strip, local virtual cursor and Qt WebEngine page. The offline practice page exercises click, drag, context menu, scroll, zoom and media. Windows dispatch stays disabled. Test live gesture aiming and tab switching with real hands and verify individual sites before relying on their support.


With Hand surface off, the reference-style skeleton uses the current frame's tracked joints without additional preview interpolation. Filtering accounts for shared palm translation and coordinated movement of each tip and its preceding joint. Synthetic tests cover joint marker placement, slow coordinated movement and single-joint noise. Real pointing accuracy and occlusion handling still require live calibration and observation.

Scrolling now uses fractional travel and timed increments for browser pixels and desktop wheel units. The offline Chromium test observed intermediate scroll positions and reversal. The hand overlay uses fixed joint connections, rounded contours and bounded display-only interpolation. Verify live pacing with two hands and check how target Windows applications handle fractional wheel deltas.

Removed the eye, aura and orb previews. Desktop mode now uses a knuckles-forward fist for relative dragging and thumb-index release for a single click. Both-hand thumb-middle snaps close and open-hand claps minimize. Verify mirrored orientation on both hands, rapid releases at low FPS and foreground app shortcut support in a disposable document. Automated tests use simulated hands and a mock OS adapter.

Dashboard now exposes Performance next to Desktop. The optional hand surface uses frame-local color statistics, tapered finger seeds, image support checks and clipped Delaunay triangles. tests/test_outline.py checks a synthetic spread hand, a flat image, a cropped wrist and native painting. On the synthetic silhouette, intersection over union was 0.955. This is a regression fixture, not a real hand benchmark. Measure edge stability with moving fingers, overlapping hands and varied backgrounds.

Balanced now uses full model complexity and configured width even in low latency mode. Per-joint adaptive filtering, angle hysteresis, motion-aware identity matching, a soft cursor dead zone and multi-frame calibration are active. tests/test_aim.py simulates a stationary fingertip with seeded noise on a 1920-pixel width. At 15 FPS horizontal standard deviation dropped from 5.35 to 2.23 px. The two-pixel step settled at 1.93 px. These are software tests only. Check real-world bias and throughput with a user after recalibration.


Low latency is now on by default. The new path uses a queued Qt signal, high-resolution packet timestamps, continuous capture, the light tracker and speed-adaptive filtering. All 22 tests passed. A separate blank-frame check delivered five MediaPipe preview updates with the polling timer disabled. At a simulated 30 Hz a 0.12 image-width step covered 99.9985% of its target in one update versus 63.77% previously. This measures only filter response. Live camera-to-cursor latency still needs validation after restart.

- Repeat benchmark.py with brighter light and visible hands. Compare a second webcam or capture backend if read time remains high. Measure latency during actual pointing, pinching and two-hand zoom.
- In Practice, inspect confidence, pose transitions and loss recovery with each hand. Check overlay pass-through at different Windows scaling factors. Use a disposable empty document for live pointing and selection, then test tab reorder, window and media shortcuts. Verify F12 and Ctrl+F12 from a different foreground app. No real OS input was injected in automated tests.
- Limitations include primary screen mapping, foreground shortcut dependence, frame-rate-dependent clip length, greedy tracking under occlusion and approximate transparent face ordering. Shortcut polling depends on a responsive Qt loop. The test suite does not establish end-user accuracy or comfort.
