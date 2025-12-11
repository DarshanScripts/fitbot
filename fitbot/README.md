# FitBot Flow Diagram

## Pose Detection System - How It Works
```mermaid
flowchart LR
    CAM["Pepper Camera"] --> MP["MediaPipe Pose Detection"]
    
    MP --> ANGLE["Angle Calculation"]
    
    ANGLE --> CHECK{"Analyze Movement"}
    
    CHECK -->|Squats| SQUAT["Hip Angle Analysis"]
    CHECK -->|Rows| ROW["Elbow Angle Analysis"]
    
    SQUAT --> COUNT["Repetition Counter"]
    ROW --> COUNT
    
    COUNT --> OUTPUT["MQTT Publisher"]
    
    OUTPUT --> FEEDBACK["Voice Feedback"]
```

**Purpose**: Uses computer vision and AI to monitor user exercise form, track body movements, count repetitions automatically, and provide real-time audio feedback through the Pepper robot.

---

*Generated for FitBot demonstration and documentation purposes*
