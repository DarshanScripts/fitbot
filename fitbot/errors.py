#!/usr/bin/env python3
"""
Error handling module for FITBOT video processing
Handles camera errors, frame processing errors, and pose detection failures
"""

import cv2
import logging
from enum import Enum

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
