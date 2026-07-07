# Live2D VTuber Prototype - Design Document

Date: 2026-07-07

## Overview

A lightweight VTuber application prototype that uses webcam-based face tracking to drive a Live2D avatar in real-time. Architecture: Python backend with MediaPipe face tracking, WebSocket communication, and a browser-based PixiJS renderer.

## Architecture

### System Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        Local Machine                        │
│                                                             │
│  ┌──────────────┐    WebSocket (ws://localhost:5000/ws)   ┌──┐
│  │ Python Backend│ ◄──────────────────────────────────────► │  │
│  │ (Flask :5000) │    JSON face params @ ~30fps            │  │
│  │               │                                         │  │
│  │  · OpenCV     │                                         │  │
│  │  · MediaPipe  │                                         │  │
│  │  · Parameter  │                                         │  │
│  │    Extractor  │                                         │  │
│  └───────┬───────┘                                        └──┘
│          │                                              Browser
│     /dev/video0                                  (localhost:5000)
│     (HP Webcam)                               PixiJS + Live2D
└─────────────────────────────────────────────────────────────┘
```

### Components

#### 1. Face Tracking Engine (Python)
- **Input**: `/dev/video0` via OpenCV
- **Tracker**: MediaPipe Face Mesh (468 landmarks)
- **Feature extraction**: Compute Live2D-relevant parameters from landmarks
- **Smoothing**: Exponential Moving Average (alpha=0.6) to reduce jitter

#### 2. Web Server (Flask + Flask-SocketIO)
- Serves static frontend files at `http://localhost:5000`
- WebSocket endpoint `/ws` pushes face parameters as JSON at ~30fps
- CORS enabled for local development

#### 3. Frontend Renderer (Browser: PixiJS + pixi-live2d-display)
- PixiJS v7 creates WebGL canvas
- pixi-live2d-display-advanced loads Cubism 4 model files
- Cubism Web Core loaded from official CDN
- WebSocket client receives face params and maps to Live2D model parameters
- Camera preview overlay (optional)

#### 4. Live2D Model
- **Model**: Hiyori Momose (Cubism 4 format, from CubismWebSamples)
- **License**: Live2D Free Material License (personal/non-commercial use)

### Face Parameter Mapping

| MediaPipe Landmark Calculation | Live2D Param ID | Range | Description |
|---|---|---|---|
| Face center x relative to bounding box center | ParamAngleX | -30..30 | Head yaw (left/right) |
| Nose-to-chin vs nose-to-top ratio | ParamAngleY | -30..30 | Head pitch (up/down) |
| Eye line angle relative to horizontal | ParamAngleZ | -30..30 | Head roll (tilt) |
| Upper/lower eyelid distance ratio (left) | ParamEyeLOpen | 0..1 | Left eye openness |
| Upper/lower eyelid distance ratio (right) | ParamEyeROpen | 0..1 | Right eye openness |
| Upper/lip lip distance ratio | ParamMouthOpenY | 0..1 | Mouth openness |
| Left eyebrow arch height relative to baseline | ParamBrowLY | -1..1 | Left eyebrow |
| Right eyebrow arch height relative to baseline | ParamBrowRY | -1..1 | Right eyebrow |
| Iris center offset (left eye) | ParamEyeBallX | -1..1 | Horizontal gaze |
| Iris center offset (left eye) | ParamEyeBallY | -1..1 | Vertical gaze |

### Data Flow

1. OpenCV captures frame from webcam
2. MediaPipe processes frame → 468 face landmarks
3. Python computes Live2D parameters from landmarks
4. Parameters sent via WebSocket to frontend
5. Frontend applies parameters to Live2D model via model.setParam()
6. PixiJS renders updated frame at 60fps

## File Structure

```
live2d/
├── backend/
│   ├── app.py              # Flask app, WebSocket, HTTP serving
│   ├── tracker.py          # MediaPipe face tracking + parameter extraction
│   └── requirements.txt    # Python dependencies
├── frontend/
│   ├── index.html          # Main page with PixiJS canvas
│   ├── main.js             # PixiJS setup, Live2D loading, WebSocket client
│   └── style.css           # Layout and styling
├── models/
│   └── Hiyori/             # Live2D model files (from CubiumSamples)
│       ├── Hiyori.model3.json
│       ├── Hiyori.moc3
│       ├── Hiyori.cdi3.json
│       ├── Hiyori.physics3.json
│       ├── Hiyori.pose3.json
│       ├── exp/
│       ├── motions/
│       └── textures/
└── docs/superpowers/specs/
    └── 2026-07-07-live2d-vtuber-prototype-design.md
```

## Constraints

- RTX 4050 GPU used for CUDA acceleration (MediaPipe supports CUDA on Linux)
- Wayland (Hyprland) - OpenCV may need `v4l2` backend or explicit device path
- ~16GB RAM, i5-13420H CPU - sufficient for real-time tracking
- Only Cubism 4 model format (Cubism Web Core supports moc3)
- Personal/non-commercial prototype (Free Material License)

## Future Considerations (out of scope for prototype)

- Multiple model support / model switching
- Background removal / chroma key
- Recording / streaming output via OBS Virtual Camera
- Lip-sync from microphone audio
- Expression/gesture trigger hotkeys
- Electron packaging as standalone app
