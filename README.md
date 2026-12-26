# AIRDESK

A Windows 10/11 desktop application for touchless control with Python 3.12, Qt, OpenCV and MediaPipe.

![Native standby screen without a camera stream](data-screen.png)

## First run

Open the repository folder in VS Code on 64-bit Windows. With Python and pip on PATH, run in PowerShell

```powershell
python run.py
```

The launcher obtains uv with pip if needed, creates .venv with Python 3.12 and installs the dependencies. Internet access is needed for initial downloads. The runtime uses a bundled hand model. Select .venv\\Scripts\\python.exe in VS Code. `python main.py` also works, delegating to the launcher from outside this environment. requirements.txt declares direct dependencies. requirements.lock records the tested Windows environment. For exact reproduction use `.bootstrap\\bin\\uv.exe pip install -r requirements.lock` after bootstrap.

1. Start in **Practice**. Open Calibration, choose device 0 or another numeric camera index and press Next. Use a physical mouse to advance. Keep the primary hand visible until the two-hand step. The dashed box maps to your primary display. Increase smoothing for jitter or reduce it for lag.
2. On Dashboard, try pointing and pinching while watching the state and progress bar. Choose Desktop, Window or Media. Mode changes disarm input. Keep the dashboard selected while other apps have focus. You can minimize AIRDESK.
3. Test first over an empty document. Press F8 and briefly clear both hands from view within six seconds. **LIVE INPUT** means real clicks and shortcuts are enabled. Return your hand with fingers relaxed. Move away from sensitive apps before practice. There is no way to distinguish a destructive button from an ordinary control using cursor coordinates alone.
4. F8 or F10 returns live control to practice. Either key can arm from practice. F9 toggles the transparent cursor overlay. **F12 stops input and camera**, Ctrl+F12 closes AIRDESK, Escape exits from the focused window. Function keys use Windows key-state polling and may still reach the foreground app. Some laptops require Fn. No general keyboard logging, startup registration or elevation is required.

## Browser and camera demos

Turn **Settings → Capture → Hand surface** off and press **Apply** for a clean skeleton. This draws all 21 joints as red markers connected by green wrist-to-tip lines on the current frame. The mesh, calibration rectangle on Dashboard, mapped cursor crosshair and extra display interpolation are disabled in this view. The calibration wizard still shows its reach box.

![Clean tracking view on a synthetic test hand](tests/skeleton-preview.png)

**Dashboard → Performance → Balanced** selects the full hand tracker. The selector sits beside Desktop above the camera image. A change restarts active capture and disarms input. **Settings → Capture → Hand surface** controls the silhouette and mesh.

![Synthetic hand overlay check on the Windows dashboard](tests/surface-preview.png)

This test image uses a synthetic hand. The 21 tracked landmarks guide a local palm and finger mask. OpenCV samples the current hand's colors, refines the mask within a narrow boundary and checks contrast and gradients. The solid **EDGE** outline uses image evidence. Dashed **ESTIMATE** means the outline relies on landmark geometry. The mesh is a visualization clipped to the contour. Extra vertices are interpolated, not independently tracked joints. Overlapping hands, occlusion, motion blur and similar background colors can reduce accuracy. Use a contrasting background with soft light. Cursor control continues to use the tracked fingertip.


Open **07 Browser Demo**, click **Start camera**, and leave F8 alone. A virtual cursor controls the embedded browser only. Press F12 to stop.

Under **Gesture tests**, switch **Free browser** to **Desktop / Index** to check your pointing finger. Keep one hand visible and hold only the index up for 0.4 seconds. The labels follow the active hand's five fingertips. The panel shows which fingers look extended. You can relax your thumb for any non-thumb test.

Use **Next test** or pick any of the 30 exercises. **Retry** clears the result. Each exercise selects its own mode and checks the detected gesture without sending it to a tab or application. Return to **Free browser** to try it on the page. If an action is disabled in Settings, enable it before testing.

![Offline gesture practice in the embedded browser](tests/browser-preview.png)

