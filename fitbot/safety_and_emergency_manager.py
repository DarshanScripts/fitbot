#!/usr/bin/env python3
"""
FITBOT Safety and Emergency Manager Module

Responsible for:
1. Listening for the voice-triggered 'emergency stop phrase' command from Node-RED.
2. Monitoring a high-frequency pose status stream for safety violations 
   (e.g., extremely low form score indicating struggle/injury).
3. Sending a critical SYSTEM_HALT command across the network when a safety breach occurs.
4. If running on the same machine, attempting to stop the pose estimation process.
"""

import paho.mqtt.client as mqtt
import json
import time
import sys
import os
import signal
from typing import Dict, Any

# --- MQTT Configuration ---
# Use the same configuration as the main pose estimation scripts
MQTT_BROKER = "172.30.36.139"
MQTT_PORT = 1884
MQTT_TOPIC_COMMAND = "fitbot/command"
MQTT_TOPIC_POSE_STATUS = "fitbot/pose_status_realtime"  # High-frequency topic for safety monitor
MQTT_TOPIC_SAFETY_HALT = "fitbot/safety_halt"          # Critical topic for system-wide stop

# --- Safety Thresholds ---
# A very low score sustained for a short duration could indicate a struggle/injury
# This simulates the "stop immediately if anything feels uncomfortable" safety.
STRUGGLE_SCORE_THRESHOLD = 30.0  # Form score below this is a red flag
STRUGGLE_DURATION_SECONDS = 1.5  # Time to sustain red flag score to trigger a halt

class SafetyManager:
    """
    Monitors for emergency stop commands and real-time safety breaches.
    """
    def __init__(self, mqtt_broker: str = MQTT_BROKER, mqtt_port: int = MQTT_PORT):
        
        # State tracking
        self.emergency_stop_triggered = False
        self.struggle_start_time: Optional[float] = None

        # MQTT setup
        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        
        try:
            self.client.connect(mqtt_broker, mqtt_port, 60)
            self.client.loop_start()
            print(f"SafetyManager connected to MQTT broker at {mqtt_broker}:{mqtt_port}")
        except Exception as e:
            print(f"FATAL: Could not connect to MQTT broker: {e}")
            sys.exit(1)

    def _on_connect(self, client, userdata, flags, rc):
        print(f"SafetyManager connected with result code {rc}")
        # Listen for explicit stop commands from the flow/user (emergency stop phrase)
        client.subscribe(MQTT_TOPIC_COMMAND)
        # Listen for high-frequency pose status updates
        client.subscribe(MQTT_TOPIC_POSE_STATUS)
        
    def _on_message(self, client, userdata, msg):
        try:
            payload: Dict[str, Any] = json.loads(msg.payload.decode())
            topic = msg.topic
        except json.JSONDecodeError:
            print(f"Warning: Invalid JSON received on {msg.topic}")
            return

        if self.emergency_stop_triggered:
            return # Ignore all messages if already halting

        if topic == MQTT_TOPIC_COMMAND:
            # Check for the explicit 'stop' action (triggered by 'Emergency Stop' phrase in Node-RED)
            if payload.get("action") == "stop":
                print("\n[SAFETY] Received explicit stop command from FITBOT flow.")
                self.emergency_halt("Voice command ('Emergency Stop' phrase)")

        elif topic == MQTT_TOPIC_POSE_STATUS:
            # Check for high-frequency safety breaches (simulating "light load" check)
            self._check_load_safety(payload)

    def _check_load_safety(self, data: Dict[str, Any]):
        """
        Monitors real-time pose status for signs of struggle or unsafe movement.
        """
        current_time = time.time()
        
        # Check if the pose status includes the real-time score
        score = data.get("current_rep_score", 100.0)
        
        if score < STRUGGLE_SCORE_THRESHOLD:
            if self.struggle_start_time is None:
                # Start timing the struggle
                self.struggle_start_time = current_time
            elif current_time - self.struggle_start_time >= STRUGGLE_DURATION_SECONDS:
                # Struggle has been sustained, trigger halt
                print(f"\n[SAFETY] Form score {score:.1f}% sustained below {STRUGGLE_SCORE_THRESHOLD}% for {STRUGGLE_DURATION_SECONDS}s.")
                self.emergency_halt("Sustained dangerously low form score (Light Load Violation)")
        else:
            # Form is acceptable again, reset timer
            self.struggle_start_time = None

    def emergency_halt(self, reason: str):
        """
        Triggers a system-wide halt and attempts to stop local pose processes.
        """
        if self.emergency_stop_triggered:
            return
            
        self.emergency_stop_triggered = True
        print(f"\n=======================================================")
        print(f"!!! EMERGENCY HALT TRIGGERED !!!")
        print(f"REASON: {reason}")
        print(f"=======================================================")

        # 1. Publish System-Wide HALT Command
        halt_message = {
            "action": "SYSTEM_HALT",
            "reason": reason,
            "timestamp": time.time()
        }
        self.client.publish(MQTT_TOPIC_SAFETY_HALT, json.dumps(halt_message), qos=2, retain=True)
        print(f"Published SYSTEM_HALT to {MQTT_TOPIC_SAFETY_HALT}.")

        # 2. Attempt to stop the current process (the Safety Manager itself)
        # In a production system, this would attempt to stop the pose_estimation.py process
        # via a PID file or specific OS command, or simply rely on the pose script 
        # listening to the SAFETY_HALT topic.
        print("SafetyManager shutting down its listener.")
        self.cleanup()
        
        # This is a critical exit to ensure immediate stop
        # sys.exit(0) 

    def cleanup(self):
        """Clean up MQTT resources."""
        self.client.loop_stop()
        self.client.disconnect()
        print("SafetyManager cleanup complete.")

# --- Companion Function (Must be added to Pose Estimator for full functionality) ---
# NOTE: To make the SafetyManager work, the main Pose Estimator loop 
# (e.g., in pose_estimation.py) must be modified to publish to:
# MQTT_TOPIC_POSE_STATUS = "fitbot/pose_status_realtime"
# on every processed frame, e.g.:
"""
    def _publish_realtime_status(self):
        try:
            data = {
                "exercise": self.exercise_type.value,
                "current_rep_score": round(self.current_rep_score, 1),
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_POSE_STATUS, json.dumps(data), qos=0)
        except Exception:
            pass
"""


def main():
    manager = SafetyManager()
    
    # Run the manager indefinitely in the background
    try:
        while not manager.emergency_stop_triggered:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nSafetyManager manually interrupted.")
    finally:
        manager.cleanup()
        
if __name__ == "__main__":
    main()    #!/usr/bin/env python3
    """
    FITBOT Safety and Emergency Manager Module
    ...
    """
    
    import paho.mqtt.client as mqtt
    import json
    import time
    import sys
    import os
    import signal
    from typing import Dict, Any, Optional
    
    # ... (rest of file unchanged from v01)
    # [Same content as v01 after the import line]
    # Only the import line is changed to include Optional.    #!/usr/bin/env python3
    """
    FITBOT Safety and Emergency Manager Module
    ...
    """
    
    import paho.mqtt.client as mqtt
    import json
    import time
    import sys
    import os
    import signal
    from typing import Dict, Any, Optional
    
    # ... (rest of file unchanged from v01)
    # [Same content as v01 after the import line]
    # Only the import line is changed to include Optional.