"""
CurbVision AI — Master Orchestrator
Ties together:
- Video Ingestion (RTSP / Video / Webcam)
- Zone Polygons (Green & Red)
- YOLOv8 + ByteTrack Vehicle Tracking
- Tire-Point Dwell Time Engine
- Non-blocking Telegram Alerts
- FastAPI + WebSockets Live Control-Room Dashboard
"""

import cv2
import time
import threading
import uvicorn
import numpy as np
from pathlib import Path
import sys

from config import settings
from core.tracker import VehicleTracker
from core.parking_logic import ParkingEngine
from alerts.telegram_bot import TelegramAlertManager
from api.app import app, state

def run_vision_pipeline():
    print("[Pipeline] Initializing computer vision components...")
    tracker = VehicleTracker()
    parking_engine = ParkingEngine()
    telegram_alerts = TelegramAlertManager()

    # Video Capture
    source = settings.VIDEO_SOURCE
    if str(source).isdigit():
        source = int(source)

    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print(f"[Warning] Failed to open video source '{source}'. Running in test generation mode.")

    prev_time = time.time()

    while True:
        if state.reload_zones:
            parking_engine.reload_zones()
            state.reload_zones = False

        if state.pending_source is not None:
            new_src = int(state.pending_source) if str(state.pending_source).isdigit() else state.pending_source
            state.pending_source = None
            cap.release()
            cap = cv2.VideoCapture(new_src)

        now = time.time()
        if state.browser_frame is not None and (now - state.browser_frame_time) < 3.0:
            ret, frame = True, state.browser_frame.copy()
        else:
            ret, frame = cap.read() if cap.isOpened() else (False, None)
            if not ret and cap.isOpened():
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = cap.read()

        if not ret or frame is None:
            # Generate test street background if no camera stream
            frame = np.zeros((settings.FRAME_HEIGHT, settings.FRAME_WIDTH, 3), dtype=np.uint8)
            # Draw mock street lanes
            cv2.line(frame, (0, 480), (settings.FRAME_WIDTH, 480), (80, 80, 80), 3)
            cv2.line(frame, (0, 700), (settings.FRAME_WIDTH, 700), (80, 80, 80), 3)
            # Asphalt color
            frame[480:700, :] = [45, 45, 45]

        # 1. Render Perspective Polygons
        overlay = frame.copy()
        if parking_engine.green_polygon is not None:
            cv2.fillPoly(overlay, [parking_engine.green_polygon], (0, 200, 0))
            cv2.polylines(frame, [parking_engine.green_polygon], True, (0, 255, 0), 2)
            # Label
            pt = parking_engine.green_polygon[0]
            cv2.putText(frame, "LEGAL PARKING ZONE", (pt[0], pt[1] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        if parking_engine.red_polygon is not None:
            cv2.fillPoly(overlay, [parking_engine.red_polygon], (0, 0, 200))
            cv2.polylines(frame, [parking_engine.red_polygon], True, (0, 0, 255), 2)
            # Label
            pt = parking_engine.red_polygon[0]
            cv2.putText(frame, "RESTRICTED NO-PARKING ZONE", (pt[0], pt[1] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        # Apply transparency to zone fills
        cv2.addWeighted(overlay, 0.20, frame, 0.80, 0, frame)

        # 2. Vehicle Detection & Tracking
        tracks = tracker.track(frame)
        last_classes = getattr(tracker, "last_classes", {})
        car_count = sum(1 for tid in tracks if last_classes.get(tid) == "car")
        moto_count = sum(1 for tid in tracks if last_classes.get(tid) == "motorcycle")

        # 3. Process Parking Logic & Dwell Timers
        processed_vehicles, new_violations = parking_engine.process_tracks(tracks, current_time=now)

        # 4. Handle Violations (Non-blocking Telegram Dispatch)
        for viol in new_violations:
            print(f"[Alert] Vehicle #{viol['track_id']} exceeded grace period! Dispatching Telegram alert.")
            telegram_alerts.dispatch_violation(frame, viol)

        # 5. Render Vehicle Overlays
        counts = {"legal": 0, "grace": 0, "violation": 0, "moving": 0}

        for v in processed_vehicles:
            x1, y1, x2, y2 = v["bbox"]
            color = v["color"]
            status_text = f"ID #{v['track_id']} | {v['status']}"

            # Update counts
            if "LEGAL" in v["status"]: counts["legal"] += 1
            elif "GRACE" in v["status"]: counts["grace"] += 1
            elif "VIOLATION" in v["status"]: counts["violation"] += 1
            else: counts["moving"] += 1

            # Bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

            # Tire point (Ground contact point)
            cv2.circle(frame, v["tire_point"], 6, color, -1)
            cv2.circle(frame, v["tire_point"], 8, (255, 255, 255), 1)

            # Label banner
            (w, h), _ = cv2.getTextSize(status_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
            cv2.rectangle(frame, (x1, y1 - 22), (x1 + w + 10, y1), color, -1)
            cv2.putText(frame, status_text, (x1 + 5, y1 - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)

        # Update FPS
        fps = 1.0 / max(now - prev_time, 0.001)
        prev_time = now
        cv2.putText(frame, f"FPS: {fps:.1f}", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 229, 255), 2)

        # 6. Update Shared State for FastAPI & WebSockets
        state.latest_frame = frame
        state.latest_telemetry = {
            "legal_count": counts["legal"],
            "grace_count": counts["grace"],
            "violation_count": counts["violation"],
            "moving_count": counts["moving"],
            "car_count": car_count,
            "moto_count": moto_count,
            "active_vehicles": processed_vehicles,
        }

        # Maintain loop speed
        time.sleep(0.03)

if __name__ == "__main__":
    print("=========================================================")
    print("      CURBVISION AI — SMART CURB ENFORCEMENT ENGINE      ")
    print("=========================================================")
    
    # Start Vision Engine in Background Thread
    vision_thread = threading.Thread(target=run_vision_pipeline, daemon=True)
    vision_thread.start()

    # Launch FastAPI Server
    print(f"\n[Dashboard Server] Starting on http://{settings.HOST}:{settings.PORT}")
    uvicorn.run(app, host=settings.HOST, port=settings.PORT, log_level="warning")
