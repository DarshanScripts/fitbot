# HMI Lab Scenario - FITBOT

A social, vision-enabled coaching robot that provides real-time, individualized guidance to help people exercise safely and effectively, built on Node-(RED)² robotics framework with Pepper robot platform.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
  - [Clone and Setup](#1-clone-and-setup)
  - [Initialize Middleware](#2-initialize-middleware)
  - [Install Dependencies](#3-install-dependencies)
  - [Build Docker Containers](#4-build-docker-containers)
  - [Start Docker Containers](#5-start-docker-containers)
  - [Import FITBOT Flow](#6-import-fitbot-flow-to-node-red)
- [Usage](#usage)
  - [Running FITBOT](#running-fitbot)
  - [Pose Estimation Scripts](#pose-estimation-scripts)
  - [Command Line Options](#command-line-options)
  - [Keyboard Controls](#keyboard-controls)
  - [MQTT Topics](#mqtt-topics)
- [Supported Exercises](#supported-exercises)
- [Project Structure](#project-structure)
- [Node-RED Usage](#node-red-usage)
  - [About Nodes](#about-nodes)
  - [Available Node List](#available-node-list)
- [Resources](#resources)
- [Research Study Design](#research-study-design)
- [Troubleshooting](#troubleshooting)
- [Team Members](#team-members)
- [License](#license)

## Overview

**FITBOT** is a fitness instructor robot that combines the power of Node-(RED)² robotics framework with real-time pose estimation to provide personalized exercise coaching. The system:

- **Greets users** and asks about their fitness goals
- **Shows demo instructions** on Pepper's tablet
- **Coaches during exercises** - counts reps and checks form using MediaPipe
- **Provides motivation** via voice and gestures
- **Logs progress** for session summaries

Built on **Node-(RED)²**, a Node-RED-based Robotics Empowerment Designer that enables even untrained users to easily create and configure scenarios for robots using a low-code visual programming environment.

## Architecture

### FITBOT System Architecture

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

### Pose Estimation Flow

```
Pepper Camera ──► MediaPipe Pose Detection ──► Angle Calculation ──► Analyze Movement
                                                                             │
                                                                             ├──► Squats ──► Hip Angle Analysis
                                                                             │
                                                                             └──► Rows ──► Elbow Angle Analysis
                                                                                      │
                                                                                      ▼
                                                     Repetition Counter ──► MQTT Publisher ──► Voice Feedback
```

### Docker Host Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                      Docker Host                              │
│  ┌────────────────┐  ┌──────────────┐  ┌─────────────────┐  │
│  │  REST-Server   │  │  Node-RED    │  │   Mosquitto     │  │
│  │  (Flask WSGI)  │  │  (Frontend)  │  │  (MQTT Broker)  │  │
│  │  Port: 5000    │  │  Port: 1880  │  │  Port: 1883     │  │
│  └────────────────┘  └──────────────┘  └─────────────────┘  │
│         │                    │                    │           │
│         └────────────────────┴────────────────────┘           │
│                              │                                │
└──────────────────────────────┼────────────────────────────────┘
                               │
                               ▼
                      ┌────────────────┐
                      │  Pepper Robot  │
                      │  (NAOqi 2.5.x) │
                      └────────────────┘
```

## Prerequisites

### Hardware & Software
- **Pepper robot** running NAOqi 2.5.10.7 (QiSDK [NAOqi 2.9] is **not** supported)
- **Ubuntu 22.04/Debian Bullseye** (other flavours may work but weren't tested)
- **Webcam** (for pose tracking)
- **Python 3.8+** (for pose estimation)

### Required Software
- **Docker Engine** - [Installation Guide](https://docs.docker.com/engine/install/ubuntu/)
- **Docker Post-installation Steps** - [Setup Guide](https://docs.docker.com/engine/install/linux-postinstall/)
- **Docker Compose**

### Network Requirements
- Pepper robot must be on the same network as your computer
- Port 9559 must be accessible for NAOqi
- Ports 1880 (Node-RED), 5000 (Flask), 1883 (MQTT) available

### Important Limitations
This project uses the official [Python bindings](https://github.com/aldebaran/libqi-python) from Aldebaran to control the robot. These bindings currently:
- Provide Python wheels only for x86-based systems
- Support up to Python 3.10
- **Do not work on Windows or ARM-based systems** (newer Macs, Raspberry Pi)

> **Security Note**: This project is still in early stages and should **ONLY** be used in secure local networks. It should **NEVER** be accessible on public networks.

## Installation

### 1. Clone and Setup

```bash
cd /home/darshan/Desktop
git clone <repository-url> hmi-lab-scenario
cd hmi-lab-scenario
```

### 2. Initialize Middleware

Initialize the Pepper middleware submodule:

```bash
cd node-red-standalone
git submodule init
git submodule add https://github.com/Robotics-Empowerment-Designer/pepper-middleware.git pepper-middleware
```

Or using SSH:

```bash
git submodule add git@github.com:Robotics-Empowerment-Designer/pepper-middleware.git pepper-middleware
```

### 3. Install Dependencies

Install Python dependencies for pose estimation:

```bash
cd ../fitbot
pip install -r requirements.txt
```

**Key Dependencies:**
- MediaPipe - Real-time pose estimation
- OpenCV - Computer vision and video processing
- paho-mqtt - MQTT communication
- numpy - Numerical computations

### 4. Build Docker Containers

Navigate back to the node-red-standalone directory and build all containers:

```bash
cd ../node-red-standalone
./buildAll.sh
```

This script will:
- Prompt you to set environment variables for the robot
- Build all necessary Docker images
- Create the .env configuration file
- **Important**: Make sure to adjust `ROBOT_IP_PEPPER` to your Pepper's IP address

You can check the build was successful:

```bash
docker container ls
docker image ls
```

### 5. Start Docker Containers

Start the Pepper-specific compose configuration:

```bash
docker compose -f docker-compose_pepper.yml up
```

**Other Available Configurations:**
```bash
# Sawyer only
docker compose -f docker-compose_sawyer.yml up 

# Temi only
docker compose -f docker-compose_temi.yml up 

# Multiple robots
docker compose -f docker-compose_sawyer_pepper.yml up
docker compose -f docker-compose_temi_pepper.yml up   
docker compose -f docker-compose_temi_sawyer_pepper.yml up 
```

> **Note**: Currently, the Pepper nodes are necessary to start Node-RED² successfully, even if you're not using the robot.

**Verify the connection:**
- Node-RED should be accessible at [http://localhost:1880](http://localhost:1880)
- Debug page at [http://localhost:5000](http://localhost:5000) should show `Connection type: Real robot`
- If it shows `Connection type: disconnected`, see [Troubleshooting](#troubleshooting)

### 6. Import FITBOT Flow to Node-RED

1. Open Node-RED at [http://localhost:1880](http://localhost:1880)
2. Click the hamburger menu (☰) → Import
3. Select "Clipboard" tab
4. Copy contents of `fitbot/fitbot_flow.json`
5. Click Import → Deploy (red button in top-right corner)

## Usage

### Running FITBOT

#### Step 1: Start the Node-RED Flow

1. Open [http://localhost:1880](http://localhost:1880)
2. Ensure the flow is deployed (click red "Deploy" button if needed)
3. Click the button on the **Start** node to begin the FITBOT scenario

#### Step 2: Start Pose Estimation

**Option A: Using Pepper's Camera (Recommended for Production)**

```bash
cd fitbot
python pose_estimation_pepper.py --pepper-ip 192.168.1.100 --exercise squat --show-window
```

**Option B: Using Local Webcam (Testing/Development)**

```bash
cd fitbot
python pose_estimation.py --exercise squat
```

**Quick Start Script:**
```bash
cd /home/darshan/Desktop/hmi-lab-scenario/fitbot && python mqtt_pose_controller.py
```

### Pose Estimation Scripts

| Script | Camera Source | Connection Method | Use Case |
|--------|--------------|-------------------|----------|
| `pose_estimation_pepper.py` | Pepper's head camera | Direct NAOqi SDK | Production - robot sees user directly |
| `pose_estimation.py` | Local webcam | OpenCV | Testing/development |
| `mqtt_pose_controller.py` | Configurable | MQTT-controlled | Main controller with full features |

### Command Line Options

#### pose_estimation_pepper.py

```bash
python pose_estimation_pepper.py [OPTIONS]

Options:
  --pepper-ip TEXT       Pepper robot IP address (default: 192.168.1.100)
  --pepper-port INT      NAOqi port (default: 9559)
  --mqtt-broker TEXT     MQTT broker address (default: localhost)
  --mqtt-port INT        MQTT port (default: 1883)
  --exercise TEXT        Exercise type: squat or row (default: squat)
  --show-window          Show OpenCV window with pose overlay
  --middleware-url TEXT  Pepper middleware URL (default: http://172.30.36.139:5000)
  --use-stream           Use video stream instead of single images
```

#### pose_estimation.py

```bash
python pose_estimation.py [OPTIONS]

Options:
  --camera INT          Camera index (default: 0)
  --mqtt-broker TEXT    MQTT broker address (default: localhost)
  --mqtt-port INT       MQTT port (default: 1883)
  --exercise TEXT       Exercise type: squat or row (default: squat)
```

### Keyboard Controls

When running pose estimation with `--show-window`:

| Key | Action |
|-----|--------|
| `s` | Start squat tracking |
| `r` | Start row tracking |
| `p` | Pause/Stop tracking |
| `c` | Reset rep count |
| `q` | Quit application |

### MQTT Topics

The pose estimation system communicates via MQTT on these topics:

| Topic | Direction | Description | Payload Example |
|-------|-----------|-------------|-----------------|
| `fitbot/rep_count` | Publish | Current repetition count | `{"count": 8, "exercise": "squat"}` |
| `fitbot/form_feedback` | Publish | Form correction feedback | `{"feedback": "Keep knees aligned", "score": 0.85}` |
| `fitbot/exercise_status` | Publish | Exercise start/stop status | `{"status": "active", "phase": "down"}` |
| `fitbot/command` | Subscribe | Commands from Node-RED | `{"command": "start", "exercise": "squat"}` |

## Supported Exercises

### 1. Body Weight Squats

**Form Checks:**
- **Knee tracking** - Knees should track over toes, not cave inward
- **Squat depth** - Hips should drop below knee level
- **Back angle** - Torso should not lean too far forward
- **Balance** - Weight should be centered

**Detection Method:**
- Hip angle analysis (threshold-based phase detection)
- Knee-to-ankle alignment tracking
- Spine angle measurement

### 2. Dumbbell Rows

**Form Checks:**
- **Elbow position** - Elbow should stay close to body
- **Back flatness** - Back should remain straight and horizontal
- **Range of motion** - Full extension and contraction
- **Torso stability** - Minimal rotation

**Detection Method:**
- Elbow angle analysis
- Shoulder-to-hip angle measurement
- Wrist trajectory tracking

### Recent Improvements

**Pose Tracker Robustness:** Smoothing, phase debouncing, and per-rep score aggregation have been added to reduce double-counts and stabilize form scores. 

**Tunable Parameters:**
- `phase_dwell_frames` - Number of consecutive frames required to confirm phase change
- `min_rep_interval` - Minimum time between reps to prevent double-counting

Adjust these in the scripts to adapt sensitivity to your environment.

## Project Structure

```
hmi-lab-scenario/
├── README.md                          # This file
├── resources/
│   ├── README.md                      # Resources documentation
│   └── FITBOT - Lab Scenario Group Proposal.pdf
├── fitbot/
│   ├── pose_estimation.py             # MediaPipe pose tracking (webcam)
│   ├── pose_estimation_pepper.py      # MediaPipe pose tracking (Pepper camera)
│   ├── mqtt_pose_controller.py        # Main MQTT-controlled pose controller
│   ├── fitbot_flow.json               # Node-RED flow (import this)
│   ├── requirements.txt               # Python dependencies
│   ├── install_mqtt_controller.sh     # Service installation script
│   ├── start_mqtt_controller.sh       # Service start script
│   ├── fitbot-mqtt-controller.service # Systemd service file
│   ├── showVideo.js                   # Video display utilities
│   └── node-red-standalone/
│       └── node-red/
│           └── data/
│               └── static/            # Static web assets
├── node-red-standalone/
│   ├── README.md                      # Node-RED² documentation
│   ├── docker-compose_pepper.yml      # Pepper-specific compose file
│   ├── docker-compose_sawyer.yml      # Sawyer robot compose file
│   ├── docker-compose_temi.yml        # Temi robot compose file
│   ├── buildAll.sh                    # Build all containers
│   ├── buildContainers.sh             # Build specific containers
│   ├── docker.sh                      # Docker utilities
│   ├── env_vars.sh                    # Environment variable setup
│   ├── make_env.sh                    # Environment configuration
│   ├── node-red/
│   │   ├── Dockerfile
│   │   ├── data/
│   │   │   ├── package.json
│   │   │   ├── settings.js            # Node-RED configuration
│   │   │   └── static/                # Web assets (gifs, images, videos)
│   │   └── nodes/
│   │       ├── base/                  # Base node functionality
│   │       ├── pepper/                # Pepper-specific nodes
│   │       ├── sawyer/                # Sawyer-specific nodes
│   │       └── temi/                  # Temi-specific nodes
│   ├── pepper-middleware/
│   │   ├── docker-compose.yml
│   │   ├── rest-server/
│   │   │   ├── app.py                 # Flask REST API
│   │   │   ├── Dockerfile
│   │   │   ├── requirements.txt
│   │   │   └── package/
│   │   │       └── endpoints/
│   │   │           └── robot/
│   │   │               └── camera.py  # Camera endpoint
│   │   ├── pepper/
│   │   │   └── pepper.py              # Pepper robot control
│   │   └── mosquitto/                 # MQTT broker config
│   ├── mosquitto/
│   │   └── config/
│   │       └── mosquitto.conf         # MQTT broker configuration
│   ├── mdns/
│   │   ├── Dockerfile
│   │   └── mdns.py                    # mDNS service discovery
│   └── steroids-control/
│       ├── server.js                  # Control server
│       ├── package.json
│       └── public/
│           └── index.html             # Control interface
└── images/                            # Documentation images
```

## Node-RED Usage

Node-(RED)² provides a visual programming interface specifically designed for robotics scenarios. Unlike traditional Node-RED's event-based approach, flows must have defined start and end points.

### Creating a Flow

1. **Open Node-RED** at [http://localhost:1880](http://localhost:1880)
2. **Drag a Start node** from the palette to the workspace
3. **Drag a Stop node** to define the end of your flow
4. **Add robot action nodes** between start and stop
5. **Wire nodes together** using the grey connectors
6. **Configure nodes** by double-clicking them
7. **Deploy** your scenario (red button in top-right)
8. **Start the flow** by clicking the button on the Start node

### About Nodes

- **Every robot has its own nodes** and must be controlled with only its own nodes
- **Every flow needs exactly one Start node** and **at least one Stop node**
- **Alternative**: Use Inject node as start point and Debug node as end point
- **Sawyer specific**: Sawyer requires an Initialization node after its first action

### Available Node List

**Pepper Nodes:**
- Start / Stop - Flow control
- Say - Text-to-speech
- Animated Say - Speech with gestures
- Show Image - Display on tablet
- Show Website - Load webpage on tablet
- Play Animation - Execute robot animations
- Move - Basic movement commands
- Set Posture - Body positioning
- Listen - Speech recognition
- Wait - Delay execution

**Base Nodes:**
- Config - Robot configuration
- Connection Status - Monitor robot connectivity
- Event Publisher/Subscriber - Event handling
- Formatter - Data formatting
- Join - Merge multiple flows
- Wait - Timing control

Detailed documentation for each node is available in Node-RED by:
- **Hovering** over a node in the node list (short version)
- **Pressing Ctrl+G H** (detailed version)
- Viewing markdown files in `/node-red/nodes/<robot_name>/`

## Resources

### Key Resources

- **Project Proposal PDF:** [FITBOT - Lab Scenario Group Proposal.pdf](./resources/FITBOT%20-%20Lab%20Scenario%20Group%20Proposal.pdf)
- **Live Demo Video:** [Watch on YouTube](https://youtu.be/YOUR_VIDEO_ID)

## Research Study Design

### Study Conditions

1. **Video-only Baseline**
   - Participants watch demo video
   - Exercise without real-time feedback
   - No robot interaction

2. **FITBOT Coaching**
   - Interactive demo with robot
   - Real-time rep counting
   - Posture correction cues
   - Motivational gestures and speech

### Metrics

**Quantitative:**
- Number of correct reps performed
- Rep count accuracy (detected vs actual)
- Form corrections given per session
- Exercise duration
- Form quality scores per rep

**Qualitative:**
- Safety perception (Likert scale)
- Instruction clarity rating
- Trust in robot's guidance
- Motivation level
- User preference (video vs robot coach)

### Safety Features

- **Light loads only** - Maximum weight restrictions
- **Emergency stop support** - Voice command to halt
- **Quiet coach mode** - Text-only feedback on tablet (no speech)
- **Immediate stop on discomfort** - User can pause anytime
- **Form correction priority** - Safety over rep count

## Troubleshooting

### Pose Estimation Issues

**Problem: Poses not being detected**
- Ensure good, even lighting
- Stand at least 1.5m from the camera
- Wear contrasting clothes to background
- Ensure full body is visible in frame
- Check MediaPipe confidence thresholds in code

**Problem: Incorrect rep counting or double-counting**
- Adjust `phase_dwell_frames` parameter (increase for more stability)
- Modify `min_rep_interval` to increase minimum time between reps
- Check form quality thresholds
- Ensure consistent exercise motion

### MQTT Connection Issues

**Problem: MQTT connection failed**

Check Mosquitto container is running:
```bash
docker ps | grep mosquitto
```

Check MQTT broker logs:
```bash
docker logs <mosquitto-container-id>
```

Test MQTT connection:
```bash
mosquitto_pub -h localhost -p 1883 -t test -m "hello"
```

Default broker is at `localhost:1883`

### Node-RED Issues

**Problem: Flow not working**

1. Check Pepper connection status at [http://localhost:5000](http://localhost:5000)
2. Verify all nodes are properly wired
3. Check the debug panel for errors (bug icon in right sidebar)
4. Ensure flow is deployed (Deploy button should be greyed out)
5. Check `/pepper-middleware/rest-server/pepper.log` for detailed errors

**Problem: Robot doesn't respond**

1. **Is the robot switched on?** Verify power
2. **Check connection type** at debug page [http://localhost:5000](http://localhost:5000)
   - Should show `Connection type: Real robot`
   - If `Disconnected`, check network and IP configuration
3. **Verify network connectivity:**
   ```bash
   ping <pepper-ip>
   ping pepper.hcr-lab  # if using hostname
   ```
4. **Check robot IP** - Press button behind Pepper's tablet to display current IP
5. **Verify .env file** has correct `ROBOT_IP_PEPPER` value
6. **Ensure same network** - Both robot AND tablet must be on same network as Docker host
7. **For VMs** - Use network bridge instead of NAT

**Problem: Robot stops responding after some time**

This is likely caused by:
- **Network connection issues** - Check for latency or packet loss
- **libqi-python thread spawning** - Library tries to spawn new thread causing connection loss
  - **Solution**: Restart the Docker containers
  - Refresh Node-RED in your browser
  - Currently no automatic recovery (unrecoverable state)

### Docker Issues

**Problem: Ports already in use**

Docker containers persist after stopping. Remove them:

```bash
# Show current images and containers
docker image ls
docker container ls -a

# Force-remove containers
docker container rm --force <container_names>
docker container prune

# Force-remove images
docker image rm --force <image_names>
docker image prune

# Nuclear option - remove everything
docker system prune -a
```

**Problem: Cannot install on Windows or ARM**

This project requires x86-based Linux systems due to NAOqi Python binding limitations. It will **not work** on:
- Windows
- macOS (Apple Silicon / M1/M2/M3)
- Raspberry Pi
- Other ARM-based systems

**Solution**: Use an x86-based Linux VM or native Linux installation.

**Problem: Build failed**

Check log files and verify:
```bash
docker container ls
docker logs <container_name>
```

Ensure Docker post-installation steps completed:
```bash
docker run hello-world  # Should work without sudo
```

### Network Accessibility Check

**Verify robot is accessible:**
```bash
ping <IP-ADDRESS>
ping <HOSTNAME>

# Example for Pepper
ping pepper.hcr-lab
ping 192.168.1.100
```

### Getting Help

1. **Check log files:**
   - `/pepper-middleware/rest-server/pepper.log`
   - Docker container logs: `docker logs <container-name>`
   - Node-RED debug panel

2. **Verify configuration:**
   - `.env` file in `node-red-standalone/`
   - MQTT broker settings
   - Robot IP addresses

3. **Common file locations:**
   - Node-RED flows: `node-red/data/`
   - MQTT config: `mosquitto/config/mosquitto.conf`
   - REST server: `pepper-middleware/rest-server/`

## Team Members

- **Darshan Dinesh Shah**
- **Lokeshwar Nareshkumar Jakhar**
- **Zufrakhatun Mohmedzuber Master**

## Contributing

We welcome contributions! Whether it's:
- Bug fixes
- New features
- Additional robot support
- Documentation improvements
- Performance enhancements

Please create a pull request or open an issue.

See [CONTRIBUTING.md](node-red-standalone/CONTRIBUTING.md) for:
- How to create custom nodes
- Code style guidelines
- Pull request process
- Issue reporting

## License

This project is licensed under the Apache 2.0 License - see [LICENSE](node-red-standalone/LICENSE) for details.

### Acknowledgments

Built on top of:
- [Node-RED](https://nodered.org/) - Flow-based programming
- [Node-(RED)²](https://github.com/Robotics-Empowerment-Designer/node-red-standalone) - Robotics Empowerment Designer
- [MediaPipe](https://mediapipe.dev/) - Real-time pose estimation
- [libqi-python](https://github.com/aldebaran/libqi-python) - NAOqi Python bindings
- [Flask](https://github.com/pallets/flask/) - REST API framework

### Reference

This application was referenced in the paper:
> **Weike, M., Ruske, K., Gerndt, R. & Doernbach, T., 2024.** *Enabling Untrained Users to Shape Real-World Robot Behavior Using an Intuitive Visual Programming Tool in Human-Robot Interaction Scenarios*, in International Symposium on Technological Advances in Human-Robot Interaction.

---

**Last Updated:** December 12, 2025  
**Project Status:** Active Development  
**Node-RED Version:** Based on Node-RED 3.x  
**Tested on:** Ubuntu 22.04, Debian Bullseye  
**Pepper NAOqi Version:** 2.5.10.7
