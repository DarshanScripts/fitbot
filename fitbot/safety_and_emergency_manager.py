#!/usr/bin/env python3
"""
FITBOT Safety and Emergency Manager Module
"""
import argparse
import paho.mqtt.client as mqtt
import json
import time
import sys
import os
import signal
import logging
from threading import Thread
from typing import Dict, Any, Optional

logging.basicConfig(level=logging.INFO)

MQTT_BROKER = os.getenv("MQTT_BROKER", "172.30.36.139")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1884"))
MQTT_TOPIC_COMMAND = os.getenv("MQTT_TOPIC_COMMAND", "fitbot/command")
MQTT_TOPIC_POSE_STATUS = os.getenv("MQTT_TOPIC_POSE_STATUS", "fitbot/pose_status_realtime")
MQTT_TOPIC_SAFETY_HALT = os.getenv("MQTT_TOPIC_SAFETY_HALT", "fitbot/safety_halt")

POSE_PID_FILE = os.getenv("POSE_PID_FILE", "/var/run/pose_estimation.pid")

STRUGGLE_SCORE_THRESHOLD = float(os.getenv("STRUGGLE_SCORE_THRESHOLD", "30.0"))
STRUGGLE_DURATION_SECONDS = float(os.getenv("STRUGGLE_DURATION_SECONDS", "1.5"))

def simulate_producer(broker: str, port: int, topic: str, duration_s: float = 3.0):
    client = mqtt.Client()
    client.connect(broker, port, 60)
    client.loop_start()
    payloads = [
        {"current_rep_score": 95.0, "timestamp": time.time()},
        {"current_rep_score": 25.0, "timestamp": time.time()},
        {"current_rep_score": 20.0, "timestamp": time.time()},
        {"current_rep_score": 99.0, "timestamp": time.time()},
    ]
    for p in payloads:
        p["timestamp"] = time.time()
        client.publish(topic, json.dumps(p), qos=0)
        time.sleep(duration_s / max(1, len(payloads)))
    client.loop_stop()
    client.disconnect()

