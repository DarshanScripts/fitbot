#!/usr/bin/env python3
"""
View Pepper's Camera using direct NAOqi connection
Shows what Pepper robot sees in real-time with pose estimation and rep counting
"""

import cv2
import numpy as np
import qi
import argparse
import sys
import mediapipe as mp
import paho.mqtt.client as mqtt
import json
import time
from enum import Enum

# MQTT Configuration
MQTT_BROKER = "172.30.36.139"
MQTT_PORT = 1884
MQTT_TOPIC_REP_COUNT = "fitbot/rep_count"

class ExerciseType(Enum):
    SQUAT = "squat"
    ROW = "row"
    NONE = "none"

class ExercisePhase(Enum):
    UP = "up"
    DOWN = "down"
    NEUTRAL = "neutral"

class PepperCameraViewer:
    def __init__(self, pepper_ip="salt.hcr-lab", pepper_port=9559):
        self.pepper_ip = pepper_ip
        self.pepper_port = pepper_port
        self.camera_handle = None
        
        # Pose estimation setup
        self.mp_pose = mp.solutions.pose
        self.mp_draw = mp.solutions.drawing_utils
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7,
            model_complexity=1
        )
        
        # Exercise tracking
        self.exercise_type = ExerciseType.SQUAT
        self.rep_count = 0
        self.phase = ExercisePhase.NEUTRAL
        self.last_phase = ExercisePhase.NEUTRAL
        self.is_active = True
        
        # Rep counting debouncing
        self.rep_cooldown = 0
        self.rep_cooldown_frames = 15  # Minimum 15 frames (~1.5 seconds) between reps
        self.in_down_position = False
        self.in_up_position = False
        
        # Thresholds
        self.squat_down_angle = 90
        self.squat_up_angle = 160
        self.row_contracted_angle = 45
        self.row_extended_angle = 150
        
        # MQTT setup
        self.mqtt_client = mqtt.Client()
        try:
            self.mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
            self.mqtt_client.loop_start()
            print(f"Connected to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}")
        except Exception as e:
            print(f"Warning: Could not connect to MQTT broker: {e}")
        
        print(f"Connecting to Pepper at {pepper_ip}:{pepper_port}...")
        
        try:
            # Create session
            self.session = qi.Session()
            self.session.connect(f"tcp://{pepper_ip}:{pepper_port}")
            
            # Get video service
            self.video = self.session.service("ALVideoDevice")
            
            # Subscribe to camera
            # Parameters: subscriber_name, camera_id (0=top, 1=bottom), resolution, colorspace, fps
            self.camera_handle = self.video.subscribeCamera(
                "pepper_viewer",
                0,  # Top camera
                2,  # 640x480 resolution
                11, # BGR colorspace
                10  # 10 FPS
            )
            
            print(f"Connected! Camera handle: {self.camera_handle}")
            
        except Exception as e:
            print(f"Error connecting to Pepper: {e}")
            sys.exit(1)
    
    def calculate_angle(self, a, b, c):
        """Calculate angle between three points"""
        ba = a - b
        bc = c - b
        cosine_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-6)
        angle = np.arccos(np.clip(cosine_angle, -1.0, 1.0))
        return np.degrees(angle)
    
    def get_landmark_coords(self, landmarks, landmark_id):
        """Extract landmark coordinates"""
        lm = landmarks.landmark[landmark_id]
        return np.array([lm.x, lm.y, lm.z])
    
    def publish_rep_count(self):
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
    
    def analyze_squat(self, landmarks):
        """Analyze squat and return phase"""
        hip_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_HIP)
        hip_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_HIP)
        knee_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_KNEE)
        knee_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_KNEE)
        shoulder_left = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.LEFT_SHOULDER)
        shoulder_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_SHOULDER)
        
        hip_angle_left = self.calculate_angle(shoulder_left, hip_left, knee_left)
        hip_angle_right = self.calculate_angle(shoulder_right, hip_right, knee_right)
        hip_angle = (hip_angle_left + hip_angle_right) / 2
        
        if hip_angle < self.squat_down_angle + 20:
            return ExercisePhase.DOWN
        elif hip_angle > self.squat_up_angle - 20:
            return ExercisePhase.UP
        else:
            return ExercisePhase.NEUTRAL
    
    def analyze_row(self, landmarks):
        """Analyze row and return phase"""
        shoulder_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_SHOULDER)
        elbow_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_ELBOW)
        wrist_right = self.get_landmark_coords(landmarks, self.mp_pose.PoseLandmark.RIGHT_WRIST)
        
        elbow_angle = self.calculate_angle(shoulder_right, elbow_right, wrist_right)
        
        if elbow_angle < self.row_contracted_angle + 30:
            return ExercisePhase.UP
        elif elbow_angle > self.row_extended_angle - 30:
            return ExercisePhase.DOWN
        else:
            return ExercisePhase.NEUTRAL
    
    def get_frame(self):
        """Get a single frame from Pepper's camera"""
        try:
            # Get image
            image_container = self.video.getImageRemote(self.camera_handle)
            
            if image_container is None:
                return None
            
            # Extract image data
            width = image_container[0]
            height = image_container[1]
            array = image_container[6]
            
            # Convert to numpy array
            img = np.frombuffer(array, dtype=np.uint8).reshape((height, width, 3))
            
            return img
            
        except Exception as e:
            print(f"Error getting frame: {e}")
            return None
    
    def process_frame(self, frame):
        """Process frame with pose estimation"""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.pose.process(rgb_frame)
        
        if results.pose_landmarks:
            # Draw landmarks
            self.mp_draw.draw_landmarks(
                frame,
                results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
                self.mp_draw.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
                self.mp_draw.DrawingSpec(color=(0, 0, 255), thickness=2)
            )
            
            if self.is_active:
                # Analyze exercise
                if self.exercise_type == ExerciseType.SQUAT:
                    new_phase = self.analyze_squat(results.pose_landmarks)
                elif self.exercise_type == ExerciseType.ROW:
                    new_phase = self.analyze_row(results.pose_landmarks)
                else:
                    new_phase = ExercisePhase.NEUTRAL
                
                # Update phase tracking with clear state changes
                if new_phase == ExercisePhase.DOWN:
                    self.in_down_position = True
                    self.in_up_position = False
                elif new_phase == ExercisePhase.UP and self.in_down_position:
                    self.in_up_position = True
                
                # Count rep only if we've completed full cycle and cooldown expired
                if self.rep_cooldown <= 0:
                    if self.in_down_position and self.in_up_position:
                        self.rep_count += 1
                        print(f"Rep {self.rep_count} completed!")
                        self.publish_rep_count()
                        
                        # Reset state and start cooldown
                        self.in_down_position = False
                        self.in_up_position = False
                        self.rep_cooldown = self.rep_cooldown_frames
                
                # Decrease cooldown
                if self.rep_cooldown > 0:
                    self.rep_cooldown -= 1
                
                self.last_phase = self.phase
                self.phase = new_phase
        
        return frame
    
    def run(self):
        """Main loop to display camera feed"""
        print("\n=== Pepper Camera Viewer with Rep Counter ===")
        print("Controls:")
        print("  'q' - Quit")
        print("  's' - Start/Stop squat tracking")
        print("  'r' - Start row tracking")
        print("  'p' - Pause tracking")
        print("  'c' - Reset rep count")
        print("  'f' - Save current frame")
        print("============================================\n")
        
        frame_count = 0
        
        try:
            while True:
                frame = self.get_frame()
                
                if frame is not None:
                    frame_count += 1
                    
                    # Process frame with pose estimation
                    frame = self.process_frame(frame)
                    
                    # Draw info overlay
                    cv2.rectangle(frame, (10, 10), (300, 150), (0, 0, 0), -1)
                    cv2.rectangle(frame, (10, 10), (300, 150), (0, 255, 0), 2)
                    
                    cv2.putText(frame, f"Exercise: {self.exercise_type.value.upper()}", (20, 35),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    cv2.putText(frame, f"Reps: {self.rep_count}", (20, 70),
                               cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
                    cv2.putText(frame, f"Phase: {self.phase.value}", (20, 105),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    
                    status = "ACTIVE" if self.is_active else "PAUSED"
                    color = (0, 255, 0) if self.is_active else (0, 0, 255)
                    cv2.putText(frame, f"Status: {status}", (20, 135),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                    
                    # Display
                    cv2.imshow("Pepper's View - FITBOT", frame)
                    
                    # Handle keyboard input
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q'):
                        print("\nQuitting...")
                        break
                    elif key == ord('s'):
                        self.exercise_type = ExerciseType.SQUAT
                        self.is_active = True
                        self.rep_count = 0
                        self.in_down_position = False
                        self.in_up_position = False
                        self.rep_cooldown = 0
                        print("Started squat tracking")
                    elif key == ord('r'):
                        self.exercise_type = ExerciseType.ROW
                        self.is_active = True
                        self.rep_count = 0
                        self.in_down_position = False
                        self.in_up_position = False
                        self.rep_cooldown = 0
                        print("Started row tracking")
                    elif key == ord('p'):
                        self.is_active = not self.is_active
                        print(f"Tracking {'resumed' if self.is_active else 'paused'}")
                    elif key == ord('c'):
                        self.rep_count = 0
                        self.in_down_position = False
                        self.in_up_position = False
                        self.rep_cooldown = 0
                        self.publish_rep_count()
                        print("Rep count reset")
                    elif key == ord('f'):
                        filename = f"pepper_frame_{frame_count}.jpg"
                        cv2.imwrite(filename, frame)
                        print(f"Saved frame to {filename}")
                else:
                    print("Waiting for frame...")
                    
        except KeyboardInterrupt:
            print("\n\nStopped by user")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Cleanup camera subscription"""
        self.pose.close()
        
        # Stop MQTT
        try:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
        except:
            pass
        
        if self.camera_handle is not None:
            try:
                self.video.unsubscribe(self.camera_handle)
                print("Camera unsubscribed")
            except Exception as e:
                print(f"Error during cleanup: {e}")
        
        cv2.destroyAllWindows()

def main():
    parser = argparse.ArgumentParser(description="View Pepper's camera feed")
    parser.add_argument("--pepper-ip", type=str, default="salt.hcr-lab",
                       help="Pepper robot IP address (default: salt.hcr-lab)")
    parser.add_argument("--pepper-port", type=int, default=9559,
                       help="Pepper NAOqi port (default: 9559)")
    parser.add_argument("--exercise", type=str, default="squat",
                       choices=["squat", "row"],
                       help="Exercise type to track (default: squat)")
    args = parser.parse_args()
    
    viewer = PepperCameraViewer(args.pepper_ip, args.pepper_port)
    
    # Set exercise type from argument
    if args.exercise == "squat":
        viewer.exercise_type = ExerciseType.SQUAT
    elif args.exercise == "row":
        viewer.exercise_type = ExerciseType.ROW
    
    # Reset count and publish initial state
    viewer.rep_count = 0
    viewer.in_down_position = False
    viewer.in_up_position = False
    viewer.rep_cooldown = 0
    viewer.publish_rep_count()
    
    print(f"Starting {args.exercise} tracking...")
    viewer.run()

if __name__ == "__main__":
    main()
