# FITBOT - Fitness Instructor Robot

A social, vision-enabled coaching robot that provides real-time, individualized guidance to help people exercise safely and effectively.

## Overview

FITBOT is built on the Pepper robot platform using Node-RED for flow orchestration and MediaPipe for pose estimation. It:

- **Greets users** and asks about their fitness goals
- **Shows demo instructions** on Pepper's tablet
- **Coaches during exercises** - counts reps and checks form
- **Provides motivation** via voice and gestures
- **Logs progress** for session summaries

## Architecture

```
┌─────────────────┐      ┌──────────────────┐      ┌─────────────────┐
│   Pepper Robot  │◄────►│   Node-RED       │◄────►│  Laptop/Server  │
│  - Camera       │      │  (Port 1880)     │      │  - Pose tracking│
│  - Tablet       │      │                  │      │  - Rep counting │
│  - Speakers     │      │                  │      │  - Form checking│
│  - Gestures     │      │                  │◄────►│                 │
└─────────────────┘      └──────────────────┘      └─────────────────┘
                                │                         │
                                └─────────┬───────────────┘
                                          │
                                    ┌─────▼─────┐
                                    │   MQTT    │
                                    │  Broker   │
                                    │(Port 1883)│
                                    └───────────┘
```

## Prerequisites

- Docker & Docker Compose
- Python 3.8+ (for pose estimation)
- Webcam (for pose tracking)
- Pepper robot (or simulation mode)

## Installation

### 1. Clone and Setup

```bash
cd /home/darshan/Desktop/hmi-lab-scenario
```

### 2. Install Pose Estimation Dependencies

```bash
cd fitbot
pip install -r requirements.txt
```

### 3. Start Docker Containers

```bash
cd node-red-standalone
docker compose -f docker-compose_pepper.yml up
```

### 4. Import FITBOT Flow to Node-RED

1. Open Node-RED at http://localhost:1880
2. Click the hamburger menu (☰) → Import
3. Select "Clipboard" tab
4. Copy contents of `fitbot/fitbot_flow.json`
5. Click Import → Deploy

## Usage

### Running FITBOT

1. **Start the Node-RED flow:**
   - Open http://localhost:1880
   - Click the red Deploy button
   - Click the button on the Start node to begin

2. **Start Pose Estimation:**

   **Option A: Using Pepper's Camera (Direct Connection)**
   ```bash
   cd fitbot
   python pose_estimation_pepper.py --pepper-ip 192.168.1.100 --exercise squat --show-window
   ```

   **Option B: Using Local Webcam**
   ```bash
   cd fitbot
   python pose_estimation.py --exercise squat
   ```

### Pose Estimation Scripts

| Script | Camera Source | Connection Method | Use Case |
|--------|--------------|-------------------|----------|
| `pose_estimation_pepper.py` | Pepper's head camera | Direct NAOqi SDK | Production - robot sees user directly |
| `pose_estimation.py` | Local webcam | OpenCV | Testing/development |

### Prerequisites for Pepper Camera

**NAOqi SDK Installation:**
- Download and install the NAOqi Python SDK from SoftBank Robotics
- The `qi` library must be available in your Python environment
- Ensure your computer can connect to Pepper's network

**Network Setup:**
- Pepper robot must be on the same network as your computer
- Know Pepper's IP address (default: 192.168.1.100 or similar)
- Port 9559 must be accessible

### Command Line Options

**pose_estimation_pepper.py:**
```bash
--pepper-ip      # Pepper robot IP address (default: 192.168.1.100)
--pepper-port    # NAOqi port (default: 9559)
--mqtt-broker    # MQTT broker address
--mqtt-port      # MQTT port
--exercise       # Exercise type: squat or row
--show-window    # Show OpenCV window with pose overlay
```

**pose_estimation.py:**
```bash
--camera         # Camera index (default: 0)
--mqtt-broker    # MQTT broker address
--mqtt-port      # MQTT port
--exercise       # Exercise type: squat or row
```

