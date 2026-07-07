import os
import json
import cv2
import zipfile
import shutil
import tempfile
import threading
import time
from flask import Flask, send_from_directory, Response, request, jsonify
from flask_socketio import SocketIO
from tracker import FaceTracker

app = Flask(__name__, static_folder=None)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(BASE_DIR, 'frontend')
MODELS_DIR = os.path.join(BASE_DIR, 'models')

tracker = FaceTracker()
tracking_active = True
current_frame = None
frame_lock = threading.Lock()

def capture_loop():
    global tracking_active, current_frame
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

        display = frame.copy()
        params, display = tracker.process_frame(frame, return_display=True, display_frame=display)
        socketio.emit('face_params', params)

        with frame_lock:
            _, jpeg = cv2.imencode('.jpg', display, [cv2.IMWRITE_JPEG_QUALITY, 70])
            current_frame = jpeg.tobytes()

        time.sleep(0.033)

    cap.release()
    tracker.release()

def generate_frames():
    global current_frame
    while tracking_active:
        with frame_lock:
            if current_frame is None:
                time.sleep(0.05)
                continue
            frame_data = current_frame
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_data + b'\r\n')
        time.sleep(0.033)

@app.route('/')
def index():
    return send_from_directory(FRONTEND_DIR, 'index.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory(FRONTEND_DIR, path)

@app.route('/models/<path:path>')
def model_files(path):
    return send_from_directory(MODELS_DIR, path)

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

def get_config():
    config_path = os.path.join(BASE_DIR, 'config.json')
    with open(config_path) as f:
        return json.load(f)

def list_models():
    models = []
    for entry in os.listdir(MODELS_DIR):
        model_dir = os.path.join(MODELS_DIR, entry)
        if os.path.isdir(model_dir):
            for f in os.listdir(model_dir):
                if f.endswith('.model3.json'):
                    models.append({'name': entry, 'path': f'{entry}/{f}'})
    return models

@app.route('/api/current-model')
def api_current_model():
    config = get_config()
    models = list_models()
    return jsonify({'model': config['model'], 'models': models})

@app.route('/api/set-model', methods=['POST'])
def api_set_model():
    data = request.get_json()
    model_path = data.get('model', '')
    config_path = os.path.join(BASE_DIR, 'config.json')
    with open(config_path, 'w') as f:
        json.dump({'model': model_path}, f)
    return jsonify({'status': 'ok', 'model': model_path})

@app.route('/api/import-model', methods=['POST'])
def api_import_model():
    if 'file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No file uploaded'}), 400

    file = request.files['file']
    if not file.filename or not file.filename.lower().endswith('.zip'):
        return jsonify({'status': 'error', 'message': 'Only .zip files accepted'}), 400

    model_name = os.path.splitext(file.filename)[0]
    dest_dir = os.path.join(MODELS_DIR, model_name)

    if os.path.exists(dest_dir):
        return jsonify({'status': 'error', 'message': f'Model "{model_name}" already exists'}), 409

    try:
        with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name

        os.makedirs(dest_dir, exist_ok=True)
        with zipfile.ZipFile(tmp_path, 'r') as zf:
            for member in zf.namelist():
                if '__MACOSX' in member or member.startswith('.'):
                    continue
                zf.extract(member, dest_dir)

        os.unlink(tmp_path)

        # Handle nested folder: if extraction created a single subfolder, flatten it
        entries = [e for e in os.listdir(dest_dir) if not e.startswith('.')]
        while len(entries) == 1 and os.path.isdir(os.path.join(dest_dir, entries[0])):
            inner = os.path.join(dest_dir, entries[0])
            for item in os.listdir(inner):
                shutil.move(os.path.join(inner, item), os.path.join(dest_dir, item))
            os.rmdir(inner)
            entries = [e for e in os.listdir(dest_dir) if not e.startswith('.')]

        model3_files = [f for f in os.listdir(dest_dir) if f.endswith('.model3.json')]
        if not model3_files:
            shutil.rmtree(dest_dir)
            return jsonify({'status': 'error', 'message': 'No .model3.json found in archive'}), 400

        model_path = f'{model_name}/{model3_files[0]}'
        config_path = os.path.join(BASE_DIR, 'config.json')
        with open(config_path, 'w') as f:
            json.dump({'model': model_path}, f)

        return jsonify({'status': 'ok', 'model': model_path, 'name': model_name})

    except zipfile.BadZipFile:
        shutil.rmtree(dest_dir, ignore_errors=True)
        return jsonify({'status': 'error', 'message': 'Invalid zip file'}), 400
    except Exception as e:
        shutil.rmtree(dest_dir, ignore_errors=True)
        return jsonify({'status': 'error', 'message': str(e)}), 500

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
