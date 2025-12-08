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
