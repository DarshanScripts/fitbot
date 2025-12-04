#!/usr/bin/env python3
"""
FITBOT Pose Estimation Module - Pepper Robot Camera Version
Tracks body poses, counts reps, and checks form for squats and rows.
Uses Pepper's camera via the pepper-middleware REST API.
Communicates with Node-RED via MQTT.

This script should be run on a machine that can access:
1. Pepper middleware REST server (for camera images)
2. MQTT broker (for communication with Node-RED)
"""

import cv2
import mediapipe as mp
import numpy as np
import paho.mqtt.client as mqtt
import json
import time
import argparse
import requests
from io import BytesIO
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Tuple, List

# Configuration - Update these based on your setup
PEPPER_MIDDLEWARE_URL = "http://172.30.36.139:5000"  # Pepper middleware REST server
MQTT_BROKER = "172.30.36.139"  # MQTT broker address
MQTT_PORT = 1884  # Pepper middleware uses 1884

# MQTT Topics
MQTT_TOPIC_REP_COUNT = "fitbot/rep_count"
MQTT_TOPIC_FORM_FEEDBACK = "fitbot/form_feedback"
MQTT_TOPIC_EXERCISE_STATUS = "fitbot/exercise_status"
MQTT_TOPIC_COMMAND = "fitbot/command"

class ExerciseType(Enum):
    SQUAT = "squat"
    ROW = "row"
    NONE = "none"

class ExercisePhase(Enum):
    UP = "up"
    DOWN = "down"
    NEUTRAL = "neutral"

@dataclass
class RepData:
    exercise: str
    rep_count: int
    phase: str
    form_score: float
    feedback: List[str]
    timestamp: float


class PepperCameraCapture:
    """Captures images from Pepper's camera via the middleware REST API"""
    
    def __init__(self, middleware_url: str = PEPPER_MIDDLEWARE_URL):
        self.middleware_url = middleware_url
        self.session = requests.Session()
        self.last_frame = None
        self.is_connected = False
        
        # Test connection
        try:
            response = self.session.get(f"{middleware_url}/debug", timeout=5)
            if response.status_code == 200:
                self.is_connected = True
                print(f"Connected to Pepper middleware at {middleware_url}")
            else:
                print(f"Warning: Pepper middleware returned status {response.status_code}")
        except requests.exceptions.RequestException as e:
            print(f"Warning: Could not connect to Pepper middleware: {e}")
            print("Camera capture will not work. Check if middleware is running.")
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Get a single frame from Pepper's camera"""
        if not self.is_connected:
            return None
            
        try:
            # Request image from Pepper's camera
            # The middleware should have an endpoint for this
            response = self.session.get(
                f"{self.middleware_url}/camera/image",
                timeout=2
            )
            
            if response.status_code == 200:
                # Convert response content to numpy array
                img_array = np.frombuffer(response.content, dtype=np.uint8)
                frame = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
                self.last_frame = frame
                return frame
            else:
                print(f"Camera request failed: {response.status_code}")
                return self.last_frame
                
        except requests.exceptions.RequestException as e:
            print(f"Error getting camera frame: {e}")
            return self.last_frame
    
    def get_stream_url(self) -> str:
        """Get the URL for the camera stream"""
        return f"{self.middleware_url}/stream/10"


