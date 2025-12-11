#!/usr/bin/env python3
"""
MQTT-controlled Pose Estimation Viewer Controller
Listens to MQTT commands from Node-RED to start/stop the pose viewer on the host machine
"""

import os
import signal
import subprocess
import sys
import json
from pathlib import Path

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("ERROR: paho-mqtt not installed. Run: pip install paho-mqtt")
    sys.exit(1)

# Configuration
MQTT_BROKER = "172.30.36.139"  # MQTT broker IP
MQTT_PORT = 1884
MQTT_TOPIC = "fitbot/pose_viewer/command"

# Paths
SCRIPT_DIR = Path(__file__).parent
PYTHON_VENV = Path("/home/darshan/Desktop/hmi-lab-scenario/node-red-standalone/.venv/bin/python")
POSE_SCRIPT = SCRIPT_DIR / "pose_estimation_pepper.py"

# Global process handle
viewer_process = None

def start_viewer(pepper_ip="salt.hcr-lab", exercise="squat"):
    """Start the pose estimation viewer"""
    global viewer_process
    
    # Kill any existing viewer
    stop_viewer()
    
    print(f"Starting pose viewer with Pepper IP: {pepper_ip}, Exercise: {exercise}")
    
    # Start the viewer process
    env = os.environ.copy()
    env["DISPLAY"] = ":0"
    
    try:
        viewer_process = subprocess.Popen(
            [str(PYTHON_VENV), str(POSE_SCRIPT), "--pepper-ip", pepper_ip, "--exercise", exercise],
            env=env,
            cwd=str(SCRIPT_DIR)
        )
        print(f"✓ Pose viewer started (PID: {viewer_process.pid})")
        return True
    except Exception as e:
        print(f"✗ Failed to start pose viewer: {e}")
        return False

def stop_viewer():
    """Stop the pose estimation viewer"""
    global viewer_process
    
    # Kill by process handle
    if viewer_process:
        try:
            viewer_process.terminate()
            viewer_process.wait(timeout=5)
            print(f"✓ Pose viewer stopped (PID: {viewer_process.pid})")
        except:
            try:
                viewer_process.kill()
            except:
                pass
        viewer_process = None
    
    # Also kill any running instances by name
    try:
        subprocess.run(
            ["pkill", "-f", "pose_estimation_pepper.py"],
            stderr=subprocess.DEVNULL
        )
    except:
        pass

def on_connect(client, userdata, flags, rc):
    """Callback when connected to MQTT broker"""
    if rc == 0:
        print(f"✓ Connected to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}")
        client.subscribe(MQTT_TOPIC)
        print(f"✓ Subscribed to topic: {MQTT_TOPIC}")
    else:
        print(f"✗ Failed to connect to MQTT broker (code: {rc})")

def on_message(client, userdata, msg):
    """Callback when MQTT message received"""
    try:
        payload = msg.payload.decode('utf-8')
        print(f"Received command: {payload}")
        
        # Parse JSON payload
        try:
            data = json.loads(payload)
            command = data.get("command", payload)
            pepper_ip = data.get("pepper_ip", "salt.hcr-lab")
            exercise = data.get("exercise", "squat")
        except json.JSONDecodeError:
            command = payload
            pepper_ip = "salt.hcr-lab"
            exercise = "squat"
        
        # Execute command
        if command == "start":
            start_viewer(pepper_ip, exercise)
        elif command == "stop":
            stop_viewer()
        else:
            print(f"Unknown command: {command}")
            
    except Exception as e:
        print(f"Error processing message: {e}")

def on_disconnect(client, userdata, rc):
    """Callback when disconnected from MQTT broker"""
    if rc != 0:
        print(f"✗ Unexpected disconnect from MQTT broker (code: {rc})")

def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully"""
    print("\n⚠ Shutting down...")
    stop_viewer()
    sys.exit(0)

def main():
    """Main entry point"""
    print("=" * 60)
    print("FITBOT Pose Viewer MQTT Controller")
    print("=" * 60)
    print(f"MQTT Broker: {MQTT_BROKER}:{MQTT_PORT}")
    print(f"Command Topic: {MQTT_TOPIC}")
    print(f"Python: {PYTHON_VENV}")
    print(f"Script: {POSE_SCRIPT}")
    print("=" * 60)
    
    # Register signal handler
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Create MQTT client
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect
    
    # Connect to broker
    try:
        print(f"Connecting to MQTT broker...")
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
    except Exception as e:
        print(f"✗ Failed to connect to MQTT broker: {e}")
        sys.exit(1)
    
    # Start loop
    print("✓ MQTT Controller ready. Waiting for commands...")
    print("  Commands: {\"command\": \"start\", \"pepper_ip\": \"salt.hcr-lab\"}")
    print("           {\"command\": \"stop\"}")
    client.loop_forever()

if __name__ == "__main__":
    main()
