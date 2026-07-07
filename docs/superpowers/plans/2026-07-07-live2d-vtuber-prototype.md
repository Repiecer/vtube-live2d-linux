# Live2D VTuber Prototype Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a working VTuber prototype with webcam face tracking driving a Live2D avatar in the browser.

**Architecture:** Python backend (Flask) captures webcam via OpenCV and tracks face landmarks with MediaPipe, extracts Live2D-compatible parameters, streams them via WebSocket to a browser frontend that renders the avatar with PixiJS + pixi-live2d-display.

**Tech Stack:** Python 3.14, OpenCV, MediaPipe, Flask, Flask-SocketIO, PixiJS v6, pixi-live2d-display v0.4.0, Cubism Web Core 4

## Global Constraints

- Must work on CachyOS Linux (Arch), Wayland (Hyprland)
- Webcam: `/dev/video0` (HP Wide Vision HD Camera)
- GPU: NVIDIA RTX 4050 (CUDA 13.3 available)
- Live2D model: Hiyori (Cubism 4, from CubiumWebSamples, Free Material License)
- All Python deps installable via pip
- Frontend served as static files from Flask, no build step

---

### Task 1: Download and extract Live2D model files

**Files:**
- Create: `models/Hiyori/Hiyori.model3.json`
- Create: `models/Hiyori/Hiyori.moc3`
- Create: `models/Hiyori/Hiyori.cdi3.json`
- Create: `models/Hiyori/Hiyori.physics3.json`
- Create: `models/Hiyori/Hiyori.pose3.json`
- Create: `models/Hiyori/exp/` (expression files)
- Create: `models/Hiyori/motions/` (motion files)
- Create: `models/Hiyori/textures/` (texture files)

**Interfaces:**
- Consumes: nothing
- Produces: `models/Hiyori/` directory with complete Live2D Cubism 4 model

- [ ] **Step 1: Download CubismWebSamples and extract Hiyori model**

```bash
cd /home/repiece/Projects/live2d
curl -L -o /tmp/cubism-samples.zip https://github.com/Live2D/CubismWebSamples/archive/refs/heads/develop.zip
unzip -o /tmp/cubism-samples.zip "CubiumWebSamples-develop/Samples/Resources/Hiyori/*" -d /tmp/
mkdir -p models/Hiyori
cp -r /tmp/CubiumWebSamples-develop/Samples/Resources/Hiyori/* models/Hiyori/
rm -rf /tmp/cubism-samples.zip /tmp/CubiumWebSamples-develop
ls models/Hiyori/
```

Expected: lists all model files (model3.json, moc3, textures/, motions/, etc.)

- [ ] **Step 2: Verify model structure**

```bash
cd /home/repiece/Projects/live2d
cat models/Hiyori/Hiyori.model3.json | python3 -m json.tool | head -30
```

Expected: valid JSON showing model version, file references, parameter definitions

- [ ] **Step 3: Commit**

```bash
git add models/Hiyori/
git commit -m "feat: add Hiyori Live2D sample model"
```

---

### Task 2: Setup Python environment

**Files:**
- Create: `backend/requirements.txt`

**Interfaces:**
- Consumes: nothing
- Produces: Python environment with opencv-python, mediapipe, flask, flask-socketio

- [ ] **Step 1: Write requirements.txt**

```bash
mkdir -p backend
```

Write `backend/requirements.txt`:

```
opencv-python==4.11.0.86
mediapipe==0.10.21
flask==3.1.1
flask-socketio==5.5.1
simple-websocket==1.1.0
numpy==2.2.5
```

- [ ] **Step 2: Install dependencies**

```bash
cd /home/repiece/Projects/live2d
pip3 install -r backend/requirements.txt
```

Expected: all packages installed successfully with no errors

- [ ] **Step 3: Verify MediaPipe/CUDA availability**

```bash
python3 -c "
import mediapipe as mp
print('MediaPipe version:', mp.__version__)
import cv2
print('OpenCV version:', cv2.__version__)
import numpy as np
print('NumPy version:', np.__version__)
"
```

Expected: version numbers printed, no errors

---

### Task 3: Face tracking module

**Files:**
- Create: `backend/tracker.py`

**Interfaces:**
- Consumes: nothing (standalone module)
- Produces: `FaceTracker` class with `process_frame(frame) -> dict` method returning face parameters dict