class PoseEstimatorPepper:
    """Pose estimation using Pepper's camera"""
    
    def __init__(self, 
                 middleware_url: str = PEPPER_MIDDLEWARE_URL,
                 mqtt_broker: str = MQTT_BROKER, 
                 mqtt_port: int = MQTT_PORT):
        
        # MediaPipe setup
        self.mp_pose = mp.solutions.pose
        self.mp_draw = mp.solutions.drawing_utils
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7,
            model_complexity=1
        )
        
        # Camera setup
        self.camera = PepperCameraCapture(middleware_url)
        
        # Exercise tracking
        self.exercise_type = ExerciseType.NONE
        self.rep_count = 0
        self.phase = ExercisePhase.NEUTRAL
        self.last_phase = ExercisePhase.NEUTRAL
        self.form_feedback = []
        self.is_active = False
        
        # Thresholds for squat detection
        self.squat_down_angle = 90
        self.squat_up_angle = 160
        
        # Thresholds for row detection
        self.row_contracted_angle = 45
        self.row_extended_angle = 150
        
        # MQTT setup
        self.mqtt_client = mqtt.Client()
        self.mqtt_client.on_connect = self._on_mqtt_connect
        self.mqtt_client.on_message = self._on_mqtt_message
        
        try:
            self.mqtt_client.connect(mqtt_broker, mqtt_port, 60)
            self.mqtt_client.loop_start()
            print(f"Connected to MQTT broker at {mqtt_broker}:{mqtt_port}")
        except Exception as e:
            print(f"Warning: Could not connect to MQTT broker: {e}")
            print("Running in standalone mode (no MQTT)")
    
    def _on_mqtt_connect(self, client, userdata, flags, rc):
        print(f"Connected to MQTT with result code {rc}")
        client.subscribe(MQTT_TOPIC_COMMAND)
    
    def _on_mqtt_message(self, client, userdata, msg):
        try:
            command = json.loads(msg.payload.decode())
            if command.get("action") == "start":
                self.start_exercise(command.get("exercise", "squat"))
            elif command.get("action") == "stop":
                self.stop_exercise()
            elif command.get("action") == "reset":
                self.reset_count()
        except json.JSONDecodeError:
            print(f"Invalid command received: {msg.payload}")
    
    def start_exercise(self, exercise: str):
        """Start tracking an exercise"""
        self.exercise_type = ExerciseType(exercise.lower())
        self.rep_count = 0
        self.phase = ExercisePhase.NEUTRAL
        self.is_active = True
        self._publish_status("started", exercise)
        print(f"Started tracking: {exercise}")
    
    def stop_exercise(self):
        """Stop tracking"""
        self._publish_status("stopped", self.exercise_type.value)
        self.exercise_type = ExerciseType.NONE
        self.is_active = False
        print("Stopped tracking")
    
    def reset_count(self):
        """Reset rep counter"""
        self.rep_count = 0
        self._publish_rep_count()
        print("Rep count reset")
    
    def calculate_angle(self, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
        """Calculate angle between three points (in degrees)"""
        ba = a - b
        bc = c - b
        
        cosine_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-6)
        angle = np.arccos(np.clip(cosine_angle, -1.0, 1.0))
        
        return np.degrees(angle)
    
    def get_landmark_coords(self, landmarks, landmark_id) -> np.ndarray:
        """Extract landmark coordinates as numpy array"""
        lm = landmarks.landmark[landmark_id]
        return np.array([lm.x, lm.y, lm.z])
    
    def analyze_squat(self, landmarks) -> Tuple[ExercisePhase, List[str]]:
        """Analyze squat form and detect phase"""
        feedback = []
        
        # Get key landmarks
        hip_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_HIP)
        hip_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_HIP)
        knee_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_KNEE)
        knee_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_KNEE)
        ankle_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_ANKLE)
        ankle_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_ANKLE)
        shoulder_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_SHOULDER)
        shoulder_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_SHOULDER)
        
        # Calculate hip angle
        hip_angle_left = self.calculate_angle(shoulder_left, hip_left, knee_left)
        hip_angle_right = self.calculate_angle(shoulder_right, hip_right, knee_right)
        hip_angle = (hip_angle_left + hip_angle_right) / 2
        
        # Calculate knee angle
        knee_angle_left = self.calculate_angle(hip_left, knee_left, ankle_left)
        knee_angle_right = self.calculate_angle(hip_right, knee_right, ankle_right)
        knee_angle = (knee_angle_left + knee_angle_right) / 2
        
        # Determine phase
        if hip_angle < self.squat_down_angle + 20:
            phase = ExercisePhase.DOWN
        elif hip_angle > self.squat_up_angle - 20:
            phase = ExercisePhase.UP
        else:
            phase = ExercisePhase.NEUTRAL
        
        # Form checks
        knee_x = (knee_left[0] + knee_right[0]) / 2
        ankle_x = (ankle_left[0] + ankle_right[0]) / 2
        if abs(knee_x - ankle_x) > 0.1:
            feedback.append("Keep knees over toes")
        
        if phase == ExercisePhase.DOWN:
            hip_y = (hip_left[1] + hip_right[1]) / 2
            knee_y = (knee_left[1] + knee_right[1]) / 2
            if hip_y < knee_y - 0.05:
                feedback.append("Good depth!")
            else:
                feedback.append("Go a bit deeper")
        
        shoulder_mid = (shoulder_left + shoulder_right) / 2
        hip_mid = (hip_left + hip_right) / 2
        back_angle = np.arctan2(shoulder_mid[1] - hip_mid[1], shoulder_mid[0] - hip_mid[0])
        if abs(np.degrees(back_angle) - 90) > 30:
            feedback.append("Keep your back straight")
        
        return phase, feedback
    
    def analyze_row(self, landmarks) -> Tuple[ExercisePhase, List[str]]:
        """Analyze dumbbell row form and detect phase"""
        feedback = []
        
        shoulder_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_SHOULDER)
        elbow_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_ELBOW)
        wrist_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_WRIST)
        hip_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_HIP)
        
        elbow_angle = self.calculate_angle(shoulder_right, elbow_right, wrist_right)
        
        if elbow_angle < self.row_contracted_angle + 30:
            phase = ExercisePhase.UP
        elif elbow_angle > self.row_extended_angle - 30:
            phase = ExercisePhase.DOWN
        else:
            phase = ExercisePhase.NEUTRAL
        
        if abs(elbow_right[0] - hip_right[0]) > 0.15:
            feedback.append("Keep elbow close to body")
        
        shoulder_y = shoulder_right[1]
        hip_y = hip_right[1]
        if shoulder_y > hip_y + 0.1:
            feedback.append("Keep your back flat")
        
        if phase == ExercisePhase.UP and elbow_angle < 60:
            feedback.append("Great squeeze!")
        
        return phase, feedback
    
    def process_frame(self, frame: np.ndarray) -> np.ndarray:
        """Process a video frame and update exercise tracking"""
        if frame is None:
            return None
            
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.pose.process(rgb_frame)
        
        if results.pose_landmarks:
            self.mp_draw.draw_landmarks(
                frame, 
                results.pose_landmarks, 
                self.mp_pose.POSE_CONNECTIONS,
                self.mp_draw.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
                self.mp_draw.DrawingSpec(color=(0, 0, 255), thickness=2)
            )
            
            if self.is_active:
                if self.exercise_type == ExerciseType.SQUAT:
                    new_phase, feedback = self.analyze_squat(results.pose_landmarks)
                elif self.exercise_type == ExerciseType.ROW:
                    new_phase, feedback = self.analyze_row(results.pose_landmarks)
                else:
                    new_phase = ExercisePhase.NEUTRAL
                    feedback = []
                
                if self.last_phase == ExercisePhase.DOWN and new_phase == ExercisePhase.UP:
                    self.rep_count += 1
                    self._publish_rep_count()
                    print(f"Rep {self.rep_count} completed!")
                
                self.last_phase = self.phase
                self.phase = new_phase
                self.form_feedback = feedback
                
                if feedback:
                    self._publish_feedback(feedback)
            
            self._draw_info(frame)
        
        return frame
    
    def _draw_info(self, frame: np.ndarray):
        """Draw exercise info on frame"""
        cv2.rectangle(frame, (10, 10), (300, 130), (0, 0, 0), -1)
        cv2.rectangle(frame, (10, 10), (300, 130), (0, 255, 0), 2)
        
        cv2.putText(frame, f"Exercise: {self.exercise_type.value.upper()}", 
                    (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f"Reps: {self.rep_count}", 
                    (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.putText(frame, f"Phase: {self.phase.value}", 
                    (20, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        status = "ACTIVE" if self.is_active else "PAUSED"
        color = (0, 255, 0) if self.is_active else (0, 0, 255)
        cv2.putText(frame, f"Status: {status}", 
                    (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        if self.form_feedback:
            y_offset = 150
            for fb in self.form_feedback[:3]:
                cv2.putText(frame, f"• {fb}", 
                            (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
                y_offset += 25
    
    def _publish_rep_count(self):
        """Publish rep count to MQTT"""
        try:
            data = {
                "exercise": self.exercise_type.value,
                "rep_count": self.rep_count,
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_REP_COUNT, json.dumps(data))
        except Exception as e:
            print(f"Error publishing rep count: {e}")
    
    def _publish_feedback(self, feedback: List[str]):
        """Publish form feedback to MQTT"""
        try:
            data = {
                "exercise": self.exercise_type.value,
                "feedback": feedback,
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_FORM_FEEDBACK, json.dumps(data))
        except Exception as e:
            print(f"Error publishing feedback: {e}")
    
    def _publish_status(self, status: str, exercise: str):
        """Publish exercise status to MQTT"""
        try:
            data = {
                "status": status,
                "exercise": exercise,
                "rep_count": self.rep_count,
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_EXERCISE_STATUS, json.dumps(data))
        except Exception as e:
            print(f"Error publishing status: {e}")
    
    def cleanup(self):
        """Cleanup resources"""
        self.pose.close()
        self.mqtt_client.loop_stop()
        self.mqtt_client.disconnect()


def main():
    parser = argparse.ArgumentParser(description="FITBOT Pose Estimation - Pepper Camera")
    parser.add_argument("--middleware-url", type=str, default=PEPPER_MIDDLEWARE_URL,
                        help="Pepper middleware REST server URL")
    parser.add_argument("--mqtt-broker", type=str, default=MQTT_BROKER, 
                        help="MQTT broker address")
    parser.add_argument("--mqtt-port", type=int, default=MQTT_PORT, 
                        help="MQTT broker port")
    parser.add_argument("--exercise", type=str, default="squat", 
                        choices=["squat", "row"], help="Exercise to track")
    parser.add_argument("--use-stream", action="store_true",
                        help="Use video stream instead of single images")
    parser.add_argument("--show-window", action="store_true",
                        help="Show OpenCV window with pose overlay")
    args = parser.parse_args()
    
    # Initialize pose estimator
    estimator = PoseEstimatorPepper(
        args.middleware_url,
        args.mqtt_broker, 
        args.mqtt_port
    )
    
    print("\n=== FITBOT Pose Estimation (Pepper Camera) ===")
    print(f"Middleware URL: {args.middleware_url}")
    print(f"MQTT Broker: {args.mqtt_broker}:{args.mqtt_port}")
    print("Controls (if window shown):")
    print("  's' - Start squat tracking")
    print("  'r' - Start row tracking")
    print("  'p' - Pause/Stop tracking")
    print("  'c' - Reset rep count")
    print("  'q' - Quit")
    print("=" * 50 + "\n")
    
    # Start with specified exercise
    estimator.start_exercise(args.exercise)
    
    # Determine capture method
    if args.use_stream:
        # Use OpenCV VideoCapture with stream URL
        stream_url = estimator.camera.get_stream_url()
        print(f"Connecting to stream: {stream_url}")
        cap = cv2.VideoCapture(stream_url)
        use_stream = True
    else:
        cap = None
        use_stream = False
    
    try:
        while True:
            # Get frame
            if use_stream and cap is not None:
                ret, frame = cap.read()
                if not ret:
                    print("Error reading from stream, retrying...")
                    time.sleep(0.5)
                    continue
            else:
                frame = estimator.camera.get_frame()
                if frame is None:
                    print("Waiting for camera frame...")
                    time.sleep(0.5)
                    continue
            
            # Process frame
            processed_frame = estimator.process_frame(frame)
            
            # Display if requested
            if args.show_window and processed_frame is not None:
                cv2.imshow("FITBOT Pose Estimation (Pepper)", processed_frame)
                
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                elif key == ord('s'):
                    estimator.start_exercise("squat")
                elif key == ord('r'):
                    estimator.start_exercise("row")
                elif key == ord('p'):
                    estimator.stop_exercise()
                elif key == ord('c'):
                    estimator.reset_count()
            else:
                # Small delay to prevent CPU overload
                time.sleep(0.05)
    
    except KeyboardInterrupt:
        print("\nStopping...")
    
    finally:
        estimator.cleanup()
        if cap is not None:
            cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
