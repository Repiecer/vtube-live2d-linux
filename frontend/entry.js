import * as PIXI from 'pixi.js';
import { Live2DModel } from 'pixi-live2d-display/cubism4';

window.PIXI = { ...PIXI, live2d: { Live2DModel } };

(function () {
    const app = new PIXI.Application({
        view: document.getElementById('live2d-canvas'),
        width: window.innerWidth,
        height: window.innerHeight,
        transparent: false,
        backgroundColor: 0x1a1a2e,
    });

    const bgGraphic = new PIXI.Graphics();
    bgGraphic.beginFill(0x1a1a2e);
    bgGraphic.drawRect(0, 0, app.screen.width, app.screen.height);
    bgGraphic.endFill();
    app.stage.addChildAt(bgGraphic, 0);

    const status = document.getElementById('console-status');
    const modelSelect = document.getElementById('model-select');
    let model, core, modelData;

    window.addEventListener('resize', () => {
        app.renderer.resize(window.innerWidth, window.innerHeight);
        bgGraphic.clear();
        bgGraphic.beginFill(app.renderer.backgroundColor);
        bgGraphic.drawRect(0, 0, app.screen.width, app.screen.height);
        bgGraphic.endFill();
    });
    let target = {};
    let current = {};
    const lerpSpeed = 0.12;
    const bodyLerpSpeed = 0.03;
    const bodyGain = 0.12;

    (async function init() {
        const res = await fetch('/api/current-model');
        const data = await res.json();
        modelData = data;
        const modelPath = '/models/' + data.model;

        modelSelect.innerHTML = '';
        data.models.forEach(m => {
            const opt = document.createElement('option');
            opt.value = m.path;
            opt.textContent = m.name;
            if (m.path === data.model) opt.selected = true;
            modelSelect.appendChild(opt);
        });

        status.textContent = 'Loading model...';

        model = await Live2DModel.from(modelPath, { autoInteract: false });
        core = model.internalModel.coreModel;

        model.anchor.set(0.5, 0.5);
        model.position.set(app.screen.width / 2, app.screen.height / 2);
        model.scale.set(0.10);
        app.stage.addChild(model);

        model.internalModel.eyeBlink = null;
        model.internalModel.motionManager.state.shouldRequestIdleMotion = () => false;
        model.internalModel.motionManager.stopAllMotions();
        model.internalModel.focusController.x = 0;
        model.internalModel.focusController.y = 0;
        model.internalModel.focusController.targetX = 0;
        model.internalModel.focusController.targetY = 0;

        const params = [
            'ParamAngleX','ParamAngleY','ParamAngleZ',
            'ParamEyeLOpen','ParamEyeROpen',
            'ParamMouthOpenY',
            'ParamBrowLY','ParamBrowRY',
            'ParamEyeBallX','ParamEyeBallY',
            'ParamBodyAngleX','ParamBodyAngleY','ParamBodyAngleZ',
        ];
        const bodyParams = new Set(['ParamBodyAngleX','ParamBodyAngleY','ParamBodyAngleZ']);
        params.forEach(p => { target[p] = core.getParameterValueById(p) || 0; current[p] = target[p]; });

        status.textContent = 'Model loaded, connecting...';

        const socket = io('ws://localhost:5000', { transports: ['websocket'] });
        socket.on('connect', () => { status.textContent = 'Connected'; });
        socket.on('disconnect', () => { status.textContent = 'Disconnected'; });

        socket.on('face_params', (p) => {
            target.ParamAngleX = p.faceAngleX;
            target.ParamAngleY = p.faceAngleY;
            target.ParamAngleZ = p.faceAngleZ;
            target.ParamEyeLOpen = p.eyeLOpen;
            target.ParamEyeROpen = p.eyeROpen;
            target.ParamMouthOpenY = p.mouthOpen;
            target.ParamBrowLY = p.browLY;
            target.ParamBrowRY = p.browRY;
            target.ParamEyeBallX = p.gazeX;
            target.ParamEyeBallY = p.gazeY;

            target.ParamBodyAngleX = -p.faceAngleX * bodyGain;
            target.ParamBodyAngleY = -p.faceAngleY * bodyGain;
            target.ParamBodyAngleZ = -p.faceAngleZ * bodyGain;

            document.getElementById('d-angleX').textContent = p.faceAngleX.toFixed(1);
            document.getElementById('d-angleY').textContent = p.faceAngleY.toFixed(1);
            document.getElementById('d-angleZ').textContent = p.faceAngleZ.toFixed(1);
            document.getElementById('d-eyeL').textContent = p.eyeLOpen.toFixed(2);
            document.getElementById('d-eyeR').textContent = p.eyeROpen.toFixed(2);
            document.getElementById('d-mouth').textContent = p.mouthOpen.toFixed(2);
            document.getElementById('d-browL').textContent = p.browLY.toFixed(2);
            document.getElementById('d-browR').textContent = p.browRY.toFixed(2);
        });

        // ---- interpolate every frame ----
        app.ticker.add(() => {
            for (const key of Object.keys(target)) {
                const speed = bodyParams.has(key) ? bodyLerpSpeed : lerpSpeed;
                current[key] += (target[key] - current[key]) * speed;
                core.setParameterValueById(key, current[key]);
            }
        });
    })();

    // ---- drag model ----
    let dragging = false, dragOff = { x: 0, y: 0 };
    const canvas = app.view;
    canvas.addEventListener('pointerdown', (e) => {
        if (e.target !== canvas) return;
        dragging = true;
        const pos = model.position;
        dragOff.x = e.clientX - pos.x;
        dragOff.y = e.clientY - pos.y;
    });
    window.addEventListener('pointermove', (e) => {
        if (!dragging) return;
        model.position.set(e.clientX - dragOff.x, e.clientY - dragOff.y);
    });
    window.addEventListener('pointerup', () => { dragging = false; });

    // ---- console show on body hover, hide on leave ----
    const consoleEl = document.getElementById('console');
    document.body.addEventListener('pointermove', () => { consoleEl.classList.remove('hidden'); });
    document.body.addEventListener('pointerleave', () => { consoleEl.classList.add('hidden'); });

    document.getElementById('toggle-debug').addEventListener('click', () => {
        document.getElementById('debug-info').classList.toggle('hidden');
    });
    document.getElementById('toggle-camera').addEventListener('click', () => {
        document.getElementById('camera-preview').classList.toggle('hidden');
    });

    modelSelect.addEventListener('change', async () => {
        const path = modelSelect.value;
        await fetch('/api/set-model', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ model: path }),
        });
        location.reload();
    });

    const importBtn = document.getElementById('import-model');
    const importFile = document.getElementById('import-file');
    importBtn.addEventListener('click', () => { importFile.click(); });
    importFile.addEventListener('change', async () => {
        const file = importFile.files[0];
        if (!file) return;
        status.textContent = 'Importing model...';
        const form = new FormData();
        form.append('file', file);
        try {
            const r = await fetch('/api/import-model', { method: 'POST', body: form });
            const result = await r.json();
            if (result.status === 'ok') {
                status.textContent = `Imported "${result.name}". Reloading...`;
                setTimeout(() => { location.reload(); }, 1000);
            } else {
                status.textContent = 'Import failed: ' + result.message;
            }
        } catch (e) {
            status.textContent = 'Import error: ' + e.message;
        }
        importFile.value = '';
    });

    document.getElementById('scale-slider').addEventListener('input', (e) => {
        const v = parseFloat(e.target.value);
        model && model.scale.set(v);
        document.getElementById('scale-label').textContent = 'x' + v.toFixed(2);
    });
    document.getElementById('bg-color').addEventListener('input', (e) => {
        const hex = e.target.value;
        const color = parseInt(hex.slice(1), 16);
        document.getElementById('bg-hex').textContent = hex;
        bgGraphic.clear();
        bgGraphic.beginFill(color);
        bgGraphic.drawRect(0, 0, app.screen.width, app.screen.height);
        bgGraphic.endFill();
    });
})();
