#!/bin/bash
# Start MQTT controller in user session with proper display access

cd /home/darshan/Desktop/hmi-lab-scenario/fitbot

# Activate virtual environment
source /home/darshan/Desktop/hmi-lab-scenario/node-red-standalone/.venv/bin/activate

# Run the controller
python mqtt_pose_controller.py
