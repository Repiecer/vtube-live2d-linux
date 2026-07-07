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

    const $ = id => document.getElementById(id);
    const status = $('console-status');
    const modelSelect = $('model-select');
    const debugEls = { angleX: $('d-angleX'), angleY: $('d-angleY'), angleZ: $('d-angleZ'),
                       eyeL: $('d-eyeL'), eyeR: $('d-eyeR'), mouth: $('d-mouth'),
                       browL: $('d-browL'), browR: $('d-browR') };

    let model, core;
    let target = {};
    let current = {};
    const LERP_FACE = 0.12;
    const LERP_BODY = 0.03;
    const BODY_GAIN = 0.12;

    const BODY_PARAMS = new Set(['ParamBodyAngleX','ParamBodyAngleY','ParamBodyAngleZ']);
    const ALL_PARAMS = ['ParamAngleX','ParamAngleY','ParamAngleZ',
                        'ParamEyeLOpen','ParamEyeROpen',
                        'ParamMouthOpenY',
                        'ParamBrowLY','ParamBrowRY',
                        'ParamEyeBallX','ParamEyeBallY',
                        'ParamBodyAngleX','ParamBodyAngleY','ParamBodyAngleZ'];

    // face_params → target param mapping
    function applyFaceParams(p) {
        target.ParamAngleX    = p.faceAngleX * 1.5;
        target.ParamAngleY    = p.faceAngleY;
        target.ParamAngleZ    = p.faceAngleZ;
        target.ParamEyeLOpen  = p.eyeLOpen;
        target.ParamEyeROpen  = p.eyeROpen;
        target.ParamMouthOpenY = p.mouthOpen;
        target.ParamBrowLY    = p.browLY;
        target.ParamBrowRY    = p.browRY;
        target.ParamEyeBallX  = p.gazeX;
        target.ParamEyeBallY  = p.gazeY;

        target.ParamBodyAngleX = -p.faceAngleX * BODY_GAIN;
        target.ParamBodyAngleY = -p.faceAngleY * BODY_GAIN;
        target.ParamBodyAngleZ = -p.faceAngleZ * BODY_GAIN;

        debugEls.angleX.textContent = p.faceAngleX.toFixed(1);
        debugEls.angleY.textContent = p.faceAngleY.toFixed(1);
        debugEls.angleZ.textContent = p.faceAngleZ.toFixed(1);
        debugEls.eyeL.textContent   = p.eyeLOpen.toFixed(2);
        debugEls.eyeR.textContent   = p.eyeROpen.toFixed(2);
        debugEls.mouth.textContent  = p.mouthOpen.toFixed(2);
        debugEls.browL.textContent  = p.browLY.toFixed(2);
        debugEls.browR.textContent  = p.browRY.toFixed(2);
    }

    // ---- init model ----

    (async function init() {
        const res = await fetch('/api/current-model');
        const data = await res.json();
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

        ALL_PARAMS.forEach(p => { target[p] = core.getParameterValueById(p) || 0; current[p] = target[p]; });

        status.textContent = 'Connecting...';

        const socket = io('ws://localhost:5000', { transports: ['websocket'] });
        socket.on('connect', () => { status.textContent = 'Connected'; });
        socket.on('disconnect', () => { status.textContent = 'Disconnected'; });
        socket.on('face_params', applyFaceParams);

        app.ticker.add(() => {
            for (const key of Object.keys(target)) {
                const speed = BODY_PARAMS.has(key) ? LERP_BODY : LERP_FACE;
                current[key] += (target[key] - current[key]) * speed;
                core.setParameterValueById(key, current[key]);
            }
        });
    })();

    // ---- resize ----

    window.addEventListener('resize', () => {
        app.renderer.resize(window.innerWidth, window.innerHeight);
        bgGraphic.clear();
        bgGraphic.beginFill(0x1a1a2e);
        bgGraphic.drawRect(0, 0, app.screen.width, app.screen.height);
        bgGraphic.endFill();
    });

    // ---- drag model ----

    let dragging = false, dragOff = { x: 0, y: 0 };
    const canvas = app.view;
    canvas.addEventListener('pointerdown', (e) => {
        if (e.target !== canvas || !model) return;
        dragging = true;
        dragOff.x = e.clientX - model.position.x;
        dragOff.y = e.clientY - model.position.y;
    });
    window.addEventListener('pointermove', (e) => {
        if (!dragging) return;
        model.position.set(e.clientX - dragOff.x, e.clientY - dragOff.y);
    });
    window.addEventListener('pointerup', () => { dragging = false; });

    // ---- console ----

    const consoleEl = $('console');
    document.body.addEventListener('pointermove', () => { consoleEl.classList.remove('hidden'); });
    document.body.addEventListener('pointerleave', () => { consoleEl.classList.add('hidden'); });

    $('toggle-debug').addEventListener('click', () => { $('debug-info').classList.toggle('hidden'); });
    $('toggle-camera').addEventListener('click', () => { $('camera-preview').classList.toggle('hidden'); });

    modelSelect.addEventListener('change', async () => {
        await fetch('/api/set-model', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ model: modelSelect.value }),
        });
        location.reload();
    });

    const importFile = $('import-file');
    $('import-model').addEventListener('click', () => { importFile.click(); });
    importFile.addEventListener('change', async () => {
        const file = importFile.files[0];
        if (!file) return;
        status.textContent = 'Importing...';
        const form = new FormData();
        form.append('file', file);
        try {
            const r = await fetch('/api/import-model', { method: 'POST', body: form });
            const result = await r.json();
            if (result.status === 'ok') {
                status.textContent = `Imported "${result.name}". Reloading...`;
                setTimeout(() => location.reload(), 1000);
            } else {
                status.textContent = 'Import failed: ' + result.message;
            }
        } catch (e) {
            status.textContent = 'Import error: ' + e.message;
        }
        importFile.value = '';
    });

    $('scale-slider').addEventListener('input', (e) => {
        const v = parseFloat(e.target.value);
        model && model.scale.set(v);
        $('scale-label').textContent = 'x' + v.toFixed(2);
    });

    $('bg-color').addEventListener('input', (e) => {
        const hex = e.target.value;
        const color = parseInt(hex.slice(1), 16);
        $('bg-hex').textContent = hex;
        bgGraphic.clear();
        bgGraphic.beginFill(color);
        bgGraphic.drawRect(0, 0, app.screen.width, app.screen.height);
        bgGraphic.endFill();
    });
})();
