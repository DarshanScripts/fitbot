#!/usr/bin/env python3
"""
Error handling module for FITBOT video processing
Handles camera errors, frame processing errors, and pose detection failures
"""

import cv2
import logging
from enum import Enum
from typing import Optional, Callable
from functools import wraps

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ErrorType(Enum):
    """Types of errors that can occur during video processing"""
    CAMERA_NOT_FOUND = "camera_not_found"
    CAMERA_DISCONNECTED = "camera_disconnected"
    FRAME_READ_FAILED = "frame_read_failed"
    POSE_DETECTION_FAILED = "pose_detection_failed"
    INVALID_FRAME = "invalid_frame"
    PROCESSING_TIMEOUT = "processing_timeout"
    MEDIAPIPE_ERROR = "mediapipe_error"
    MQTT_ERROR = "mqtt_error"
    INVALID_FRAME = "invalid_frame"
    PROCESSING_TIMEOUT = "processing_timeout"
    MEDIAPIPE_ERROR = "mediapipe_error"
    MQTT_ERROR = "mqtt_error"


class VideoProcessingError(Exception):
    """Base exception for video processing errors"""
    def __init__(self, error_type: ErrorType, message: str, recoverable: bool = True):
        self.error_type = error_type
        self.message = message
        self.recoverable = recoverable
        super().__init__(self.message)


class CameraError(VideoProcessingError):
    """Exception raised for camera-related errors"""
    def __init__(self, message: str, recoverable: bool = False):
        super().__init__(ErrorType.CAMERA_NOT_FOUND, message, recoverable)


class FrameError(VideoProcessingError):
    """Exception raised for frame reading/processing errors"""
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(ErrorType.FRAME_READ_FAILED, message, recoverable)


class PoseDetectionError(VideoProcessingError):
    """Exception raised for pose detection errors"""
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(ErrorType.POSE_DETECTION_FAILED, message, recoverable)


class ErrorHandler:
    """Handles errors during video processing with retry logic"""
    
    def __init__(self, max_retries: int = 3, enable_logging: bool = True):
        self.max_retries = max_retries
        self.enable_logging = enable_logging
        self.error_count = {}
        self.consecutive_errors = 0
        self.max_consecutive_errors = 10
        
    def reset_error_count(self, error_type: ErrorType):
        """Reset error count for a specific error type"""
        if error_type in self.error_count:
            self.error_count[error_type] = 0
        self.consecutive_errors = 0
    
    def log_error(self, error: Exception, context: str = ""):
        """Log error with context"""
        if self.enable_logging:
            error_msg = f"{context}: {str(error)}" if context else str(error)
            logger.error(error_msg)
    
    def handle_error(self, error: VideoProcessingError, context: str = "") -> bool:
        """
        Handle a video processing error
        Returns True if error is recoverable, False otherwise
        """
        # Track error count
        if error.error_type not in self.error_count:
            self.error_count[error.error_type] = 0
        self.error_count[error.error_type] += 1
        self.consecutive_errors += 1
        
        # Log the error
        self.log_error(error, context)
        
        # Check if we've exceeded consecutive error threshold
        if self.consecutive_errors >= self.max_consecutive_errors:
            logger.critical(f"Max consecutive errors ({self.max_consecutive_errors}) reached")
            return False
        
        # Check if error is recoverable
        if not error.recoverable:
            logger.error(f"Unrecoverable error: {error.message}")
            return False
        
        # Check if we've exceeded max retries for this error type
        if self.error_count[error.error_type] > self.max_retries:
            logger.error(f"Max retries exceeded for {error.error_type.value}")
            return False
        
        return True


