"""
Vehicle Detection & Tracking Module for CurbVision AI
Wraps YOLOv8 + ByteTrack using Ultralytics.
Provides seamless fallback simulator mode for offline/dry-run environments.
"""

import cv2
import numpy as np
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import settings

class VehicleTracker:
    def __init__(self, weights=settings.MODEL_WEIGHTS, conf=settings.CONFIDENCE_THRESHOLD):
        self.weights = weights
        self.conf = conf
        self.classes = settings.TARGET_CLASSES
        self.model = None
        self.is_simulator = False
        self._init_model()

    def _init_model(self):
        try:
            from ultralytics import YOLO
            self.model = YOLO(self.weights)
            print(f"[VehicleTracker] YOLOv8 loaded successfully with weights: {self.weights}")
        except Exception as e:
            print(f"[VehicleTracker Warning] Could not load YOLO weights ({e}). Running in smart simulation mode.")
            self.is_simulator = True
            self.sim_step = 0

    def track(self, frame):
        """
        Runs detection and ByteTrack.
        Returns: dict of {track_id: (x1, y1, x2, y2)}
        """
        if not self.is_simulator and self.model is not None:
            results = self.model.track(
                source=frame,
                persist=True,
                tracker="bytetrack.yaml",
                imgsz=384,
                classes=self.classes,
                conf=self.conf,
                verbose=False
            )
            tracks = {}
            self.last_classes = {}
            if results and len(results) > 0 and results[0].boxes is not None:
                boxes = results[0].boxes
                for box in boxes:
                    if box.id is not None:
                        track_id = int(box.id[0])
                        cls_id = int(box.cls[0])
                        xyxy = box.xyxy[0].cpu().numpy().astype(int)
                        tracks[track_id] = tuple(int(v) for v in xyxy)
                        self.last_classes[track_id] = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}.get(cls_id, "vehicle")
            return tracks
        else:
            return self._simulate_tracks(frame)

    def _simulate_tracks(self, frame):
        """Simulates 3 vehicles: 1 moving in traffic, 1 parked legal, 1 stopped illegally."""
        self.sim_step += 1
        h, w = frame.shape[:2]

        tracks = {}
        # Track 1: Legal car parked in Green Zone
        tracks[101] = (180, 520, 360, 640)

        # Track 2: Vehicle parked in Red Zone (Sidewalk)
        tracks[102] = (780, 480, 960, 600)

        # Track 3: Moving car across the road
        moving_x = (self.sim_step * 5) % (w - 200)
        tracks[103] = (moving_x, 360, moving_x + 160, 440)

        return tracks