### Command Line Options

**pose_estimation_pepper.py:**
```bash
--middleware-url   # Pepper middleware URL (default: http://172.30.36.139:5000)
--mqtt-broker      # MQTT broker address (default: 172.30.36.139)
--mqtt-port        # MQTT port (default: 1884)
--exercise         # Exercise type: squat or row
--use-stream       # Use video stream instead of single images
--show-window      # Show OpenCV window with pose overlay
```

**pose_estimation.py:**
```bash
--camera           # Camera index (default: 0)
--mqtt-broker      # MQTT broker address
--mqtt-port        # MQTT port
--exercise         # Exercise type: squat or row
```

### Keyboard Controls (Pose Estimation)

| Key | Action |
|-----|--------|
| `s` | Start squat tracking |
| `r` | Start row tracking |
| `p` | Pause/Stop tracking |
| `c` | Reset rep count |
| `q` | Quit |

### MQTT Topics

The pose estimation communicates via MQTT:

| Topic | Description |
|-------|-------------|
| `fitbot/rep_count` | Current rep count |
| `fitbot/form_feedback` | Form correction feedback |
| `fitbot/exercise_status` | Exercise start/stop status |
| `fitbot/command` | Commands from Node-RED |

## Supported Exercises

### 1. Body Weight Squats
- **Form checks:**
  - Knee tracking over toes
  - Squat depth (hips below knees)
  - Back angle (not leaning too far forward)

### 2. Dumbbell Rows
- **Form checks:**
  - Elbow position (close to body)
  - Back flatness
  - Full range of motion

## Project Structure

```
hmi-lab-scenario/
├── fitbot/
│   ├── pose_estimation.py        # MediaPipe pose tracking (webcam)
│   ├── pose_estimation_pepper.py # MediaPipe pose tracking (Pepper camera)
│   ├── fitbot_flow.json          # Node-RED flow (import this)
│   ├── requirements.txt          # Python dependencies
│   └── README.md                 # This file
├── node-red-standalone/
│   ├── docker-compose_pepper.yml
│   ├── node-red/
│   │   └── data/
│   │       └── start             # Your current flow
│   └── pepper-middleware/
├── pepper-middleware/
│   └── rest-server/
│       └── package/
│           └── endpoints/
│               └── robot/
│                   └── camera.py # Camera endpoint for pose estimation
└── FITBOT - Lab Scenario Group Proposal.pdf
```

## Troubleshooting

### Pose estimation not detecting poses
- Ensure good lighting
- Stand at least 1.5m from the camera
- Wear contrasting clothes to background

### Recent improvements
- **Pose-tracker robustness:** smoothing, phase debouncing, and per-rep score aggregation were added to reduce double-counts and stabilize form scores. Tune `phase_dwell_frames` and `min_rep_interval` in the scripts to adapt sensitivity.

### MQTT connection failed
- Check that mosquitto container is running:
  ```bash
  docker ps | grep mosquitto
  ```
- Default broker is at `localhost:1883`

### Node-RED flow not working
- Check Pepper connection status at http://localhost:5000
- Verify all nodes are properly connected
- Check the debug panel for errors

## Team Members

- Darshan Dinesh Shah
- Lokeshwar Nareshkumar Jakhar
- Zufrakhatun Mohmedzuber Master

## Research Study Design

### Conditions
1. **Video-only baseline:** Watch demo, then exercise without feedback
2. **FITBOT coaching:** Demo + real-time rep counting, posture cues, and motivational gestures

### Metrics
- Number of correct reps
- Rep count accuracy
- Form corrections given
- Subjective ratings (safety, clarity, trust, motivation)

## Safety Features

- Light loads only
- Emergency stop phrase support
- "Quiet coach" mode (tablet text instead of speech)
- Immediate stop on discomfort
