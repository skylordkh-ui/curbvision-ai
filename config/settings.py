import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables if .env exists
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Camera & Video Ingestion
VIDEO_SOURCE = os.getenv("VIDEO_SOURCE", "0")  # RTSP URL, webcam index (0), or path to .mp4
FRAME_WIDTH = int(os.getenv("FRAME_WIDTH", 1280))
FRAME_HEIGHT = int(os.getenv("FRAME_HEIGHT", 720))
FPS = int(os.getenv("FPS", 30))

# Model & Tracking
MODEL_WEIGHTS = os.getenv("MODEL_WEIGHTS", "yolo11n.pt")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", 0.40))
# Target vehicle classes in COCO: 2: car, 3: motorcycle, 5: bus, 7: truck
TARGET_CLASSES = [2, 3, 5, 7]

# Timing & Policy Thresholds
GRACE_PERIOD_SECONDS = float(os.getenv("GRACE_PERIOD_SECONDS", 10.0))  # 10s grace for passenger drop-off
TELEGRAM_COOLDOWN_SECONDS = float(os.getenv("TELEGRAM_COOLDOWN_SECONDS", 120.0)) # 2-minute anti-spam

# Telegram Bot Alert Settings
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Server
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 8000))

# File paths
ZONES_CONFIG_PATH = BASE_DIR / "config" / "zones.json"
EVIDENCE_DIR = BASE_DIR / "data" / "violations"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
