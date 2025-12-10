#!/usr/bin/env python3
"""
FITBOT Pose Estimation Module - Direct Pepper Robot Camera Version
Tracks body poses, counts reps, and checks form for squats and rows.
Connects directly to Pepper's camera using NAOqi SDK.
Communicates with Node-RED via MQTT.

This script should be run on a machine that can access:
1. Pepper robot (direct NAOqi connection)
2. MQTT broker (for communication with Node-RED)
"""

import cv2
import mediapipe as mp
import numpy as np
import paho.mqtt.client as mqtt
import json
import time
import argparse
import qi
import sys
from datetime import datetime
from pathlib import Path
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Tuple, List, Dict

# Configuration - Update these based on your setup
PEPPER_IP = "192.168.1.100"  # Pepper robot IP address
PEPPER_PORT = 9559  # NAOqi port
MQTT_BROKER = "172.30.36.139"  # MQTT broker address
MQTT_PORT = 1884  # Pepper middleware uses 1884

# MQTT Topics
MQTT_TOPIC_REP_COUNT = "fitbot/rep_count"
MQTT_TOPIC_FORM_FEEDBACK = "fitbot/form_feedback"
MQTT_TOPIC_FORM_CORRECTION = "fitbot/form_correction"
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
    """Captures images directly from Pepper's camera using NAOqi SDK"""
    
    def __init__(self, pepper_ip: str = PEPPER_IP, pepper_port: int = PEPPER_PORT):
        self.pepper_ip = pepper_ip
        self.pepper_port = pepper_port
        self.session = None
        self.video_service = None
        self.camera_handle = None
        self.is_connected = False
        
        # Camera settings
        self.camera_id = 0  # 0 = Top camera, 1 = Bottom camera
        self.resolution = 2  # 0=160x120, 1=320x240, 2=640x480, 3=1280x960
        self.color_space = 11  # BGR color space
        
        # Connect to Pepper
        self._connect()
    
    def _connect(self):
        """Connect to Pepper robot"""
        try:
            # Create session
            self.session = qi.Session()
            self.session.connect(f"tcp://{self.pepper_ip}:{self.pepper_port}")
            
            # Get video service
            self.video_service = self.session.service("ALVideoDevice")
            
            # Subscribe to camera
            self.camera_handle = self.video_service.subscribeCamera(
                "fitbot_camera",  # Subscriber name
                self.camera_id,    # Camera index
                self.resolution,   # Resolution
                self.color_space,  # Color space
                30                 # FPS
            )
            
            self.is_connected = True
            print(f"Connected to Pepper at {self.pepper_ip}:{self.pepper_port}")
            print(f"Camera handle: {self.camera_handle}")
            
        except Exception as e:
            print(f"Failed to connect to Pepper: {e}")
            print("Make sure Pepper's IP address is correct and NAOqi is running")
            self.is_connected = False
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Get a single frame from Pepper's camera"""
        if not self.is_connected or self.video_service is None:
            return None
            
        try:
            # Get image from camera
            image_data = self.video_service.getImageRemote(self.camera_handle)
            
            if image_data is None:
                print("Failed to capture image")
                return None
            
            # Extract image properties
            width = image_data[0]
            height = image_data[1]
            array = image_data[6]
            
            # Convert to numpy array and reshape
            img = np.frombuffer(array, dtype=np.uint8).reshape((height, width, 3))
            
            # Convert BGR to RGB for MediaPipe
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            return img_rgb
            
        except Exception as e:
            print(f"Error capturing image: {e}")
            return None
    
    def cleanup(self):
        """Clean up camera resources"""
        if self.camera_handle is not None and self.video_service is not None:
            try:
                self.video_service.unsubscribe(self.camera_handle)
                print("Camera unsubscribed")
            except Exception as e:
                print(f"Error unsubscribing camera: {e}")


