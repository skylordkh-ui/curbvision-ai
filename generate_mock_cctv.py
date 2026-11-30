#!/usr/bin/env python3
"""
generate_mock_cctv.py
Generates a synthetic 720p digital CCTV video (MP4) to test CurbVision AI without a physical camera.
Includes:
- Moving traffic lane (cars driving through)
- Legal parking bay (Car pulling in and parking legally)
- Restricted curb / sidewalk zone (Car parking illegally for >10s to trigger violation)
- CCTV OSD telemetry header (Timestamp, Camera ID, Street Name)
"""

import cv2
import numpy as np
from datetime import datetime, timedelta

def create_mock_cctv_video(output_path="sample_cctv.mp4", duration_seconds=20, fps=20):
    width, height = 1280, 720
    total_frames = duration_seconds * fps
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    start_time = datetime(2026, 11, 28, 14, 30, 0)

    # Zone geometry for reference drawing
    sidewalk_poly = np.array([[50, 420], [600, 420], [550, 680], [50, 680]], np.int32)
    legal_bay_poly = np.array([[700, 420], [1220, 420], [1200, 680], [680, 680]], np.int32)

    def draw_car(frame, center_x, center_y, width=160, height=80, body_color=(200, 50, 50), label="Car"):
        x1 = int(center_x - width // 2)
        y1 = int(center_y - height // 2)
        x2 = int(center_x + width // 2)
        y2 = int(center_y + height // 2)

        # Wheels / tires
        tire_w, tire_h = 24, 14
        cv2.rectangle(frame, (x1 + 20, y1 - 4), (x1 + 20 + tire_w, y1 + 4), (20, 20, 20), -1)
        cv2.rectangle(frame, (x2 - 44, y1 - 4), (x2 - 44 + tire_w, y1 + 4), (20, 20, 20), -1)
        cv2.rectangle(frame, (x1 + 20, y2 - 4), (x1 + 20 + tire_w, y2 + 4), (20, 20, 20), -1)
        cv2.rectangle(frame, (x2 - 44, y2 - 4), (x2 - 44 + tire_w, y2 + 4), (20, 20, 20), -1)

        # Car Body
        cv2.rectangle(frame, (x1, y1), (x2, y2), body_color, -1)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (40, 40, 40), 2)

        # Windshield / Cabin
        cabin_w, cabin_h = int(width * 0.55), int(height * 0.65)
        cx1, cy1 = int(center_x - cabin_w // 2), int(center_y - cabin_h // 2)
        cv2.rectangle(frame, (cx1, cy1), (cx1 + cabin_w, cy1 + cabin_h), (220, 230, 240), -1)
        cv2.rectangle(frame, (cx1, cy1), (cx1 + cabin_w, cy1 + cabin_h), (80, 80, 80), 1)

        # Front / rear lights
        cv2.rectangle(frame, (x2 - 4, y1 + 8), (x2, y1 + 22), (0, 255, 255), -1)
        cv2.rectangle(frame, (x2 - 4, y2 - 22), (x2, y2 - 8), (0, 255, 255), -1)
        cv2.rectangle(frame, (x1, y1 + 8), (x1 + 4, y1 + 22), (0, 0, 220), -1)
        cv2.rectangle(frame, (x1, y1 + 8), (x1 + 4, y1 + 22), (0, 0, 220), -1)

    print(f"Rendering {duration_seconds}s mock CCTV footage ({total_frames} frames)...")

    for f in range(total_frames):
        current_time_str = (start_time + timedelta(seconds=f / fps)).strftime("%Y-%m-%d %H:%M:%S")

        # 1. Base asphalt roadway background
        frame = np.full((height, width, 3), (55, 55, 55), dtype=np.uint8)

        # Sidewalk Curb (Top concrete curb)
        cv2.rectangle(frame, (0, 360), (width, 420), (130, 130, 130), -1)
        cv2.line(frame, (0, 420), (width, 420), (180, 180, 180), 3)

        # Pedestrian sidewalk pavement (tiles)
        cv2.rectangle(frame, (0, 420), (width, 720), (110, 115, 120), -1)
        for tile_x in range(0, width, 80):
            cv2.line(frame, (tile_x, 420), (tile_x, 720), (95, 100, 105), 1)
        for tile_y in range(420, 720, 60):
            cv2.line(frame, (0, tile_y), (width, tile_y), (95, 100, 105), 1)

        # Active roadway lane markings (upper section)
        cv2.line(frame, (0, 180), (width, 180), (70, 70, 70), 2)
        # Dashed lane divider
        for dash_x in range(0, width, 70):
            cv2.line(frame, (dash_x, 260), (dash_x + 35, 260), (240, 240, 240), 3)

        # Legal parking stall white painted markings
        cv2.polylines(frame, [legal_bay_poly], isClosed=True, color=(255, 255, 255), thickness=3)
        cv2.putText(frame, "LEGAL PARKING BAY", (720, 460), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        # Restricted curb markings (yellow hatched curb line)
        for hatch_x in range(60, 600, 40):
            cv2.line(frame, (hatch_x, 420), (hatch_x + 25, 440), (0, 220, 255), 2)
        cv2.putText(frame, "RESTRICTED SIDEWALK / NO PARKING", (60, 460), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 200, 255), 2)

        # -------------------------------------------------------------
        # Vehicle 1: Passing traffic in top roadway lane (smooth transit)
        # -------------------------------------------------------------
        v1_x = (f * 18) % (width + 300) - 150
        draw_car(frame, v1_x, 220, width=170, height=85, body_color=(190, 80, 40), label="Car-Traffic")

        # -------------------------------------------------------------
        # Vehicle 2: Legal Parker in Green Zone Bay
        # Pulls in during frames 0-60, then stays parked
        # -------------------------------------------------------------
        if f < 60:
            v2_x = 400 + (f / 60.0) * 520
            v2_y = 280 + (f / 60.0) * 260
        else:
            v2_x = 920
            v2_y = 540
        draw_car(frame, v2_x, v2_y, width=165, height=85, body_color=(40, 140, 50), label="Car-Legal")

        # -------------------------------------------------------------
        # Vehicle 3: Illegal Parker (Sidewalk / Red Zone Violator)
        # Pulls onto sidewalk curb during frames 0-80, then STOPS and IDLES (>10s)
        # -------------------------------------------------------------
        if f < 80:
            v3_x = 100 + (f / 80.0) * 220
            v3_y = 300 + (f / 80.0) * 240
        else:
            v3_x = 320
            v3_y = 540
        
        # Draw the violator vehicle
        draw_car(frame, v3_x, v3_y, width=175, height=90, body_color=(45, 45, 185), label="Car-Violator")

        # -------------------------------------------------------------
        # Digital CCTV OSD Telemetry Overlay
        # -------------------------------------------------------------
        # Dark top banner
        cv2.rectangle(frame, (0, 0), (width, 48), (15, 15, 15), -1)
        cv2.putText(frame, f"CAM-01 [BKK1 - ST. 51 CURB]", (25, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (220, 220, 220), 2)
        cv2.putText(frame, f"REC [LIVE] 30.0 FPS", (640, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(frame, f"{current_time_str}", (960, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (240, 240, 240), 2)

        out.write(frame)

    out.release()
    print(f"✅ Success! Sample CCTV video generated at: {output_path}")

if __name__ == "__main__":
    create_mock_cctv_video("sample_cctv.mp4", duration_seconds=20, fps=20)