- In **Desktop** mode, point at the button and pinch to click. Aim at the blue disc, make a knuckles-forward fist, move it into the ring and open your hand. A thumb–middle pinch resets the disc. Two fingers scroll to a slider and more exercises.
- Click **+ Tab** to add another page. Swipe sideways to switch tabs, grab the tab label to reorder it, and snap both hands to close the active tab. The last tab resets to Demo. Three-finger application swipes also switch embedded tabs. Clap to minimize the panel and press **Restore** to bring it back. Two-hand pinches zoom. Click the percentage to reset.
- In **Window** mode, swipe up to expand, down to minimize, or sideways to dock the browser panel. Hold two fingers up to restore. **Media** mode controls the first video or audio element on the current page. The fifth offline exercise uses a silent animated video with a volume readout.
- Enter a website address and press Go. **Allow site clicks** opts into real page interactions on that site. Permission resets on navigation. Sites can restrict synthetic events, context menus, nested scrolling or embedded media. Camera frames stay in AIRDESK. Switching modes or leaving the demo releases pending input.


## Gesture reference

For both shortcuts, stay in Dashboard Desktop mode. First test the action readout in Practice. For a simultaneous snap, keep hands separated and index fingers clear. Touch thumb to middle finger on both hands and release quickly together. AIRDESK watches the movement without listening for sound. It sends Ctrl+W to common Chromium, Firefox, Explorer and Notepad window classes. Other ordinary windows receive a normal close request. Application support varies. For a clap, start with both open hands apart and bring them rapidly together in view. Minimize and close affect the foreground application. Disable shortcuts with Use clap or Use close in Settings.

**Low latency** starts pointing on the first matching frame, reduces smoothing during fast movement and drains the camera continuously. Balanced uses the full hand model at your processing width, capped by camera resolution. Economy uses the lighter model at up to 416 pixels. Precision increases smoothing. Turn Low latency off to restore a 40 ms pointing dwell and software frame pacing.

For finer targeting, hold one hand steady at each calibration corner and during the pinch step for a second before pressing Next. The wizard takes medians from recent observations of the same hand. In Dashboard practice the green crosshair shows the mapped screen position. The white fingertip shows hand position in camera space. They can differ because of the calibrated reach rectangle.

| Mode | Gesture | Output |
|---|---|---|
| Desktop | Index only | Aim within the calibrated rectangle |
| Desktop | Quick thumb–index contact, release | One click on release |
| Desktop | Two quick pinches | One double click |
| Desktop | Thumb–middle contact | Right click |
| Desktop | Aim, hold a knuckles-forward fist for 300 ms, move, then open | Drag from current cursor. Start on an icon, title bar, slider, text or browser tab |
| Desktop | Index and middle together, up or down | Gradual wheel movement. Fold the fingers to stop |
| Desktop | Four fingers open, swipe left/right | Ctrl+Shift+Tab / Ctrl+Tab |
| Desktop | Index, middle and ring swipe left/right | Alt+Shift+Tab / Alt+Tab |
| Desktop | Two pinches, spread or converge | Ctrl plus / minus |
| Window | Open hand up/down/left/right swipe | Maximize, minimize or snap |
| Window | Hold two fingers up | Restore |
| Media | Change thumb–index gap with other fingers relaxed | System volume |
| Media | Hold open palm | Play or pause |
| Desktop | Snap both hands simultaneously | Close the active tab or window |
| Desktop | Bring two open hands rapidly together | Minimize the active window |
| Virtual Workspace | Pinch over shape, move, rotate wrist, release | Select and transform locally |
| Virtual Workspace | While holding, pinch with other hand or raise a V and move vertically | Scale or change simulated depth |

Use Settings to change thresholds, timings in seconds, individual action switches and profile name. Save as profile to retain another user's calibration. Defaults followed by Apply resets the selected profile. Device changes restart capture. The debug option prints landmark, joint, gap and state information on Dashboard.

## Architecture

```mermaid
flowchart LR
  A[DirectShow capture] -->|latest frame| B[MediaPipe worker]
  B --> C[Geometry and track IDs]
  C -->|latest packet| D[Qt timer]
  D --> E[Gesture state machine]
  E --> I[Practice or live gate]
  I --> J[Windows user32]
  D --> K[Qt scopes and HUD]
  D --> L[Isolated 3D renderer]
```

