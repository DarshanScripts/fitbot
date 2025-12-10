#!/usr/bin/env python3
"""
FITBOT Safety and Emergency Manager Module
"""
import paho.mqtt.client as mqtt
import json
import time
import sys
import os
import signal
import logging
from typing import Dict, Any, Optional

# configure minimal logging
logging.basicConfig(level=logging.INFO)

# --- MQTT Configuration --- (unchanged from v01)
MQTT_BROKER = "172.30.36.139"
MQTT_PORT = 1884
MQTT_TOPIC_COMMAND = "fitbot/command"
MQTT_TOPIC_POSE_STATUS = "fitbot/pose_status_realtime"
MQTT_TOPIC_SAFETY_HALT = "fitbot/safety_halt"

STRUGGLE_SCORE_THRESHOLD = 30.0
STRUGGLE_DURATION_SECONDS = 1.5

class SafetyManager:
    def __init__(self, mqtt_broker: str = MQTT_BROKER, mqtt_port: int = MQTT_PORT):
        self.emergency_stop_triggered = False
        self.struggle_start_time: Optional[float] = None

        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        
        try:
            self.client.connect(mqtt_broker, mqtt_port, 60)
            self.client.loop_start()
            logging.info("SafetyManager connected to MQTT broker at %s:%s", mqtt_broker, mqtt_port)
        except Exception as e:
            logging.error("FATAL: Could not connect to MQTT broker: %s", e)
            sys.exit(1)

    def _on_connect(self, client, userdata, flags, rc):
        logging.info("Connected with result code %s", rc)
        client.subscribe(MQTT_TOPIC_COMMAND)
        client.subscribe(MQTT_TOPIC_POSE_STATUS)
        
    def _on_message(self, client, userdata, msg):
        try:
            raw_payload = msg.payload
            if isinstance(raw_payload, bytes):
                payload_obj = json.loads(raw_payload.decode())
            else:
                # If it's not bytes, try json loads after converting to string
                payload_obj = json.loads(str(raw_payload))
            topic = msg.topic
        except (json.JSONDecodeError, TypeError, ValueError) as err:
            logging.warning("Invalid JSON received on %s: %s", msg.topic, err)
            return

        if not isinstance(payload_obj, dict):
            logging.warning("Payload received on %s is not a dict - ignoring", msg.topic)
            return

        if self.emergency_stop_triggered:
            return

        if topic == MQTT_TOPIC_COMMAND:
            if payload_obj.get("action") == "stop":
                logging.info("[SAFETY] Received explicit stop command from FITBOT flow.")
                self.emergency_halt("Voice command ('Emergency Stop' phrase)")

        elif topic == MQTT_TOPIC_POSE_STATUS:
            self._check_load_safety(payload_obj)

    def _check_load_safety(self, data: Dict[str, Any]):
        current_time = time.time()
        score = data.get("current_rep_score", 100.0)
        if score < STRUGGLE_SCORE_THRESHOLD:
            if self.struggle_start_time is None:
                self.struggle_start_time = current_time
            elif current_time - self.struggle_start_time >= STRUGGLE_DURATION_SECONDS:
                logging.info("[SAFETY] Form score %.1f sustained below %s for %ss.", score, STRUGGLE_SCORE_THRESHOLD, STRUGGLE_DURATION_SECONDS)
                self.emergency_halt("Sustained dangerously low form score (Light Load Violation)")
        else:
            self.struggle_start_time = None

    def emergency_halt(self, reason: str):
        if self.emergency_stop_triggered:
            return
        self.emergency_stop_triggered = True
        logging.error("!!! EMERGENCY HALT TRIGGERED !!! REASON: %s", reason)
        halt_message = { "action": "SYSTEM_HALT", "reason": reason, "timestamp": time.time() }
        self.client.publish(MQTT_TOPIC_SAFETY_HALT, json.dumps(halt_message), qos=2, retain=True)
        logging.info("Published SYSTEM_HALT to %s", MQTT_TOPIC_SAFETY_HALT)
        logging.info("SafetyManager shutting down its listener.")
        self.cleanup()

    def cleanup(self):
        self.client.loop_stop()
        self.client.disconnect()
        logging.info("SafetyManager cleanup complete.")

def main():
    manager = SafetyManager()
    try:
        while not manager.emergency_stop_triggered:
            time.sleep(1)
    except KeyboardInterrupt:
        logging.info("SafetyManager manually interrupted.")
    finally:
        manager.cleanup()

if __name__ == "__main__":
    main()