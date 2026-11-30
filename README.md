# CurbVision AI: Automated Street Parking and Traffic Enforcement

An end-to-end computer vision system that retrofits standard IP CCTV cameras into automated 24/7 street parking and sidewalk encroachment monitors. Built for civic smart-city deployments (such as Street 51 in BKK1, Phnom Penh) and hackathon showcases.

---

## 🚀 Key Features

1. **Retrofit Standard CCTV (No Road Digging)**: Connects to existing IP PoE cameras over RTSP.
2. **Dual-Zone Perspective Polygons**:
   - 🟩 **Green Zone**: Authorized legal parking bays.
   - 🟥 **Red Zone**: Restricted sidewalks, bus stops, and active traffic lanes.
3. **Tire-Point Ground Contact Tracking**:
   - Calculates the bottom-center tire coordinates `(x_center, y_bottom)` rather than the full bounding box.
   - Eliminates false alarms caused by tall trucks driving in adjacent lanes.
4. **4-Stage Status Color Progression**:
   - `Cyan`: Moving traffic.
   - `Green`: Safely parked in a legal bay.
   - `Orange`: Stationary in Red Zone under 10 seconds (passenger drop-off grace period).
   - `Red`: Confirmed illegal parking violation (>10 seconds).
5. **Non-Blocking Telegram Photographic Alerts**:
   - Dispatches annotated evidence photos with bounding boxes and timestamps to enforcement officers.
   - 2-minute anti-spam cooldown per vehicle ID.
6. **Live Dark VMS Control Room**:
   - FastAPI + WebSockets dashboard displaying live video, real-time counters, and alert logs.

---

## 🛠️ Project Structure

```
curbvision-ai/
├── config/
│   ├── settings.py              # Configuration & environment variables
│   └── zones.json               # 4-corner perspective polygon coordinates
├── core/
│   ├── calibration.py           # Click-to-draw polygon calibration tool
│   ├── tracker.py               # YOLOv8 + ByteTrack vehicle tracking
│   └── parking_logic.py         # Tire-point geometry & dwell timer engine
├── alerts/
│   └── telegram_bot.py          # Background worker for Telegram photo alerts
├── api/
│   ├── app.py                   # FastAPI application & WebSocket endpoints
├── templates/
│   └── index.html               # Sleek dark control-room dashboard
├── static/
│   ├── css/dashboard.css        # Modern dark UI theme with glowing accents
│   └── js/dashboard.js          # Live WebSocket telemetry & event table listener
├── data/
│   └── violations/              # Directory where evidence snapshots are saved
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template
├── main.py                      # Master execution runner
└── README.md
```

---

## ⚡ Quickstart Guide

### 1. Installation
Clone the repository and install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment
Copy `.env.example` to `.env` and fill in your settings:
```bash
cp .env.example .env
```
*(Optional: add your `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` to receive real phone notifications).*

### 3. Calibrate Perspective Zones
Run the calibration tool to click your street's Green (Legal) and Red (No-Parking) zones:
```bash
python3 core/calibration.py
```
- Click 4 points for the **Green Zone**.
- Click 4 points for the **Red Zone**.
- Press **S** to save to `config/zones.json`.

### 4. Run CurbVision AI
Start the detection pipeline and live control room:
```bash
python3 main.py
```
Open your browser and navigate to:
**`http://localhost:8000`**
