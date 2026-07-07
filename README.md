# Live2D VTuber Prototype

<details open>
<summary><b>🇨🇳 中文</b></summary>

通过摄像头实时面部捕捉驱动 Live2D Cubism 4 虚拟形象。Python 后端 (MediaPipe + Flask/SocketIO) 提取面部参数，通过 WebSocket 推送到浏览器前端 (PixiJS + pixi-live2d-display) 渲染。

## 快速开始

```bash
./run.sh        # 启动服务器，访问 http://localhost:5000
```

在浏览器中打开上述地址。如有权限提示，允许摄像头访问。

## 环境要求

- **Python 3.10+**，含 venv（依赖见 `backend/requirements.txt`）
- **Node.js**，使用 [pnpm](https://pnpm.io) 包管理器（依赖见 `frontend/package.json`）
- **摄像头**：Linux 下为 `/dev/video0`，用户需在 `video` 组中
- **MediaPipe 模型**：`backend/face_landmarker.task`（约 3.6 MB，必须存在）

### 安装步骤

```bash
git clone <repo>
cd live2d

# Python 虚拟环境和依赖
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt

# 前端依赖
cd frontend && pnpm install && cd ..

# 下载 MediaPipe 模型
wget -O backend/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
```

### 重新构建前端

```bash
cd frontend && pnpm exec esbuild entry.js --bundle --format=iife --outfile=bundle.js --external:live2dcubismcore
```

`./run.sh` 会在 `entry.js` 比 `bundle.js` 更新时自动重新构建。

## 模型管理

模型存放在 `models/<名称>/` 目录，格式为 Cubism 4（`.model3.json`、`.moc3`、纹理等）。

### 添加模型

将模型文件直接放入 `models/<名称>/`，或使用网页控制台中的 **Import** 按钮上传 zip 包。

### 切换模型

```bash
./switch-model.sh          # 交互式选择
./switch-model.sh Nahida   # 直接指定名称
```

### 网页导入

在控制台中点击 **Import**，选择包含模型文件的 `.zip` 包。服务端会自动解压到 `models/` 并切换到新模型。

## 架构

```
backend/
├── app.py                   Flask + SocketIO 服务端、API、摄像头捕获
├── tracker.py               MediaPipe 面部关键点检测 → 10 个面部参数
├── face_landmarker.task     MediaPipe 模型文件
└── requirements.txt         Python 依赖

frontend/
├── entry.js                 PixiJS + Live2D 渲染、WebSocket 面部参数处理
├── bundle.js                esbuild 输出（自动生成）
├── index.html               页面布局、控制台 UI、CDN 脚本
├── style.css                控制台和调试面板样式
└── package.json             Node 依赖

models/
└── <名称>/                  每个角色的 Cubism 4 模型文件

config.json                  当前模型路径
run.sh                       启动服务器
switch-model.sh              命令行切换模型
```

## 追踪参数

从摄像头面部关键点提取的 10 个参数：

| 参数          | 说明        | Cubism 参数      |
|--------------|------------|------------------|
| faceAngleX    | 左右转头      | ParamAngleX       |
| faceAngleY    | 抬头低头      | ParamAngleY       |
| faceAngleZ    | 歪头         | ParamAngleZ       |
| eyeLOpen      | 左眼开合度     | ParamEyeLOpen     |
| eyeROpen      | 右眼开合度     | ParamEyeROpen     |
| mouthOpen     | 嘴巴开合度     | ParamMouthOpenY   |
| browLY        | 左眉毛位置     | ParamBrowLY       |
| browRY        | 右眉毛位置     | ParamBrowRY       |
| gazeX         | 水平视线方向    | ParamEyeBallX     |
| gazeY         | 垂直视线方向    | ParamEyeBallY     |

身体参数（`ParamBodyAngleX/Y/Z`）跟随头部旋转，使用更慢的插值实现自然的惯性跟随。

## 控制台

鼠标在浏览器窗口内时控制台自动显示，移出后自动隐藏。

- **模型下拉框** — 切换已安装的模型
- **Import** — 上传模型 zip 包
- **Toggle Params** — 显示/隐藏跟踪参数面板
- **Toggle Camera** — 显示/隐藏摄像头预览
- **Scale** — 调整虚拟形象大小 (0.02–0.50)
- **BG** — 修改背景颜色

可在画布上拖拽虚拟形象调整位置。

## API

| 接口                    | 方法   | 说明                                  |
|------------------------|--------|--------------------------------------|
| `/api/current-model`   | GET    | 当前模型路径 + 所有模型列表                 |
| `/api/set-model`       | POST   | 设置当前模型 (body: `{"model":"path"}`) |
| `/api/import-model`    | POST   | 上传模型 zip (multipart)               |
| `/video_feed`          | GET    | MJPEG 视频流（含面部网格叠加）              |

WebSocket：`ws://localhost:5000`，推送 `face_params` 事件。

## License

MIT

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Real-time face tracking drives a Live2D Cubism 4 avatar via webcam. A Python backend (MediaPipe + Flask/SocketIO) extracts face parameters and streams them to a browser frontend (PixiJS + pixi-live2d-display) for rendering.

## Quick Start

```bash
./run.sh        # starts server at http://localhost:5000
```

Open the URL in a browser. Grant camera permission if prompted.

## Prerequisites

- **Python 3.10+** with venv (deps in `backend/requirements.txt`)
- **Node.js** with [pnpm](https://pnpm.io) (deps in `frontend/package.json`)
- **Webcam**: accessible at `/dev/video0` on Linux. User must be in the `video` group.
- **MediaPipe model**: `backend/face_landmarker.task` (~3.6 MB, must exist)

### Setup

```bash
git clone <repo>
cd live2d

# Python venv + deps
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt

# Frontend deps
cd frontend && pnpm install && cd ..

# Download MediaPipe model
wget -O backend/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
```

### Rebuild Frontend

```bash
cd frontend && pnpm exec esbuild entry.js --bundle --format=iife --outfile=bundle.js --external:live2dcubismcore
```

`./run.sh` auto-rebuilds when `entry.js` is newer than `bundle.js`.

## Managing Models

Models are stored in `models/<Name>/` as Cubism 4 format (`.model3.json`, `.moc3`, textures).

### Add a Model

Place model files into `models/<Name>/`, or use the web **Import** button to upload a zip.

### Switch Models

```bash
./switch-model.sh          # interactive picker
./switch-model.sh Nahida   # direct switch by name
```

### Web Import

Click **Import** in the console and select a `.zip` file. The server auto-extracts it and switches to the new model.

## Architecture

```
backend/
├── app.py                   Flask + SocketIO server, API, webcam capture
├── tracker.py               MediaPipe FaceLandmarker → 10 face parameters
├── face_landmarker.task     MediaPipe model file
└── requirements.txt         Python deps

frontend/
├── entry.js                 PixiJS + Live2D render, WebSocket face-param handler
├── bundle.js                esbuild output (auto-generated)
├── index.html               Page layout, console UI, CDN scripts
├── style.css                Console & debug panel styles
└── package.json             Node deps

models/
└── <Name>/                  Cubism 4 model files per character

config.json                  Current model path
run.sh                       Start server
switch-model.sh              CLI model switcher
```

## Tracking Parameters

10 parameters extracted from webcam face landmarks:

| Parameter     | Description        | Cubism Param      |
|--------------|-------------------|-------------------|
| faceAngleX    | Yaw (left/right)   | ParamAngleX        |
| faceAngleY    | Pitch (up/down)     | ParamAngleY        |
| faceAngleZ    | Roll (tilt)         | ParamAngleZ        |
| eyeLOpen      | Left eye openness   | ParamEyeLOpen      |
| eyeROpen      | Right eye openness  | ParamEyeROpen      |
| mouthOpen     | Mouth openness      | ParamMouthOpenY    |
| browLY        | Left brow position  | ParamBrowLY        |
| browRY        | Right brow position | ParamBrowRY        |
| gazeX         | Horizontal gaze     | ParamEyeBallX      |
| gazeY         | Vertical gaze       | ParamEyeBallY      |

Body parameters (`ParamBodyAngleX/Y/Z`) follow head rotation with slower interpolation for natural inertia.

## Console Controls

The console shows on mouse hover and hides on exit.

- **Model dropdown** — switch installed models
- **Import** — upload a model zip archive
- **Toggle Params** — show/hide tracking debug panel
- **Toggle Camera** — show/hide webcam preview
- **Scale** — resize avatar (0.02–0.50)
- **BG** — change background color

Drag the avatar on the canvas to reposition it.

## API

| Endpoint               | Method | Description                                    |
|------------------------|--------|------------------------------------------------|
| `/api/current-model`   | GET    | Current model path + list of all models         |
| `/api/set-model`       | POST   | Set active model (body: `{"model":"path"}`)     |
| `/api/import-model`    | POST   | Upload model zip (multipart)                    |
| `/video_feed`          | GET    | MJPEG stream with face mesh overlay              |

WebSocket at `ws://localhost:5000` emits `face_params` events.

## License

MIT

</details>
