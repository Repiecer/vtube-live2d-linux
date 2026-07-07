# AGENTS.md — Live2D VTuber Prototype

## Architecture
- **Backend**: Python Flask + SocketIO on port 5000. MediaPipe FaceLandmarker extracts 10 face parameters from webcam and pushes them via WebSocket to the browser.
- **Frontend**: esbuild bundle (PixiJS v6.5.10 + pixi-live2d-display/cubism4) renders a Live2D Cubism 4 model with face-tracking-driven animation.
- **Model format**: `models/<name>/*.model3.json` (Cubism 4 `.moc3` + `.physics3.json` + textures). New models go into `models/`.

## Commands

### Start server
```bash
./run.sh
```
Runs from repo root. Activates venv, builds frontend bundle if missing, starts Flask server at `http://localhost:5000`.

### Rebuild frontend (after editing entry.js)
```bash
cd frontend && pnpm exec esbuild entry.js --bundle --format=iife --outfile=bundle.js --external:live2dcubismcore
```

### Switch model
```bash
./switch-model.sh            # interactive picker
./switch-model.sh Nahida     # direct switch
```
Writes `config.json`, restarts server (or tells you to refresh). Server restart not required if already running — just refresh the browser after the config update.

## Critical gotchas

### Package manager
Use **pnpm**, not npm. `package.json` and `pnpm-lock.yaml` are in `frontend/`.

### Python venv
Must activate before running: `source venv/bin/activate`. The `run.sh` script handles this.

### Bundle build
- `live2dcubismcore` is loaded via CDN `<script>` tag in `index.html` — must remain **external** in esbuild (`--external:live2dcubismcore`).
- pixi-live2d-display CDN CJS build cannot resolve `@pixi/*` sub-dependencies in browser → must bundle locally with esbuild.
- `window.PIXI` must include both pixi.js namespace AND `live2d` key before model loading: `window.PIXI = { ...PIXI, live2d: { Live2DModel } };`

### Live2D auto-systems (must disable for face tracking)
In `entry.js` after model load:
- `model.internalModel.eyeBlink = null;`
- `model.internalModel.motionManager.state.shouldRequestIdleMotion = () => false;`
- `model.internalModel.motionManager.stopAllMotions();`
- `model.internalModel.focusController.x/y/targetX/targetY = 0;`
- `autoInteract: false` in `Live2DModel.from()`
- Also remove `Motions` and duplicate `Expressions` from `.model3.json` if model has auto-animations.

### Model parameters (Cubism 4)
- Use `coreModel.setParameterValueById('ParamAngleX', val)`, not `model.setParam()`.
- Standard tracked params: `ParamAngleX/Y/Z`, `ParamEyeLOpen/ROpen`, `ParamMouthOpenY`, `ParamBrowLY/RY`, `ParamEyeBallX/Y`.
- Body params mapped from head: `ParamBodyAngleX/Y/Z = -faceAngle * 0.12`. Body uses a slower lerp speed (0.03) than face params (0.12) for natural follow-through.

### Model files
- Store in `models/<Name>/` with `*.(model3|moc3|physics3|cdi3).json` referencing local texture files.
- All paths inside `.model3.json` must be relative to the model directory.
- `switch-model.sh` expects one `.model3.json` per model directory.

### Background color
Background is a `PIXI.Graphics` rectangle at stage index 0. To change background color, redraw this graphic — don't rely on `app.renderer.backgroundColor` alone.

### Linux / webcam
- Device: `/dev/video0`. User must be in `video` group.
- MediaPipe model file: `backend/face_landmarker.task` (~3.6MB, must exist).

### Server quirks
- Flask runs with `allow_unsafe_werkzeug=True` — only for development.
- Camera opens with OpenCV `cv2.VideoCapture(0)`. If webcam is busy, the capture thread fails silently (prints "ERROR: Cannot open webcam").
- Only one server per port 5000. Old processes must be killed before restart: `kill -9 $(lsof -ti:5000)`.