- [ ] **Step 1: Write tracker.py**

Write `backend/tracker.py`:

```python
import cv2
import mediapipe as mp
import numpy as np

class FaceTracker:
    def __init__(self):
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.prev_params = {}

    def _smooth(self, key, val, alpha=0.6):
        if key in self.prev_params:
            return alpha * val + (1 - alpha) * self.prev_params[key]
        return val

    def process_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb)
        h, w = frame.shape[:2]

        params = {
            "faceAngleX": 0.0,
            "faceAngleY": 0.0,
            "faceAngleZ": 0.0,
            "eyeLOpen": 1.0,
            "eyeROpen": 1.0,
            "mouthOpen": 0.0,
            "browLY": 0.0,
            "browRY": 0.0,
            "gazeX": 0.0,
            "gazeY": 0.0,
        }

        if results.multi_face_landmarks:
            landmarks = results.multi_face_landmarks[0].landmark

            def lm(i):
                return np.array([landmarks[i].x, landmarks[i].y, landmarks[i].z])

            nose_tip = lm(1)
            chin = lm(152)
            left_eye_outer = lm(33)
            right_eye_outer = lm(263)

            face_center_x = (left_eye_outer[0] + right_eye_outer[0]) / 2
            params["faceAngleX"] = self._smooth("faceAngleX", (nose_tip[0] - face_center_x) * 100)

            face_center_y = (nose_tip[1] + chin[1]) / 2
            params["faceAngleY"] = self._smooth("faceAngleY", (nose_tip[1] - face_center_y) * -80)

            eye_line_angle = np.degrees(np.arctan2(
                right_eye_outer[1] - left_eye_outer[1],
                right_eye_outer[0] - left_eye_outer[0]
            ))
            params["faceAngleZ"] = self._smooth("faceAngleZ", eye_line_angle * 2)

            left_eye_top = lm(159)
            left_eye_bottom = lm(145)
            left_eye_dist = np.linalg.norm(left_eye_top - left_eye_bottom)
            left_eye_ref = np.linalg.norm(lm(33) - lm(133))
            params["eyeLOpen"] = self._smooth("eyeLOpen", np.clip(left_eye_dist / left_eye_ref * 3, 0, 1))

            right_eye_top = lm(386)
            right_eye_bottom = lm(374)
            right_eye_dist = np.linalg.norm(right_eye_top - right_eye_bottom)
            right_eye_ref = np.linalg.norm(lm(362) - lm(263))
            params["eyeROpen"] = self._smooth("eyeROpen", np.clip(right_eye_dist / right_eye_ref * 3, 0, 1))

            mouth_top = lm(13)
            mouth_bottom = lm(14)
            mouth_dist = np.linalg.norm(mouth_top - mouth_bottom)
            mouth_ref = np.linalg.norm(lm(61) - lm(291))
            params["mouthOpen"] = self._smooth("mouthOpen", np.clip(mouth_dist / mouth_ref * 4, 0, 1))

            left_brow = lm(105)
            left_eye_up = lm(159)
            params["browLY"] = self._smooth("browLY", np.clip((left_brow[1] - left_eye_up[1]) * 5, -1, 1))

            right_brow = lm(334)
            right_eye_up = lm(386)
            params["browRY"] = self._smooth("browRY", np.clip((right_brow[1] - right_eye_up[1]) * 5, -1, 1))

            left_iris = lm(468)
            left_eye_center = lm(473)
            params["gazeX"] = self._smooth("gazeX", np.clip((left_iris[0] - left_eye_center[0]) * 3, -1, 1))
            params["gazeY"] = self._smooth("gazeY", np.clip((left_iris[1] - left_eye_center[1]) * 3, -1, 1))

        return params

    def release(self):
        self.face_mesh.close()
```

- [ ] **Step 2: Test the tracker module**

```bash
cd /home/repiece/Projects/live2d
python3 -c "
from backend.tracker import FaceTracker
import numpy as np
tracker = FaceTracker()
dummy = np.zeros((480, 640, 3), dtype=np.uint8)
params = tracker.process_frame(dummy)
print(params)
# Expect default/zero params when no face is present
assert abs(params['faceAngleX']) < 0.001
assert abs(params['mouthOpen']) < 0.001
print('Tracker initialized and returning defaults OK')
tracker.release()
"
```