- vision.py owns camera lifetime, mirrored RGB conversion and nearest palm matching with a handedness penalty. Two one-slot queues discard stale work. Track history expires after 320 ms. Losing a hand releases held input immediately even if its identity can be recovered.
- gestures.py emits actions independently of Windows. Two-hand arbitration precedes single-hand actions. Pinches latch until distance exceeds 1.42 times the entry threshold. Gesture latches and cooldowns constrain repetition. Pinch release sends a single click. Windows handles double-click timing.
- desktop.py maps events to Windows input and window APIs. main.py keeps the gate off during setup, page changes, errors and stream stalls. The tray offers pause, open and exit.
- controls.py and display.py implement native Qt pages. space.py uses NumPy and Qt rasterization for projected translucent meshes, depth sorting, face hit testing and a grid. No GPU driver dependency for rendering.
- core.py validates profiles. Runtime files live in `%LOCALAPPDATA%\\AirDesk` outside the repository. Webcam frames stay in memory.

## Engineering notes

Small vertical movements contribute fractional wheel travel. A timer distributes the motion over short increments and cancels pending travel on reversal, pose loss or pause. Browser Demo uses pixels. Windows applications may accumulate wheel input into whole notches. Adjust Scroll in Settings to change the distance.

The preview repaints when frames arrive and interpolates hand positions briefly between measurements. Mesh triangles use fixed joint connections to reduce flicker. Only the visualization is interpolated. Actual input uses current camera measurements. Rendering frequency and camera FPS are separate.

Given landmark p, subtract wrist p₀, correct horizontal and estimated depth coordinates by width/height, and divide by the Euclidean wrist-to-middle-knuckle length. Euclidean distance is √Σ(aᵢ−bᵢ)². Pinch gaps use normalized fingertips. Joint angle is acos(clamp((u·v)/(‖u‖‖v‖),−1,1)) with knuckle and fingertip vectors about the middle joint. An extension requires an angle above 145° and increasing distance from the wrist. The cross product of index and pinky palm vectors estimates the palm normal. Depth is relative and cannot measure physical distance.

Map x to clip(0.5 + sensitivity × ((x−left)/(right−left)−0.5), 0, 1), then multiply by display width minus one. Use the analogous y transform. Velocity is Δp/Δt and acceleration is Δv/Δt. The cursor filter adds α(target−previous) with α=1−exp(−Δt/τ). Increasing τ suppresses stationary jitter at the expense of lag. Precision doubles τ and acceleration reduces it during rapid movement. A dead zone suppresses small corrections. This low-state filter supports variable frame intervals. Comparative user trials are still needed.

For each mesh vertex, camera coordinates are R·(scale × vertex) + translation. Screen x is fX/Z + center_x, similarly for y. Pick the closest projected face containing the fingertip in painter order. Invert projection at held depth to drag without jumping. Wrist roll rotates about the viewing axis. Intersecting transparent faces can show sorting artifacts.

## Validation and troubleshooting

```powershell
.venv\\Scripts\\python -m pytest -q
python run.py --smoke
.venv\\Scripts\\python benchmark.py
.venv\\Scripts\\python benchmark.py --balanced
.venv\\Scripts\\python benchmark.py --economy
```

Smoke cycles through pages with input polling off. Tests use synthetic fixtures and mock devices. Benchmark commands open camera 0 for up to 100 packets each without an OS controller. The default measures Low latency. The figures below predate that mode.

| Local camera 0, 100 frames each | FPS | Mean processing | p95 capture return to consumer | Queue drops |
|---|---:|---:|---:|---:|
| Balanced, 640 processing width | 7.49 | 38.95 ms | 47 ms | 26 |
| Economy, 416 processing width | 7.48 | 32.58 ms | 47 ms | 1 |

Both runs had zero detected hands. Startup contributes to queue drops. Economy median camera read took 125 ms. The 30 FPS target remains unmet here. Times exclude exposure, display and OS reaction. Performance Analytics gives live rolling measurements. Actual gesture accuracy, drag fidelity, global shortcuts, transparent HUD behavior need interactive validation.

- Camera unavailable or slow — close competing capture apps, check Windows camera privacy settings, use brighter diffuse light, try a different camera number, resolution or Economy. Drivers can ignore requested FPS.
- Tracking unstable — keep joints visible, reduce backlighting and recalibrate. Crossing hands can swap identities. Fast gestures may be missed at low FPS.
- No action — check LIVE INPUT, current Dashboard mode and foreground app shortcut support. Elevated targets may reject injected input. Only the primary display is mapped.
- Future work — compare filters in timed target acquisition trials, evaluate held-out users, add frame-rate-independent sequence resampling, test alternate capture backends and implement multi-monitor mapping.
