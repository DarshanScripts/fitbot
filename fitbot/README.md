## Pose Detection System
```mermaid
flowchart TB
    CAM["Pepper Camera"] --> MP["MediaPipe Pose Detection"]
    
    MP --> ANGLE["Angle Calculation"]
    
    ANGLE --> CHECK{"Analyze Movement"}
    
    CHECK -->|Squats| SQUAT["Hip Angle Analysis"]
    CHECK -->|Rows| ROW["Elbow Angle Analysis"]
    
    SQUAT --> COUNT["Repetition Counter"]
    ROW --> COUNT
    
    COUNT --> OUTPUT["MQTT Publisher"]
    
    OUTPUT --> FEEDBACK["Continue/Stop"]
```