Expected: prints default params dict (all ~0, eyeLOpen/eyeROpen = 1.0), no errors

---

### Task 4: Flask WebSocket server

**Files:**
- Create: `backend/app.py`

**Interfaces:**
- Consumes: `FaceTracker` from `backend.tracker`
- Produces: HTTP server at `:5000` serving frontend/ files, WebSocket endpoint `/ws` broadcasting face params at ~30fps

- [ ] **Step 1: Write app.py**

Write `backend/app.py`:

```python
import os
import cv2
import threading
import time
from flask import Flask, send_from_directory
from flask_socketio import SocketIO, emit
from tracker import FaceTracker

app = Flask(__name__, static_folder=None)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*")

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frontend')
MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'models')

tracker = FaceTracker()
tracking_active = True

def capture_loop():
    global tracking_active
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)

    if not cap.isOpened():
        print("ERROR: Cannot open webcam")
        return

    while tracking_active:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.01)
            continue
        params = tracker.process_frame(frame)
        socketio.emit('face_params', params)
        time.sleep(0.033)

    cap.release()
    tracker.release()

@app.route('/')
def index():
    return send_from_directory(FRONTEND_DIR, 'index.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory(FRONTEND_DIR, path)

@app.route('/models/<path:path>')
def model_files(path):
    return send_from_directory(MODELS_DIR, path)

@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    thread = threading.Thread(target=capture_loop, daemon=True)
    thread.start()
    print("Starting server at http://localhost:5000")
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)
```

- [ ] **Step 2: Quick syntax check**

```bash
cd /home/repiece/Projects/live2d
python3 -c "import py_compile; py_compile.compile('backend/app.py', doraise=True); print('Syntax OK')"
```

Expected: "Syntax OK"

---

### Task 5: Frontend (PixiJS + Live2D + WebSocket)

**Files:**
- Create: `frontend/index.html`
- Create: `frontend/main.js`
- Create: `frontend/style.css`

**Interfaces:**
- Consumes: WebSocket at `ws://localhost:5000` receiving `face_params` events
- Produces: WebGL canvas with Live2D avatar driven by face parameters

- [ ] **Step 1: Write style.css**

Write `frontend/style.css`:

```css
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    background: #1a1a2e;
    overflow: hidden;
    display: flex;
    justify-content: center;
    align-items: center;
    height: 100vh;
    font-family: 'Segoe UI', sans-serif;
}

#canvas-container {
    position: relative;
    width: 600px;
    height: 800px;
}

#live2d-canvas {
    width: 100%;
    height: 100%;
    border-radius: 12px;
}

#status {
    position: fixed;
    bottom: 16px;
    left: 50%;
    transform: translateX(-50%);
    color: #aaa;
    font-size: 14px;
    background: rgba(0,0,0,0.6);
    padding: 6px 16px;
    border-radius: 20px;
    pointer-events: none;
}

#debug-info {
    position: fixed;
    top: 16px;
    right: 16px;
    color: #0f0;
    font-size: 12px;
    font-family: monospace;
    background: rgba(0,0,0,0.7);
    padding: 10px;
    border-radius: 8px;
    line-height: 1.6;
    min-width: 200px;
}

#camera-preview {
    position: fixed;
    bottom: 80px;
    right: 16px;
    width: 200px;
    height: 150px;
    border-radius: 8px;
    overflow: hidden;
    border: 2px solid rgba(255,255,255,0.2);
}

#camera-preview video {
    width: 100%;
    height: 100%;
    object-fit: cover;
}
```

- [ ] **Step 2: Write index.html**

Write `frontend/index.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Live2D VTuber Prototype</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <div id="canvas-container">
        <canvas id="live2d-canvas"></canvas>
    </div>

    <div id="debug-info">
        <div>AngleX: <span id="d-angleX">0.0</span></div>
        <div>AngleY: <span id="d-angleY">0.0</span></div>
        <div>AngleZ: <span id="d-angleZ">0.0</span></div>
        <div>EyeL: <span id="d-eyeL">1.0</span></div>
        <div>EyeR: <span id="d-eyeR">1.0</span></div>
        <div>Mouth: <span id="d-mouth">0.0</span></div>
        <div>BrowL: <span id="d-browL">0.0</span></div>
        <div>BrowR: <span id="d-browR">0.0</span></div>
    </div>

    <div id="camera-preview">
        <video id="cam-feed" autoplay playsinline muted></video>
    </div>

    <div id="status">Connecting...</div>

    <script src="https://cdn.jsdelivr.net/npm/pixi.js@6.x/dist/pixi.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/pixi-live2d-display/dist/index.min.js"></script>
    <script src="https://cubism.live2d.com/sdk-web/cubismcore/live2dcubismcore.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.8.1/socket.io.min.js"></script>
    <script src="main.js"></script>
</body>
</html>
```

