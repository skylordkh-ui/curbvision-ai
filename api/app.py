"""
FastAPI & WebSocket Server for CurbVision AI Live Control Room
Streams live video frames, bounding boxes, and real-time counters.
"""

import asyncio
import cv2
import json
import base64
import time
import numpy as np
from pathlib import Path
from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from starlette.requests import Request
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import settings

app = FastAPI(title="CurbVision AI - Control Room")

# Directory setup
BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
(BASE_DIR / "data" / "violations").mkdir(parents=True, exist_ok=True)
app.mount("/violations", StaticFiles(directory=str(BASE_DIR / "data" / "violations")), name="violations")

# Shared state between pipeline and API
class GlobalState:
    def __init__(self):
        self.latest_frame = None
        self.latest_telemetry = {
            "legal_count": 0,
            "grace_count": 0,
            "violation_count": 0,
            "moving_count": 0,
            "car_count": 0,
            "moto_count": 0,
            "active_vehicles": []
        }
        self.active_websockets = []
        self.pending_source = None
        self.reload_zones = False
        self.browser_frame = None
        self.browser_frame_time = 0.0

state = GlobalState()

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return HTMLResponse((BASE_DIR / "templates" / "index.html").read_text(encoding="utf-8"))

@app.get("/api/stats")
async def get_stats():
    return state.latest_telemetry

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    state.active_websockets.append(websocket)
    try:
        while True:
            # Send live frame and telemetry every ~60ms (~15-20 fps update over WS)
            if state.latest_frame is not None:
                # Encode JPEG
                _, buffer = cv2.imencode('.jpg', state.latest_frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                jpg_as_text = base64.b64encode(buffer).decode('utf-8')

                payload = {
                    "image": f"data:image/jpeg;base64,{jpg_as_text}",
                    "telemetry": state.latest_telemetry
                }
                await websocket.send_text(json.dumps(payload))
            await asyncio.sleep(0.05)
    except WebSocketDisconnect:
        state.active_websockets.remove(websocket)
    except Exception:
        if websocket in state.active_websockets:
            state.active_websockets.remove(websocket)

def generate_mjpeg():
    """Fallback standard MJPEG stream for simple browser <img> embedding."""
    while True:
        if state.latest_frame is not None:
            ret, jpeg = cv2.imencode('.jpg', state.latest_frame)
            if ret:
                frame_bytes = jpeg.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        asyncio.run(asyncio.sleep(0.04))

@app.post("/api/camera_frame")
async def post_camera_frame(request: Request):
    """HTTP fallback for mobile browsers (e.g., iPhone Safari over tunnels that block WebSockets)."""
    body = await request.json()
    data = body.get("image", "")
    if "," in data:
        data = data.split(",", 1)[1]
    if data:
        img_bytes = base64.b64decode(data)
        np_arr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is not None:
            state.browser_frame = cv2.resize(frame, (settings.FRAME_WIDTH, settings.FRAME_HEIGHT))
            state.browser_frame_time = time.time()
    return {"ok": True}

@app.websocket("/ws/camera")
async def camera_ingest_websocket(websocket: WebSocket):
    """Receives live JPEG frames from a mobile browser (e.g., iPhone Safari getUserMedia)."""
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            if "," in data:
                data = data.split(",", 1)[1]
            img_bytes = base64.b64decode(data)
            np_arr = np.frombuffer(img_bytes, np.uint8)
            frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            if frame is not None:
                state.browser_frame = cv2.resize(frame, (settings.FRAME_WIDTH, settings.FRAME_HEIGHT))
                state.browser_frame_time = time.time()
    except WebSocketDisconnect:
        pass
    except Exception:
        pass

@app.get("/video_feed")
async def video_feed():
    return StreamingResponse(generate_mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame")


class ZonesPayload(BaseModel):
    green_zone: list
    red_zone: list


class SourcePayload(BaseModel):
    source: str


@app.get("/api/zones")
async def get_zones():
    if Path(settings.ZONES_CONFIG_PATH).exists():
        return json.loads(Path(settings.ZONES_CONFIG_PATH).read_text(encoding="utf-8"))
    return {"green_zone": [], "red_zone": []}


@app.post("/api/zones")
async def save_zones(payload: ZonesPayload):
    Path(settings.ZONES_CONFIG_PATH).write_text(
        json.dumps(payload.model_dump(), indent=2), encoding="utf-8"
    )
    state.reload_zones = True
    return {"saved": True}


@app.get("/api/violations")
async def list_violations():
    vdir = BASE_DIR / "data" / "violations"
    files = sorted(vdir.glob("*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)[:12]
    return {"items": [{"filename": f.name, "url": f"/violations/{f.name}"} for f in files]}


@app.post("/api/source")
async def switch_source(payload: SourcePayload):
    state.pending_source = payload.source
    return {"switched": True, "source": payload.source}


@app.post("/api/upload-video")
async def upload_video(file: UploadFile = File(...)):
    dest = BASE_DIR / "data" / "uploaded_video.mp4"
    dest.write_bytes(await file.read())
    state.pending_source = str(dest)
    return {"uploaded": True, "source": "data/uploaded_video.mp4"}