class PoseEstimatorPepper:
    """Pose estimation using Pepper's camera via direct NAOqi connection"""
    
    def __init__(self, 
                 pepper_ip: str = PEPPER_IP, 
                 pepper_port: int = PEPPER_PORT,
                 mqtt_broker: str = MQTT_BROKER, 
                 mqtt_port: int = MQTT_PORT,
                 history_file: str = "workout_history.json"):
        
        # MediaPipe setup
        self.mp_pose = mp.solutions.pose
        self.mp_draw = mp.solutions.drawing_utils
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7,
            model_complexity=1
        )
        
        # Camera setup
        self.camera = PepperCameraCapture(pepper_ip, pepper_port)
        
        # Exercise tracking
        self.exercise_type = ExerciseType.NONE
        self.rep_count = 0
        self.target_reps = 5  # Default target reps
        self.phase = ExercisePhase.NEUTRAL
        self.form_feedback = []
        self.is_active = False
        
        # Form scoring (0-100%)
        self.current_rep_score = 100.0
        self.rep_scores = []  # Store scores for each rep
        self.session_average_score = 0.0
        self.current_rep_scores = []
        self.last_rep_time = 0.0
        self.min_rep_interval = 0.5
        
        # Thresholds for squat detection
        self.squat_down_angle = 95
        self.squat_up_angle = 155
        
        # Thresholds for row detection
        self.row_contracted_angle = 55
        self.row_extended_angle = 140

        # Phase debouncing and smoothing
        self.phase_stable = ExercisePhase.NEUTRAL
        self.last_phase_stable = ExercisePhase.NEUTRAL
        self.phase_candidate = ExercisePhase.NEUTRAL
        self.phase_dwell = 0
        self.phase_dwell_frames = 3

        self.filters = {}
        self.smooth_alpha = 0.3
        
        # Workout history tracking
        self.history_file = Path(history_file)
        self.session_start_time = None
        self.session_data = {}
        
        # Form correction tracking
        self.last_correction = None
        self.last_correction_time = 0
        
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
                exercise = command.get("exercise", "squat")
                target_reps = command.get("target_reps", 5)
                self.start_exercise(exercise, target_reps)
            elif command.get("action") == "stop":
                self.stop_exercise()
            elif command.get("action") == "reset":
                self.reset_count()
        except json.JSONDecodeError:
            print(f"Invalid command received: {msg.payload}")
    
    def start_exercise(self, exercise: str, target_reps: int = 5):
        """Start tracking an exercise"""
        self.exercise_type = ExerciseType(exercise.lower())
        self.rep_count = 0
        self.target_reps = target_reps
        self.phase = ExercisePhase.NEUTRAL
        self.is_active = True
        self.current_rep_score = 100.0
        self.rep_scores = []
        self.session_average_score = 0.0
        self.session_start_time = time.time()
        self._publish_status("started", exercise)
        print(f"Started tracking: {exercise} (target: {target_reps} reps)")
    
    def stop_exercise(self):
        """Stop tracking"""
        # Save session data before stopping
        if self.is_active and self.session_start_time is not None:
            self._save_workout_session()
        
        self._publish_status("stopped", self.exercise_type.value)
        self.exercise_type = ExerciseType.NONE
        self.is_active = False
        self.session_start_time = None
        print("Stopped tracking")
    
    def reset_count(self):
        """Reset rep counter"""
        self.rep_count = 0
        self.rep_scores = []
        self.session_average_score = 0.0
        self.current_rep_score = 100.0
        self._publish_rep_count()
        print("Rep count reset")
    
    def calculate_angle(self, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
        """Calculate angle between three points (in degrees)"""
        ba = a - b
        bc = c - b
        
        cosine_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-6)
        angle = np.arccos(np.clip(cosine_angle, -1.0, 1.0))
        
        return np.degrees(angle)

    def _smooth(self, key: str, value: float) -> float:
        if key not in self.filters:
            self.filters[key] = value
        else:
            self.filters[key] = self.smooth_alpha * value + (1 - self.smooth_alpha) * self.filters[key]
        return self.filters[key]

    def _landmarks_visible(self, landmarks, ids: List[int], min_vis: float = 0.6) -> bool:
        return all(landmarks.landmark[i].visibility >= min_vis for i in ids)

    def _update_phase(self, new_phase: ExercisePhase) -> None:
        if new_phase == self.phase_candidate:
            self.phase_dwell += 1
        else:
            self.phase_candidate = new_phase
            self.phase_dwell = 1

        if self.phase_dwell >= self.phase_dwell_frames and new_phase != self.phase_stable:
            self.last_phase_stable = self.phase_stable
            self.phase_stable = new_phase
    
    def get_landmark_coords(self, landmarks, landmark_id) -> np.ndarray:
        """Extract landmark coordinates as numpy array"""
        lm = landmarks.landmark[landmark_id]
        return np.array([lm.x, lm.y, lm.z])
    
    def analyze_squat(self, landmarks) -> Tuple[ExercisePhase, List[str], float]:
        """Analyze squat form and detect phase. Returns phase, feedback, and form score (0-100)"""
        feedback = []
        score = 100.0
        correction_type = None

        required_ids = [
            self.mp_pose.PoseLandmark.LEFT_HIP,
            self.mp_pose.PoseLandmark.RIGHT_HIP,
            self.mp_pose.PoseLandmark.LEFT_KNEE,
            self.mp_pose.PoseLandmark.RIGHT_KNEE,
            self.mp_pose.PoseLandmark.LEFT_ANKLE,
            self.mp_pose.PoseLandmark.RIGHT_ANKLE,
            self.mp_pose.PoseLandmark.LEFT_SHOULDER,
            self.mp_pose.PoseLandmark.RIGHT_SHOULDER,
        ]
        if not self._landmarks_visible(landmarks, [i.value for i in required_ids]):
            return self.phase_stable, ["Step back and show full body"], self.current_rep_score
        
        # Get key landmarks
        hip_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_HIP)
        hip_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_HIP)
        knee_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_KNEE)
        knee_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_KNEE)
        ankle_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_ANKLE)
        ankle_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_ANKLE)
        shoulder_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_SHOULDER)
        shoulder_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_SHOULDER)
        
        # Calculate hip angle and smooth
        hip_angle_left = self.calculate_angle(shoulder_left, hip_left, knee_left)
        hip_angle_right = self.calculate_angle(shoulder_right, hip_right, knee_right)
        hip_angle_raw = (hip_angle_left + hip_angle_right) / 2
        hip_angle = self._smooth("hip_angle", hip_angle_raw)
        
        # Calculate knee angle
        knee_angle_left = self.calculate_angle(hip_left, knee_left, ankle_left)
        knee_angle_right = self.calculate_angle(hip_right, knee_right, ankle_right)
        knee_angle = (knee_angle_left + knee_angle_right) / 2
        
        # Determine phase
        if hip_angle < self.squat_down_angle:
            phase = ExercisePhase.DOWN
        elif hip_angle > self.squat_up_angle:
            phase = ExercisePhase.UP
        else:
            phase = ExercisePhase.NEUTRAL
        
        # Form checks with scoring
        # 1. Knee tracking (25 points)
        knee_x = (knee_left[0] + knee_right[0]) / 2
        ankle_x = (ankle_left[0] + ankle_right[0]) / 2
        knee_deviation = abs(knee_x - ankle_x)
        if knee_deviation > 0.1:
            deduction = min(25, knee_deviation * 100)  # Scale deduction
            score -= deduction
            feedback.append("Keep knees over toes")
            if not correction_type:
                correction_type = "knee_alignment"
        
        # 2. Depth check (35 points) - only when in down position
        if phase == ExercisePhase.DOWN:
            hip_y = (hip_left[1] + hip_right[1]) / 2
            knee_y = (knee_left[1] + knee_right[1]) / 2
            depth_diff = knee_y - hip_y
            if depth_diff < -0.05:  # Good depth
                feedback.append("Good depth!")
            elif depth_diff > 0.02:  # Not deep enough
                deduction = min(35, abs(depth_diff) * 200)
                score -= deduction
                feedback.append("Go a bit deeper")
                if not correction_type:
                    correction_type = "squat_depth"
        
        # 3. Back angle (40 points)
        shoulder_mid = (shoulder_left + shoulder_right) / 2
        hip_mid = (hip_left + hip_right) / 2
        back_angle = np.arctan2(shoulder_mid[1] - hip_mid[1], shoulder_mid[0] - hip_mid[0])
        back_angle_deg = abs(np.degrees(back_angle) - 90)
        if back_angle_deg > 30:
            deduction = min(40, (back_angle_deg - 30) * 2)
            score -= deduction
            feedback.append("Keep your back straight")
            if not correction_type:
                correction_type = "back_posture"
        
        # Ensure score is within 0-100
        score = max(0.0, min(100.0, score))
        
        # Store correction type for later publishing
        self.last_correction = correction_type
        
        return phase, feedback, score
    
    def analyze_row(self, landmarks) -> Tuple[ExercisePhase, List[str], float]:
        """Analyze dumbbell row form and detect phase. Returns phase, feedback, and form score (0-100)"""
        feedback = []
        score = 100.0
        correction_type = None

        required_ids = [
            self.mp_pose.PoseLandmark.RIGHT_SHOULDER,
            self.mp_pose.PoseLandmark.RIGHT_ELBOW,
            self.mp_pose.PoseLandmark.RIGHT_WRIST,
            self.mp_pose.PoseLandmark.RIGHT_HIP,
        ]
        if not self._landmarks_visible(landmarks, [i.value for i in required_ids]):
            return self.phase_stable, ["Hold steady; show torso"], self.current_rep_score
        
        shoulder_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_SHOULDER)
        elbow_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_ELBOW)
        wrist_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_WRIST)
        hip_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_HIP)
        
        elbow_angle_raw = self.calculate_angle(shoulder_right, elbow_right, wrist_right)
        elbow_angle = self._smooth("elbow_angle", elbow_angle_raw)
        
        if elbow_angle < self.row_contracted_angle:
            phase = ExercisePhase.UP
        elif elbow_angle > self.row_extended_angle:
            phase = ExercisePhase.DOWN
        else:
            phase = ExercisePhase.NEUTRAL
        
        # Form checks with scoring
        # 1. Elbow position (40 points)
        elbow_deviation = abs(elbow_right[0] - hip_right[0])
        if elbow_deviation > 0.15:
            deduction = min(40, (elbow_deviation - 0.15) * 150)
            score -= deduction
            feedback.append("Keep elbow close to body")
            if not correction_type:
                correction_type = "elbow_position"
        
        # 2. Back position (40 points)
        shoulder_y = shoulder_right[1]
        hip_y = hip_right[1]
        back_deviation = shoulder_y - hip_y
        if back_deviation > 0.1:
            deduction = min(40, (back_deviation - 0.1) * 200)
            score -= deduction
            feedback.append("Keep your back flat")
            if not correction_type:
                correction_type = "back_flatness"
        
        # 3. Range of motion bonus (20 points)
        if phase == ExercisePhase.UP and elbow_angle < 60:
            feedback.append("Great squeeze!")
        elif phase == ExercisePhase.UP and elbow_angle > 80:
            score -= 20
            feedback.append("Pull higher for full range")
        
        # Ensure score is within 0-100
        score = max(0.0, min(100.0, score))
        
        # Store correction type for later publishing
        self.last_correction = correction_type
        
        return phase, feedback, score
    
    def process_frame(self, frame: np.ndarray) -> np.ndarray:
        """Process a video frame and update exercise tracking"""
        if frame is None:
            return None
            
        # Convert RGB to BGR for OpenCV display (MediaPipe works with RGB)
        display_frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        
        results = self.pose.process(frame)
        
        if results.pose_landmarks:
            # Draw pose landmarks on display frame
            self.mp_draw.draw_landmarks(
                display_frame, 
                results.pose_landmarks, 
                self.mp_pose.POSE_CONNECTIONS,
                self.mp_draw.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
                self.mp_draw.DrawingSpec(color=(0, 0, 255), thickness=2)
            )
            
            if self.is_active:
                if self.exercise_type == ExerciseType.SQUAT:
                    new_phase, feedback, form_score = self.analyze_squat(results.pose_landmarks)
                elif self.exercise_type == ExerciseType.ROW:
                    new_phase, feedback, form_score = self.analyze_row(results.pose_landmarks)
                else:
                    new_phase = ExercisePhase.NEUTRAL
                    feedback = []
                    form_score = 100.0
                
                # Update current rep score and accumulate within a rep
                self.current_rep_score = form_score
                if self.phase_stable in (ExercisePhase.DOWN, ExercisePhase.UP):
                    self.current_rep_scores.append(form_score)

                prev_stable = self.phase_stable
                self._update_phase(new_phase)

                now = time.time()
                if prev_stable != ExercisePhase.DOWN and self.phase_stable == ExercisePhase.DOWN:
                    self.current_rep_scores = []
                if prev_stable == ExercisePhase.DOWN and self.phase_stable == ExercisePhase.UP:
                    if (now - self.last_rep_time) >= self.min_rep_interval:
                        avg_score = np.mean(self.current_rep_scores) if self.current_rep_scores else self.current_rep_score
                        self.rep_count += 1
                        self.rep_scores.append(avg_score)
                        self.session_average_score = sum(self.rep_scores) / len(self.rep_scores)
                        self.last_rep_time = now
                        self._publish_rep_count()
                        print(f"Rep {self.rep_count} completed! Score: {avg_score:.1f}%")

                self.form_feedback = feedback
                
                if feedback:
                    self._publish_feedback(feedback)
                
                # Publish form correction (rate limited to every 10 seconds)
                current_time = time.time()
                if self.last_correction and (current_time - self.last_correction_time > 10):
                    self._publish_correction(self.last_correction)
                    self.last_correction_time = current_time
            
            self._draw_info(display_frame)
        
        return display_frame
    
    def _draw_info(self, frame: np.ndarray):
        """Draw exercise info on frame"""
        cv2.rectangle(frame, (10, 10), (300, 180), (0, 0, 0), -1)
        cv2.rectangle(frame, (10, 10), (300, 180), (0, 255, 0), 2)
        
        cv2.putText(frame, f"Exercise: {self.exercise_type.value.upper()}", 
                    (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f"Reps: {self.rep_count}", 
                    (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.putText(frame, f"Phase: {self.phase_stable.value}", 
                    (20, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        status = "ACTIVE" if self.is_active else "PAUSED"
        color = (0, 255, 0) if self.is_active else (0, 0, 255)
        cv2.putText(frame, f"Status: {status}", 
                    (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        # Display form score
        score_color = self._get_score_color(self.current_rep_score)
        cv2.putText(frame, f"Form Score: {self.current_rep_score:.1f}%", 
                    (20, 135), cv2.FONT_HERSHEY_SIMPLEX, 0.7, score_color, 2)
        
        if self.rep_count > 0:
            cv2.putText(frame, f"Avg: {self.session_average_score:.1f}%", 
                        (20, 160), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Draw feedback
        if self.form_feedback:
            y_offset = 200
            for fb in self.form_feedback[:3]:
                cv2.putText(frame, f"• {fb}", 
                            (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
                y_offset += 25
    
    def _get_score_color(self, score: float) -> Tuple[int, int, int]:
        """Get color based on score (BGR format)"""
        if score >= 90:
            return (0, 255, 0)  # Green
        elif score >= 75:
            return (0, 255, 255)  # Yellow
        elif score >= 60:
            return (0, 165, 255)  # Orange
        else:
            return (0, 0, 255)  # Red
    
    def _publish_rep_count(self):
        """Publish rep count with score to MQTT"""
        try:
            data = {
                "exercise": self.exercise_type.value,
                "rep_count": self.rep_count,
                "current_score": round(self.current_rep_score, 1),
                "average_score": round(self.session_average_score, 1),
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_REP_COUNT, json.dumps(data))
        except Exception as e:
            print(f"Error publishing rep count: {e}")
    
    def _publish_feedback(self, feedback: List[str]):
        """Publish form feedback with score to MQTT"""
        try:
            data = {
                "exercise": self.exercise_type.value,
                "feedback": feedback,
                "form_score": round(self.current_rep_score, 1),
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_FORM_FEEDBACK, json.dumps(data))
        except Exception as e:
            print(f"Error publishing feedback: {e}")
    
    def _publish_correction(self, correction_type: str):
        """Publish form correction for animation demonstration"""
        try:
            data = {
                "exercise": self.exercise_type.value,
                "correction": correction_type,
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_FORM_CORRECTION, json.dumps(data))
            print(f"Published correction: {correction_type}")
        except Exception as e:
            print(f"Error publishing correction: {e}")
    
    def _publish_status(self, status: str, exercise: str):
        """Publish exercise status to MQTT"""
        try:
            data = {
                "status": status,
                "exercise": exercise,
                "rep_count": self.rep_count,
                "average_score": round(self.session_average_score, 1) if self.rep_scores else 0.0,
                "timestamp": time.time()
            }
            self.mqtt_client.publish(MQTT_TOPIC_EXERCISE_STATUS, json.dumps(data))
        except Exception as e:
            print(f"Error publishing status: {e}")
    
    def _save_workout_session(self):
        """Save workout session data to JSON history file"""
        try:
            session_end_time = time.time()
            duration = session_end_time - self.session_start_time
            
            session_data = {
                "timestamp": datetime.now().isoformat(),
                "exercise": self.exercise_type.value,
                "target_reps": self.target_reps,
                "completed_reps": self.rep_count,
                "duration_seconds": round(duration, 2),
                "average_form_score": round(self.session_average_score, 1),
                "rep_scores": [round(score, 1) for score in self.rep_scores],
                "goal_achieved": self.rep_count >= self.target_reps
            }
            
            # Load existing history
            history = []
            if self.history_file.exists():
                try:
                    with open(self.history_file, 'r') as f:
                        history = json.load(f)
                except json.JSONDecodeError:
                    print("Warning: Could not read history file, creating new one")
                    history = []
            
            # Append new session
            history.append(session_data)
            
            # Save updated history
            with open(self.history_file, 'w') as f:
                json.dump(history, f, indent=2)
            
            print(f"Workout session saved to {self.history_file}")
            print(f"  Exercise: {session_data['exercise']}")
            print(f"  Reps: {session_data['completed_reps']}/{session_data['target_reps']}")
            print(f"  Duration: {session_data['duration_seconds']}s")
            print(f"  Avg Score: {session_data['average_form_score']}%")
            
        except Exception as e:
            print(f"Error saving workout session: {e}")
    
    def cleanup(self):
        """Cleanup resources"""
        self.pose.close()
        self.mqtt_client.loop_stop()
        self.mqtt_client.disconnect()
        self.camera.cleanup()


def main():
    parser = argparse.ArgumentParser(description="FITBOT Pose Estimation - Direct Pepper Camera")
    parser.add_argument("--pepper-ip", type=str, default=PEPPER_IP,
                        help="Pepper robot IP address")
    parser.add_argument("--pepper-port", type=int, default=PEPPER_PORT,
                        help="Pepper NAOqi port")
    parser.add_argument("--mqtt-broker", type=str, default=MQTT_BROKER, 
                        help="MQTT broker address")
    parser.add_argument("--mqtt-port", type=int, default=MQTT_PORT, 
                        help="MQTT broker port")
    parser.add_argument("--exercise", type=str, default="squat", 
                        choices=["squat", "row"], help="Exercise to track")
    parser.add_argument("--show-window", action="store_true",
                        help="Show OpenCV window with pose overlay")
    parser.add_argument("--target-reps", type=int, default=5, 
                        help="Target number of reps (default: 5)")
    parser.add_argument("--history-file", type=str, default="workout_history.json",
                        help="Path to workout history JSON file (default: workout_history.json)")
    args = parser.parse_args()
    
    # Initialize pose estimator
    estimator = PoseEstimatorPepper(
        args.pepper_ip,
        args.pepper_port,
        args.mqtt_broker, 
        args.mqtt_port,
        args.history_file
    )
    
    print("\n=== FITBOT Pose Estimation (Direct Pepper Camera) ===")
    print(f"Pepper IP: {args.pepper_ip}:{args.pepper_port}")
    print(f"MQTT Broker: {args.mqtt_broker}:{args.mqtt_port}")
    print("Controls (if window shown):")
    print("  's' - Start squat tracking")
    print("  'r' - Start row tracking")
    print("  'p' - Pause/Stop tracking")
    print("  'c' - Reset rep count")
    print("  'q' - Quit")
    print("=" * 55 + "\n")
    
    # Start with specified exercise and target reps
    estimator.start_exercise(args.exercise, args.target_reps)
    
    try:
        while True:
            # Get frame from Pepper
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
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