class CameraHandler:
    """Handles camera initialization and recovery"""
    
    def __init__(self, camera_index: int = 0, width: int = 1280, height: int = 720):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.cap: Optional[cv2.VideoCapture] = None
        
    def initialize_camera(self) -> cv2.VideoCapture:
        """
        Initialize camera with error handling
        Raises CameraError if camera cannot be opened
        """
        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            
            if not self.cap.isOpened():
                raise CameraError(
                    f"Cannot open camera {self.camera_index}",
                    recoverable=False
                )
            
            # Set camera properties
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            
            # Verify camera is working by reading a test frame
            ret, frame = self.cap.read()
            if not ret or frame is None:
                self.cap.release()
                raise CameraError(
                    f"Camera {self.camera_index} opened but cannot read frames",
                    recoverable=False
                )
            
            logger.info(f"Camera {self.camera_index} initialized successfully")
            return self.cap
            
        except cv2.error as e:
            raise CameraError(f"OpenCV error initializing camera: {str(e)}", recoverable=False)
    
    def reconnect_camera(self) -> bool:
        """
        Attempt to reconnect to camera after disconnection
        Returns True if successful, False otherwise
        """
        try:
            if self.cap is not None:
                self.cap.release()
            
            logger.info(f"Attempting to reconnect camera {self.camera_index}")
            self.cap = self.initialize_camera()
            return True
            
        except CameraError as e:
            logger.error(f"Failed to reconnect camera: {e.message}")
            return False
    
    def read_frame_safe(self) -> tuple[bool, Optional[cv2.Mat]]:
        """
        Safely read a frame from camera with error handling
        Returns (success, frame) tuple
        """
        if self.cap is None or not self.cap.isOpened():
            raise CameraError("Camera not initialized or disconnected")
        
        try:
            ret, frame = self.cap.read()
            
            if not ret:
                raise FrameError("Failed to read frame from camera")
            
            if frame is None or frame.size == 0:
                raise FrameError("Received empty frame from camera")
            
            return True, frame
            
        except cv2.error as e:
            raise FrameError(f"OpenCV error reading frame: {str(e)}")
    
    def release(self):
        """Release camera resources"""
        if self.cap is not None:
            self.cap.release()
            logger.info(f"Camera {self.camera_index} released")


class FrameValidator:
    """Validates video frames before processing"""
    
    @staticmethod
    def is_valid_frame(frame) -> bool:
        """Check if frame is valid for processing"""
        if frame is None:
            logger.warning("Frame is None")
            return False
        
        if not hasattr(frame, 'shape'):
            logger.warning("Frame is not a valid image format")
            return False
        
        if frame.size == 0:
            logger.warning("Frame is empty")
            return False
        
        # Check minimum dimensions
        if frame.shape[0] < 100 or frame.shape[1] < 100:
            logger.warning(f"Frame too small: {frame.shape}")
            return False
        
        return True
    
    @staticmethod
    def validate_landmarks(landmarks) -> bool:
        """Validate pose landmarks are present and valid"""
        if landmarks is None:
            return False
        
        if not hasattr(landmarks, 'landmark'):
            return False
        
        # Check if we have minimum required landmarks
        if len(landmarks.landmark) < 33:  # MediaPipe has 33 pose landmarks
            logger.warning("Insufficient landmarks detected")
            return False
        
        return True


def retry_on_error(max_retries: int = 3, error_types: tuple = (Exception,)):
    """
    Decorator to retry function on specific errors
    
    Args:
        max_retries: Maximum number of retry attempts
        error_types: Tuple of exception types to catch and retry
    """
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            retries = 0
            while retries < max_retries:
                try:
                    return func(*args, **kwargs)
                except error_types as e:
                    retries += 1
                    logger.warning(f"Attempt {retries}/{max_retries} failed: {str(e)}")
                    if retries >= max_retries:
                        raise
            return None
        return wrapper
    return decorator


def safe_process_frame(func: Callable):
    """
    Decorator to safely process video frames with error handling
    Catches and logs errors, returns None on failure
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except PoseDetectionError as e:
            logger.warning(f"Pose detection failed: {e.message}")
            return None
        except FrameError as e:
            logger.error(f"Frame processing error: {e.message}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in {func.__name__}: {str(e)}")
            return None
    return wrapper


# Example usage and testing
if __name__ == "__main__":
    print("Error Handling Module for FITBOT Video Processing")
    print("=" * 50)
    
    # Test error handler
    error_handler = ErrorHandler(max_retries=3)
    
    # Simulate some errors
    try:
        raise FrameError("Test frame error")
    except VideoProcessingError as e:
        recoverable = error_handler.handle_error(e, "Test context")
        print(f"Error recoverable: {recoverable}")
    
    # Test camera handler
    camera_handler = CameraHandler(camera_index=0)
    try:
        cap = camera_handler.initialize_camera()
        print("Camera initialized successfully")
        
        ret, frame = camera_handler.read_frame_safe()
        if ret:
            print(f"Frame read successfully: {frame.shape}")
        
        camera_handler.release()
    except CameraError as e:
        print(f"Camera error: {e.message}")
    
    print("=" * 50)