class SafetyManager:
    def __init__(self, mqtt_broker: str = MQTT_BROKER, mqtt_port: int = MQTT_PORT):
        self.emergency_stop_triggered = False
        self.struggle_start_time: Optional[float] = None
        self._reconnect_delay = 1
        self.metrics = {
            "messages_processed": 0,
            "pose_updates_processed": 0,
            "command_messages": 0,
            "emergency_halts": 0,
        }
        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        try:
            self.client.connect(mqtt_broker, mqtt_port, 60)
            self.client.loop_start()
            logging.info("SafetyManager connected to MQTT broker at %s:%s", mqtt_broker, mqtt_port)
        except Exception as e:
            logging.error("FATAL: Could not connect to MQTT broker: %s", e)
            sys.exit(1)

    def _stop_local_pose_process(self):
        try:
            if os.path.exists(POSE_PID_FILE):
                with open(POSE_PID_FILE) as f:
                    pid_str = f.read().strip()
                pid = int(pid_str)
                logging.info("Attempting to stop local pose process PID=%s", pid)
                try:
                    os.kill(pid, signal.SIGTERM)
                    logging.info("Sent SIGTERM to PID %s", pid)
                    time.sleep(0.5)
                    try:
                        os.kill(pid, 0)
                        logging.warning("Process still running; sending SIGKILL to %s", pid)
                        os.kill(pid, signal.SIGKILL)
                    except OSError:
                        pass
                except PermissionError:
                    logging.warning("No permission to kill PID %s; skipping stop attempt", pid)
        except FileNotFoundError:
            logging.debug("No PID file found at %s", POSE_PID_FILE)
        except Exception as e:
            logging.warning("Failed to stop local pose process: %s", e)

    def _on_connect(self, client, userdata, flags, rc):
        logging.info("Connected with result code %s", rc)
        client.subscribe(MQTT_TOPIC_COMMAND)
        client.subscribe(MQTT_TOPIC_POSE_STATUS)
        self._reconnect_delay = 1

    def _on_disconnect(self, client, userdata, rc):
        if self.emergency_stop_triggered:
            return
        logging.warning("MQTT disconnected with rc=%s; performing reconnect backoff", rc)
        delay = min(max(self._reconnect_delay, 1), 60)
        time.sleep(delay)
        try:
            client.reconnect()
            logging.info("Reconnected to MQTT broker")
            self._reconnect_delay = 1
        except Exception:
            self._reconnect_delay *= 2
            logging.warning("Reconnect attempt failed; next delay=%s", self._reconnect_delay)

    def _on_message(self, client, userdata, msg):
        self.metrics["messages_processed"] += 1
        try:
            raw_payload = msg.payload
            if isinstance(raw_payload, bytes):
                payload_obj = json.loads(raw_payload.decode())
            else:
                payload_obj = json.loads(str(raw_payload))
            topic = msg.topic
        except (json.JSONDecodeError, TypeError, ValueError) as err:
            logging.warning("Invalid JSON received on %s: %s", msg.topic, err)
            return

        if not isinstance(payload_obj, dict):
            logging.warning("Payload is not an object/dict - ignoring")
            return

        if self.emergency_stop_triggered:
            return

        if topic == MQTT_TOPIC_COMMAND:
            self.metrics["command_messages"] += 1
            if payload_obj.get("action") == "stop":
                logging.info("[SAFETY] Received explicit stop command from FITBOT flow.")
                self.emergency_halt("Voice command ('Emergency Stop' phrase)")
        elif topic == MQTT_TOPIC_POSE_STATUS:
            self.metrics["pose_updates_processed"] += 1
            self._check_load_safety(payload_obj)

    def _get_numeric_score(self, raw) -> float:
        try:
            if raw is None:
                return 100.0
            return float(raw)
        except (TypeError, ValueError):
            logging.warning("Invalid current_rep_score value: %r - defaulting to 100.0", raw)
            return 100.0

    def _check_load_safety(self, data: Dict[str, Any]):
        current_time = time.time()
        raw_score = data.get("current_rep_score", None)
        score = self._get_numeric_score(raw_score)
        if score < STRUGGLE_SCORE_THRESHOLD:
            if self.struggle_start_time is None:
                self.struggle_start_time = current_time
            elif current_time - self.struggle_start_time >= STRUGGLE_DURATION_SECONDS:
                logging.info("[SAFETY] Form score %.1f sustained below threshold; trigger halt", score)
                self.emergency_halt("Sustained dangerously low form score (Light Load Violation)")
        else:
            self.struggle_start_time = None

    def emergency_halt(self, reason: str):
        if self.emergency_stop_triggered:
            return
        self.emergency_stop_triggered = True
        self.metrics["emergency_halts"] += 1
        logging.error("!!! EMERGENCY HALT TRIGGERED !!! REASON: %s", reason)
        halt_message = {"action": "SYSTEM_HALT", "reason": reason, "timestamp": time.time()}
        info = self.client.publish(MQTT_TOPIC_SAFETY_HALT, json.dumps(halt_message), qos=2, retain=True)
        try:
            info.wait_for_publish(timeout=2)
        except Exception:
            logging.warning("Publish did not confirm within timeout; continuing shutdown")
        logging.info("Published SYSTEM_HALT to %s", MQTT_TOPIC_SAFETY_HALT)
        self._stop_local_pose_process()
        logging.info("SafetyManager shutting down its listener.")
        self.cleanup()

    def cleanup(self):
        logging.info("SafetyManager metrics summary: %s", self.metrics)
        self.client.loop_stop()
        self.client.disconnect()
        logging.info("SafetyManager cleanup complete.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate", action="store_true", help="Run a simulation producer to test halts")
    args = parser.parse_args()

    manager = SafetyManager()
    
    if args.simulate:
        t = Thread(target=simulate_producer, args=(MQTT_BROKER, MQTT_PORT, MQTT_TOPIC_POSE_STATUS))
        t.start()

    try:
        while not manager.emergency_stop_triggered:
            time.sleep(1)
    except KeyboardInterrupt:
        logging.info("SafetyManager manually interrupted.")
    finally:
        manager.cleanup()

if __name__ == "__main__":
    main()