- [ ] **Step 3: Write main.js**

Write `frontend/main.js`:

```javascript
(async function () {
    const app = new PIXI.Application({
        view: document.getElementById('live2d-canvas'),
        width: 600,
        height: 800,
        transparent: false,
        backgroundColor: 0x1a1a2e,
        resolution: window.devicePixelRatio || 1,
        autoDensity: true,
    });

    const model = await PIXI.live2d.Live2DModel.from('/models/Hiyori/Hiyori.model3.json');
    model.anchor.set(0.5, 0.5);
    model.position.set(app.screen.width / 2, app.screen.height / 2);
    model.scale.set(0.3);
    app.stage.addChild(model);

    document.getElementById('status').textContent = 'Model loaded, connecting...';

    const socket = io('ws://localhost:5000', {
        transports: ['websocket'],
    });

    socket.on('connect', () => {
        document.getElementById('status').textContent = 'Connected - Face tracking active';
    });

    socket.on('disconnect', () => {
        document.getElementById('status').textContent = 'Disconnected';
    });

    socket.on('face_params', (params) => {
        if (!model) return;

        model.setParam('ParamAngleX', params.faceAngleX);
        model.setParam('ParamAngleY', params.faceAngleY);
        model.setParam('ParamAngleZ', params.faceAngleZ);
        model.setParam('ParamEyeLOpen', params.eyeLOpen);
        model.setParam('ParamEyeROpen', params.eyeROpen);
        model.setParam('ParamMouthOpenY', params.mouthOpen);
        model.setParam('ParamBrowLY', params.browLY);
        model.setParam('ParamBrowRY', params.browRY);
        model.setParam('ParamEyeBallX', params.gazeX);
        model.setParam('ParamEyeBallY', params.gazeY);

        document.getElementById('d-angleX').textContent = params.faceAngleX.toFixed(1);
        document.getElementById('d-angleY').textContent = params.faceAngleY.toFixed(1);
        document.getElementById('d-angleZ').textContent = params.faceAngleZ.toFixed(1);
        document.getElementById('d-eyeL').textContent = params.eyeLOpen.toFixed(2);
        document.getElementById('d-eyeR').textContent = params.eyeROpen.toFixed(2);
        document.getElementById('d-mouth').textContent = params.mouthOpen.toFixed(2);
        document.getElementById('d-browL').textContent = params.browLY.toFixed(2);
        document.getElementById('d-browR').textContent = params.browRY.toFixed(2);
    });

    try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true });
        document.getElementById('cam-feed').srcObject = stream;
    } catch (e) {
        console.warn('Camera preview not available:', e);
    }
})();
```

---

### Task 6: Integration test

**Files:** No new files. Uses all outputs from Tasks 1-5.

- [ ] **Step 1: Start the server**

```bash
cd /home/repiece/Projects/live2d
python3 backend/app.py &
sleep 3
```

Expected: "Starting server at http://localhost:5000" printed, no errors

- [ ] **Step 2: Verify HTTP serving**

```bash
curl -s http://localhost:5000 | head -5
```

Expected: HTML content of index.html returned

- [ ] **Step 3: Open in browser**

```bash
xdg-open http://localhost:5000
```

Expected: Browser opens, Live2D model renders, face tracking works

- [ ] **Step 4: Stop server**

```bash
kill %1 2>/dev/null; pkill -f "python3 backend/app.py" 2>/dev/null; true
```

---

### Task 7: Launch script

**Files:**
- Create: `run.sh`

- [ ] **Step 1: Write run.sh**

Write `run.sh`:

```bash
#!/bin/bash
cd "$(dirname "$0")"
echo "Starting Live2D VTuber Prototype..."
echo "Open http://localhost:5000 in your browser"
python3 backend/app.py
```

- [ ] **Step 2: Make executable**

```bash
chmod +x run.sh
```
