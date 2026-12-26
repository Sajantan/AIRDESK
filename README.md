# AIRDESK
### AI-Powered Touchless Desktop Control

**Control your computer with nothing but your hands.**

AIRDESK is a real-time, computer vision-powered desktop application that transforms an ordinary webcam into a touchless human-computer interaction system. Using artificial intelligence, hand landmark detection, and gesture recognition, AIRDESK allows users to navigate their computer through natural hand movements without relying on a physical mouse or keyboard for supported actions.

Inspired by futuristic interfaces such as Iron Man's JARVIS, AIRDESK explores how artificial intelligence and spatial computing can make digital interaction more intuitive, immersive, and accessible.

The application tracks 21 landmarks per hand, identifies individual fingers, analyzes joint angles, and interprets hand movements into desktop commands in real time.

## Key Features

- **Real-Time Hand Tracking** — Detects and tracks individual fingers and hand movements using MediaPipe and OpenCV.
- **Touchless Cursor Control** — Navigate your desktop using your index finger.
- **Gesture Recognition** — Perform clicks, dragging, scrolling, and window management through natural gestures.
- **Two-Hand Recognition** — Supports simultaneous hand tracking for advanced shortcuts and zoom controls.
- **Interactive Browser Demo** — Practice gestures inside an embedded browser without affecting your desktop.
- **30 Individual Gesture Exercises** — Test finger recognition and gesture accuracy independently.
- **Futuristic Interface** — A technology-inspired dashboard with live camera visualization and hand tracking overlays.
- **Customizable Performance** — Adjustable sensitivity, smoothing, detection confidence, and performance modes.
- **Privacy-Focused Processing** — Hand tracking and gesture recognition run locally on your computer.

## Gesture Controls

| Gesture | Action |
|---|---|
| ☝️ Extend index finger | Move cursor |
| 🤏 Pinch index and thumb | Left click |
| Double pinch | Double click |
| Pinch middle finger and thumb | Right click |
| ✊ Closed fist facing camera | Grab |
| Move closed fist | Drag |
| 🖐️ Open hand | Release |
| Two fingers moving upward | Scroll up |
| Two fingers moving downward | Scroll down |
| Two-handed pinch apart | Zoom in |
| Two-handed pinch together | Zoom out |
| Snap fingers on both hands | Close active tab/window |
| 👏 Clap | Minimize window |
| Open-hand horizontal swipe | Switch tabs |
| Three-finger horizontal swipe | Switch applications |

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| OpenCV | Computer vision and camera processing |
| MediaPipe | AI-powered hand landmark detection |
| NumPy | Mathematical and spatial calculations |
| PySide6 | Desktop graphical user interface |
| Qt WebEngine | Embedded browser environment |
| Windows API | Native desktop interaction |

## Project Vision

AIRDESK is an exploration of the future of human-computer interaction, where physical movements become digital commands.

The long-term vision is to create an intelligent, responsive, and immersive spatial computing environment that bridges the gap between human motion and digital interaction using accessible, everyday hardware.

> **Your hands are the interface.**
