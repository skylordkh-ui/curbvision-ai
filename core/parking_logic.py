"""
Parking Logic & Dwell-Time State Engine for CurbVision AI
Implements:
1. Bottom-center tire point calculation: (x_center, y_bottom)
2. cv2.pointPolygonTest against Green (Legal) and Red (No-Parking) zones
3. State machine tracking dwell time:
   - CYAN: Moving traffic
   - GREEN: Parked in legal bay
   - ORANGE: Parked in restricted zone for < 10s (drop-off grace period)
   - RED: Parked in restricted zone for >= 10s (confirmed violation)
"""

import cv2
import json
import time
import numpy as np
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import settings

# BGR Color Constants
COLOR_CYAN = (255, 255, 0)     # Moving traffic
COLOR_GREEN = (0, 255, 0)      # Legal parking
COLOR_ORANGE = (0, 165, 255)   # Grace period (< 10s)
COLOR_RED = (0, 0, 255)        # Confirmed violation (>= 10s)

class VehicleState:
    def __init__(self, track_id, initial_pos):
        self.track_id = track_id
        self.history = [initial_pos] # List of (x, y, timestamp)
        self.zone = None             # 'green', 'red', or None
        self.zone_entry_time = None
        self.status = "MOVING"       # MOVING, LEGAL, GRACE, VIOLATION
        self.color = COLOR_CYAN
        self.dwell_time = 0.0
        self.vehicle_type = "vehicle"
        self.alert_dispatched = False
        self.last_alert_time = 0.0

    def update_position(self, tire_point, now):
        self.history.append((tire_point[0], tire_point[1], now))
        # Keep last 30 positions (approx 1-2 sec of history)
        if len(self.history) > 30:
            self.history.pop(0)

    def is_stationary(self, threshold_pixels=25.0):
        """Checks if vehicle hasn't moved significantly over the tracked history."""
        if len(self.history) < 4:
            return False
        pts = np.array([(p[0], p[1]) for p in self.history])
        std_dist = np.std(pts, axis=0)
        return float(np.linalg.norm(std_dist)) < threshold_pixels

class ParkingEngine:
    def __init__(self, zones_file=settings.ZONES_CONFIG_PATH):
        self.vehicles = {} # track_id -> VehicleState
        self.green_polygon = None
        self.red_polygon = None
        self.zones_file = zones_file
        self.load_zones(zones_file)

    def reload_zones(self):
        self.load_zones(self.zones_file)

    def load_zones(self, zones_file):
        path = Path(zones_file)
        if path.exists():
            with open(path, "r") as f:
                data = json.load(f)
                if "green_zone" in data and len(data["green_zone"]) >= 3:
                    self.green_polygon = np.array(data["green_zone"], dtype=np.int32)
                if "red_zone" in data and len(data["red_zone"]) >= 3:
                    self.red_polygon = np.array(data["red_zone"], dtype=np.int32)
            print(f"[ParkingEngine] Zones loaded successfully from {zones_file}")
        else:
            print(f"[Warning] Zone file {zones_file} not found. Please calibrate zones.")

    @staticmethod
    def get_tire_point(bbox):
        """
        Calculates the bottom-center tire ground contact coordinate.
        bbox format: (x1, y1, x2, y2)
        """
        x1, y1, x2, y2 = bbox
        x_center = int((x1 + x2) / 2.0)
        y_bottom = int(y2)
        return (x_center, y_bottom)

    def is_point_in_zone(self, point, polygon):
        if polygon is None or len(polygon) < 3:
            return False
        # pointPolygonTest returns >= 0 if inside or on contour
        return cv2.pointPolygonTest(polygon, (float(point[0]), float(point[1])), False) >= 0

    def process_tracks(self, active_tracks, current_time=None):
        """
        active_tracks: dict of {track_id: bbox (x1, y1, x2, y2)}
        returns:
            processed_data: list of dicts with vehicle telemetry & render info
            new_violations: list of vehicle objects that just triggered a fresh violation alert
        """
        if current_time is None:
            current_time = time.time()

        processed_data = []
        new_violations = []
        active_ids = set(active_tracks.keys())

        # Cleanup lost tracks
        lost_ids = [tid for tid in self.vehicles if tid not in active_ids]
        for tid in lost_ids:
            # Drop tracking state after 5 seconds of absence
            if current_time - self.vehicles[tid].history[-1][2] > 5.0:
                del self.vehicles[tid]

        for track_id, bbox in active_tracks.items():
            tire_pt = self.get_tire_point(bbox)

            if track_id not in self.vehicles:
                self.vehicles[track_id] = VehicleState(track_id, (tire_pt[0], tire_pt[1], current_time))

            veh = self.vehicles[track_id]
            veh.update_position(tire_pt, current_time)

            in_green = self.is_point_in_zone(tire_pt, self.green_polygon)
            in_red = self.is_point_in_zone(tire_pt, self.red_polygon)
            stationary = veh.is_stationary()

            # State transition logic
            if in_green:
                veh.zone = "green"
                veh.status = "LEGAL"
                veh.color = COLOR_GREEN
                veh.zone_entry_time = None
                veh.dwell_time = 0.0

            elif in_red:
                veh.zone = "red"
                if veh.zone_entry_time is None:
                    veh.zone_entry_time = current_time

                veh.dwell_time = current_time - veh.zone_entry_time

                if veh.dwell_time < settings.GRACE_PERIOD_SECONDS:
                    veh.status = f"GRACE ({settings.GRACE_PERIOD_SECONDS - veh.dwell_time:.1f}s)"
                    veh.color = COLOR_ORANGE
                else:
                    veh.status = f"VIOLATION ({veh.dwell_time:.0f}s)"
                    veh.color = COLOR_RED

                    # Check alert dispatch with cooldown
                    if not veh.alert_dispatched or (current_time - veh.last_alert_time >= settings.TELEGRAM_COOLDOWN_SECONDS):
                        veh.alert_dispatched = True
                        veh.last_alert_time = current_time
                        new_violations.append({
                            "track_id": track_id,
                            "bbox": bbox,
                            "tire_point": tire_pt,
                            "dwell_time": veh.dwell_time,
                            "timestamp": current_time
                        })

            else:
                veh.zone = None
                veh.zone_entry_time = None
                veh.dwell_time = 0.0
                veh.status = "MOVING"
                veh.color = COLOR_CYAN

            processed_data.append({
                "track_id": track_id,
                "bbox": bbox,
                "tire_point": tire_pt,
                "status": veh.status,
                "color": veh.color,
                "dwell_time": veh.dwell_time,
                "zone": veh.zone
            })

        return processed_data, new_violations
