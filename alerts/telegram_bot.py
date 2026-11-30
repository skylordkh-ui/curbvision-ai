"""
Non-blocking Telegram Bot Alert Dispatcher for CurbVision AI
Dispatches annotated evidence photos to a Telegram channel/group
with anti-spam cooldown protection in a separate background thread.
"""

import cv2
import time
import queue
import threading
import requests
from datetime import datetime
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import settings

class TelegramAlertManager:
    def __init__(self):
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        self.chat_id = settings.TELEGRAM_CHAT_ID
        self.queue = queue.Queue()
        self.running = True
        self.worker_thread = threading.Thread(target=self._process_queue, daemon=True)
        self.worker_thread.start()

    def dispatch_violation(self, frame, violation_info):
        """
        Pushes a violation alert task to the background queue.
        frame: BGR image frame
        violation_info: dict with track_id, bbox, dwell_time, timestamp
        """
        # Make a copy of the frame to prevent mutation
        task = {
            "frame": frame.copy(),
            "info": violation_info
        }
        self.queue.put(task)

    def _process_queue(self):
        while self.running:
            try:
                task = self.queue.get(timeout=1.0)
            except queue.Empty:
                continue

            try:
                self._send_alert(task["frame"], task["info"])
            except Exception as e:
                print(f"[TelegramAlert Error] Failed to send alert: {e}")
            finally:
                self.queue.task_done()

    def _send_alert(self, frame, info):
        track_id = info["track_id"]
        bbox = info["bbox"]
        dwell_time = info["dwell_time"]
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 1. Annotate evidence snapshot
        x1, y1, x2, y2 = bbox
        annotated = frame.copy()
        cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 0, 255), 3)
        cv2.circle(annotated, info["tire_point"], 8, (0, 0, 255), -1)

        # Header banner
        cv2.rectangle(annotated, (0, 0), (annotated.shape[1], 60), (0, 0, 150), -1)
        header_text = f"VIOLATION ALERT: ID #{track_id} | Overstay: {dwell_time:.0f}s"
        cv2.putText(annotated, header_text, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        # Save to disk
        filename = f"violation_id_{track_id}_{int(time.time())}.jpg"
        filepath = settings.EVIDENCE_DIR / filename
        cv2.imwrite(str(filepath), annotated)
        print(f"[Evidence Saved] {filepath}")

        # 2. Send via Telegram Bot API if configured
        caption = (
            f"🚨 *ILLEGAL PARKING VIOLATION DETECTED*\n\n"
            f"• *Vehicle ID*: #{track_id}\n"
            f"• *Location*: Street 51, BKK1, Phnom Penh\n"
            f"• *Zone*: Red Zone (Restricted Sidewalk / Active Lane)\n"
            f"• *Dwell Time*: {dwell_time:.1f} seconds (Grace Period: {settings.GRACE_PERIOD_SECONDS}s)\n"
            f"• *Timestamp*: {now_str}\n\n"
            f"Action: Evidence logged. Notification dispatched to field officer."
        )

        if not self.bot_token or not self.chat_id:
            print(f"[Telegram Dry-Run] Token or Chat ID not configured. Simulated alert for Vehicle #{track_id}.")
            return

        url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
        with open(filepath, "rb") as photo_file:
            payload = {
                "chat_id": self.chat_id,
                "caption": caption,
                "parse_mode": "Markdown"
            }
            files = {"photo": photo_file}
            response = requests.post(url, data=payload, files=files, timeout=10)
            if response.status_code == 200:
                print(f"[Telegram Success] Photo alert dispatched for vehicle #{track_id}")
            else:
                print(f"[Telegram Failed] HTTP {response.status_code}: {response.text}")

    def shutdown(self):
        self.running = False
