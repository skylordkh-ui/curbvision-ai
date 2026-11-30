"""
Polygon Zone Calibration Tool for CurbVision AI
Allows operators to click 4 perspective points for the Legal Green Zone
and 4 points for the No-Parking Red Zone directly on the camera feed.
"""

import cv2
import json
import numpy as np
from pathlib import Path
import sys

# Ensure parent path can be imported
sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import settings

class ZoneCalibrator:
    def __init__(self, video_source=None):
        self.source = video_source or settings.VIDEO_SOURCE
        # Attempt to parse as int if webcam index
        if str(self.source).isdigit():
            self.source = int(self.source)

        self.cap = cv2.VideoCapture(self.source)
        self.green_points = []
        self.red_points = []
        self.current_mode = "green"  # 'green' or 'red'
        self.window_name = "CurbVision AI - Polygon Zone Calibration"

    def mouse_callback(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            if self.current_mode == "green" and len(self.green_points) < 4:
                self.green_points.append([x, y])
                print(f"[Green Zone] Point {len(self.green_points)}/4: ({x}, {y})")
                if len(self.green_points) == 4:
                    self.current_mode = "red"
                    print("\n[Mode Switched] Now click 4 points for the RED ZONE (No-Parking/Sidewalk)...")
            elif self.current_mode == "red" and len(self.red_points) < 4:
                self.red_points.append([x, y])
                print(f"[Red Zone] Point {len(self.red_points)}/4: ({x}, {y})")

    def run(self):
        ret, frame = self.cap.read()
        if not ret or frame is None:
            # Fallback canvas if camera not available
            print("[Warning] Could not open video source. Generating placeholder calibration canvas (1280x720).")
            frame = np.zeros((settings.FRAME_HEIGHT, settings.FRAME_WIDTH, 3), dtype=np.uint8)
            cv2.putText(frame, "CurbVision AI Calibration Placeholder", (50, 100),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
            cv2.putText(frame, "No camera feed detected. Click to set zones.", (50, 150),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (150, 150, 150), 2)

        cv2.namedWindow(self.window_name)
        cv2.setMouseCallback(self.window_name, self.mouse_callback)

        print("======================================================")
        print(" CurbVision AI: Perspective Zone Calibration Tool")
        print(" 1. Click 4 corners for the GREEN ZONE (Legal Parking)")
        print(" 2. Click 4 corners for the RED ZONE (No-Parking / Sidewalk)")
        print(" Keys: [R] Reset | [S] Save & Exit | [Q] Quit without saving")
        print("======================================================")

        while True:
            display_frame = frame.copy()

            # Draw green zone
            for pt in self.green_points:
                cv2.circle(display_frame, tuple(pt), 6, (0, 255, 0), -1)
            if len(self.green_points) == 4:
                pts = np.array(self.green_points, np.int32).reshape((-1, 1, 2))
                cv2.polylines(display_frame, [pts], True, (0, 255, 0), 2)
                overlay = display_frame.copy()
                cv2.fillPoly(overlay, [pts], (0, 255, 0))
                cv2.addWeighted(overlay, 0.25, display_frame, 0.75, 0, display_frame)

            # Draw red zone
            for pt in self.red_points:
                cv2.circle(display_frame, tuple(pt), 6, (0, 0, 255), -1)
            if len(self.red_points) == 4:
                pts = np.array(self.red_points, np.int32).reshape((-1, 1, 2))
                cv2.polylines(display_frame, [pts], True, (0, 0, 255), 2)
                overlay = display_frame.copy()
                cv2.fillPoly(overlay, [pts], (0, 0, 255))
                cv2.addWeighted(overlay, 0.25, display_frame, 0.75, 0, display_frame)

            # Instructions overlay
            instruction = f"Mode: {self.current_mode.upper()} ZONE | Green: {len(self.green_points)}/4, Red: {len(self.red_points)}/4. Press 'S' to save."
            cv2.putText(display_frame, instruction, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

            cv2.imshow(self.window_name, display_frame)
            key = cv2.waitKey(20) & 0xFF

            if key == ord('r') or key == ord('R'):
                self.green_points = []
                self.red_points = []
                self.current_mode = "green"
                print("[Reset] Cleared all calibration points.")
            elif key == ord('s') or key == ord('S'):
                if len(self.green_points) == 4 and len(self.red_points) == 4:
                    self.save_zones()
                    break
                else:
                    print(f"[Warning] Please define both zones before saving! Green: {len(self.green_points)}/4, Red: {len(self.red_points)}/4")
            elif key == ord('q') or key == ord('Q'):
                print("[Aborted] Exited without saving.")
                break

        self.cap.release()
        cv2.destroyAllWindows()

    def save_zones(self):
        zones_data = {
            "green_zone": self.green_points,
            "red_zone": self.red_points
        }
        with open(settings.ZONES_CONFIG_PATH, "w") as f:
            json.dump(zones_data, f, indent=2)
        print(f"\n[Success] Polygon zones saved to: {settings.ZONES_CONFIG_PATH}")

if __name__ == "__main__":
    calibrator = ZoneCalibrator()
    calibrator.run()
