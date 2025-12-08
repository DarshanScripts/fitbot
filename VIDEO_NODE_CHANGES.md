# Video Node Implementation Guide 🎬

**Purpose**: This document explains all the changes made to add video playback support to the Pepper robot Node-RED system.

---

## 📌 Overview

**What was added?** A complete video playback system that allows Pepper robot to display videos on its tablet screen through Node-RED.

**Why was it needed?** The existing "Show Image" node only supported PNG/JPEG/JPG formats. GIF animations and video files were not supported, limiting the ability to show dynamic demonstrations (like exercise videos).

**What does it do?** Enables users to play MP4, WebM, GIF, and other video formats on Pepper's tablet by simply providing a URL in Node-RED.

---

## 🏗️ Architecture Overview

```
┌────────────────────┐
│   Node-RED Flow    │  User creates flow with "Show Video" node
└─────────┬──────────┘
          │ HTTP POST
          ↓
┌────────────────────┐
│  Show Video Node   │  Custom Node-RED node (showVideo.js)
│  (Node-RED)        │  - Validates video URL
└─────────┬──────────┘  - Sends request to REST server
          │ Socket.IO: /robot/tablet/video
          ↓
┌────────────────────┐
│  REST Server       │  Flask backend (video.py endpoint)
│  (Pepper)          │  - Receives video URL
└─────────┬──────────┘  - Generates video player page
          │ NAOqi ALTabletService
          ↓
┌────────────────────┐
│  Pepper Tablet     │  HTML5 video player (video.html)
│  (Browser)         │  - Displays video full-screen
└────────────────────┘  - Autoplay + Loop enabled
```

---

## 📁 Files Added

### 1. **Backend REST Endpoint**

#### File: `pepper-middleware/rest-server/package/endpoints/robot/video.py`

**Purpose**: Handles video display requests from Node-RED and tells Pepper to show the video.

**What it does**:
- Receives video URL from Node-RED via Socket.IO (`/robot/tablet/video`)
- Creates a video player page URL with the video URL as parameter
- Calls Pepper's `ALTabletService` to load the video player page
- Shows the tablet webview to display the video

**Key Code**:
```python
@socketio.on("/robot/tablet/video")
@app.route("/robot/tablet/video", methods=["POST"])
def show_video(url=None):
    """Display a video on Pepper's tablet"""
    # URL encode the video URL
    video_url = urllib.parse.quote(str(url))
    
    # Generate the video player page URL
    page_url = f"http://{FLASK_IP}:{FLASK_PORT}/video?url={video_url}"
    
    # Load the page on Pepper's tablet
    result = tablet.loadUrl(page_url, _async=True)
    tablet.showWebview()
    
    # Emit success/error events
    if result:
        socketio.emit("/robot/tablet/video/success")
    else:
        socketio.emit("/robot/tablet/video/error")
```

**Dependencies**:
- `urllib.parse`: For URL encoding
- `tablet` (ALTabletService): NAOqi service to control Pepper's tablet
- `socketio`: For real-time communication with Node-RED

---

#### File: `pepper-middleware/rest-server/package/templates/video.html`

**Purpose**: HTML5 video player page that displays on Pepper's tablet.

**What it does**:
- Full-screen responsive video player
- Automatically plays video when loaded
- Loops video continuously
- Muted to ensure autoplay works (browsers block autoplay with sound)
- Black background for better viewing

**Key Features**:
```html
<video autoplay loop muted playsinline>
    <source src="{{ video_url }}" type="video/mp4">
    <source src="{{ video_url }}" type="video/webm">
    <source src="{{ video_url }}" type="video/ogg">
</video>
```

**Styling**:
- `width: 100vw; height: 100vh` - Full screen
- `object-fit: contain` - Maintains aspect ratio
- `background: black` - Clean background

---

### 2. **Node-RED Custom Node**

#### File: `node-red/nodes/pepper/showVideo/showVideo.js`

**Purpose**: The Node-RED node implementation (backend logic).

**What it does**:
- Defines the "Show Video" node behavior
- Validates video URLs (checks format and accessibility)
- Sends video display requests to Pepper's REST server
- Handles connection management
- Manages node state and error handling

**Key Components**:

```javascript
function ShowVideoNode(config) {
    RED.nodes.createNode(this, config);
    
    // Get ConnectionHelper for Pepper communication
    this.connectionHelper = getConnectionHelper(this);
    
    // When node receives input
    this.on("input", async (msg) => {
        const url = config.url || msg.payload;
        
        // Validate URL format and accessibility
        await validateUrl(url);
        
        // Send to Pepper via Socket.IO
        this.connectionHelper.socket.emit(
            "/robot/tablet/video",
            url
        );
    });
}
```

**URL Validation**:
```javascript
async function validateUrl(url) {
    // Check file extension
    const videoRegex = /\.(mp4|webm|ogg|mov|avi|mkv|gif).*$/i;
    
    if (!videoRegex.test(url)) {
        // Try HEAD request to check content-type
        const response = await got.head(url);
        if (!response.headers['content-type'].includes('video')) {
            throw new Error('Invalid video URL');
        }
    }
}
```

**Dependencies**:
- `got`: HTTP library for URL validation
- `ConnectionHelper`: Manages connection to Pepper's REST server
- `EventPubSub`: Event system for node state management

---

#### File: `node-red/nodes/pepper/showVideo/showVideo.html`

**Purpose**: The Node-RED node UI definition (frontend).

**What it does**:
- Defines how the node appears in Node-RED palette
- Creates the configuration dialog (where users enter video URL)
- Provides help documentation visible in Node-RED

**Node Definition**:
```javascript
RED.nodes.registerType("Show video", {
    category: "Pepper",           // Appears in Pepper category
    color: "#C0C0C0",             // Silver/gray color
    icon: "fa-video-camera",      // Font-awesome icon
    inputs: 1,                    // Has one input port
    outputs: 1,                   // Has one output port
    
    defaults: {
        name: { value: "" },
        url: { 
            value: "",
            required: true,
            validate: RED.validators.regex(/\.(mp4|webm|ogg|mov|avi|mkv|gif).*$/i)
        }
    }
});
```

**Configuration Dialog**:
```html
<div class="form-row">
    <label for="node-input-url">Video URL</label>
    <input type="text" id="node-input-url" placeholder="http://example.com/video.mp4">
</div>
```

---

## 📝 Files Modified

### 1. **REST Server Entry Point**

#### File: `pepper-middleware/rest-server/app.py`

**Change**: Added import for the new video endpoint.

**Before**:
```python
# Existing imports
from package.endpoints.robot.image import *
from package.endpoints.robot.tablet import *
```

**After**:
```python
# Existing imports
from package.endpoints.robot.image import *
from package.endpoints.robot.tablet import *
from package.endpoints.robot.video import *  # ← NEW LINE
```

**Why**: This registers the `/robot/tablet/video` endpoint so Flask knows to handle those requests.

---

### 2. **Page Generator (Video Player Route)**

#### File: `pepper-middleware/rest-server/package/endpoints/page_generator.py`

**Change**: Added route to serve the video player page.

**Added Code**:
```python
import urllib.parse  # ← NEW IMPORT

@app.route("/video")
def get_video_page():
    """Serve the video player page with the video URL"""
    video_url = request.args.get("url", "")
    # Decode the URL-encoded video URL
    video_url = urllib.parse.unquote(video_url)
    # Render video.html template with the video URL
    return render_template("video.html", video_url=video_url)
```

**Why**: When Pepper's tablet loads `http://rest-server:5000/video?url=...`, this route handles it and returns the video player HTML page with the correct video URL inserted.

---

### 3. **Node Package Registration**

#### File: `node-red/nodes/pepper/package.json`

**Change**: Registered the new "Show Video" node.

**Before**:
```json
{
  "node-red": {
    "nodes": {
      "say": "say/say.js",
      "showImage": "showImage/showImage.js",
      "clearTablet": "clearTablet/clearTablet.js"
    }
  }
}
```

**After**:
```json
{
  "node-red": {
    "nodes": {
      "say": "say/say.js",
      "showImage": "showImage/showImage.js",
      "showVideo": "showVideo/showVideo.js",  // ← NEW LINE
      "clearTablet": "clearTablet/clearTablet.js"
    }
  }
}
```

**Why**: This tells Node-RED that the `showVideo` node exists and where to find its implementation file.

---

### 4. **FITBOT Flow Updates**

#### File: `fitbot/fitbot_flow.json`

**Change**: Updated 4 nodes from "Show Image" to "Show Video" and changed file extensions from `.gif` to `.mp4`.

**Nodes Updated**:
1. `fitbot_squat_show_tablet` - Shows squat demo on tablet
2. `fitbot_row_show_tablet` - Shows row demo on tablet
3. `fitbot_squat_show_card` - Shows squat form card
4. `fitbot_row_show_card` - Shows row form card

**Before**:
```json
{
  "id": "fitbot_squat_show_tablet",
  "type": "Show image",
  "name": "Show Squat Demo",
  "url": "http://localhost:1880/static/videos/squat_demo.gif"
}
```

**After**:
```json
{
  "id": "fitbot_squat_show_tablet",
  "type": "Show video",
  "name": "Show Squat Demo",
  "url": "http://localhost:1880/static/videos/squat_demo.mp4"
}
```

**Why**: The old "Show Image" node couldn't display GIF files. The new "Show Video" node supports MP4 and other video formats.

---

## 🔄 Mirrored Changes

**Important**: All changes were made in **two locations**:

1. **Main project**: `/home/darshan/Desktop/hmi-lab-scenario/`
2. **Standalone version**: `/home/darshan/Desktop/hmi-lab-scenario/node-red-standalone/`

This ensures both versions have the video node feature.

---

## 🐳 Docker Configuration

**No changes required** to Docker files! The existing setup already supports the new feature:

### Volume Mounts (docker-compose_pepper.yml)
```yaml
node-red:
  volumes:
    - ./node-red/nodes/pepper/:/nodes/pepper/:ro
```

This mount automatically includes the new `showVideo/` directory.

### Auto-Reload
The Node-RED container uses **nodemon** which automatically detects file changes and restarts Node-RED, so new nodes are picked up automatically.

---

## 🔌 How Data Flows

Let's trace what happens when you click a "Show Video" node:

### Step 1: User Triggers Node
```
User clicks inject button in Node-RED
    ↓
Inject node sends message to Show Video node
```

### Step 2: Node-RED Processing
```javascript
// showVideo.js receives the message
ShowVideoNode.on("input", async (msg) => {
    const url = config.url;  // e.g., "http://localhost:1880/static/videos/squat.mp4"
    
    // Validate URL
    await validateUrl(url);  // ✅ Checks if it's a valid video
    
    // Send to Pepper
    socket.emit("/robot/tablet/video", url);
});
```

### Step 3: REST Server Receives Request
```python
# video.py handles the request
@socketio.on("/robot/tablet/video")
def show_video(url):
    # url = "http://localhost:1880/static/videos/squat.mp4"
    
    # URL encode: "http%3A//localhost%3A1880/static/videos/squat.mp4"
    encoded_url = urllib.parse.quote(url)
    
    # Create page URL: "http://192.168.1.100:5000/video?url=http%3A//..."
    page_url = f"http://{FLASK_IP}:{FLASK_PORT}/video?url={encoded_url}"
    
    # Tell Pepper to load this page
    tablet.loadUrl(page_url)
    tablet.showWebview()
```

### Step 4: Page Generator Serves HTML
```python
# page_generator.py handles /video route
@app.route("/video")
def get_video_page():
    # Get URL parameter: "http%3A//localhost%3A1880/static/videos/squat.mp4"
    video_url = request.args.get("url")
    
    # Decode: "http://localhost:1880/static/videos/squat.mp4"
    video_url = urllib.parse.unquote(video_url)
    
    # Render video.html with this URL
    return render_template("video.html", video_url=video_url)
```

### Step 5: Pepper Displays Video
```html
<!-- video.html loads in Pepper's tablet browser -->
<video autoplay loop muted playsinline>
    <source src="http://localhost:1880/static/videos/squat.mp4" type="video/mp4">
</video>
<!-- Video plays automatically and loops -->
```

---

## 🆚 Comparison: Before vs After

### Before (Show Image Node)
```
Limitations:
✅ PNG files - Supported
✅ JPEG files - Supported  
✅ JPG files - Supported
❌ GIF files - NOT supported
❌ MP4 videos - NOT supported
❌ WebM videos - NOT supported
❌ Any video format - NOT supported
```

### After (Show Video Node)
```
Capabilities:
✅ MP4 videos - Supported
✅ WebM videos - Supported
✅ OGG videos - Supported
✅ MOV videos - Supported
✅ AVI videos - Supported
✅ MKV videos - Supported
✅ GIF animations - Supported
✅ Autoplay - Enabled
✅ Loop - Enabled
✅ Full-screen - Enabled
```

---

## 🧪 Testing

### Test Flow Created
Two test flows were created to verify functionality:

#### 1. `fitbot/test_video_simple.json`
- Minimal test: Just inject → Show Video → Debug
- Uses online sample video (Big Buck Bunny 1MB)
- Quick verification that video node works

#### 2. `fitbot/test_video_flow.json`
- Complete test: inject → Say → Show Video → Say → Debug
- Tests integration with speech nodes
- Includes "Clear Tablet" button

### How to Test
```bash
# 1. Start containers
cd /home/darshan/Desktop/hmi-lab-scenario
docker compose -f docker-compose_pepper.yml up -d

# 2. Open Node-RED
# Browser: http://localhost:1880

# 3. Import test flow
# Menu → Import → Select fitbot/test_video_simple.json

# 4. Deploy and click "▶ Play Video" button

# 5. Monitor logs
docker compose -f docker-compose_pepper.yml logs -f rest-server-pepper
```

---

## 🔍 Debugging Guide

### Check if Node is Registered
```bash
# Verify node is loaded in Node-RED
curl -s http://localhost:1880/nodes | grep -i "show.*video"

# Expected output: RED.nodes.registerType("Show video", {...
```

### Check Files in Container
```bash
# List showVideo directory in container
docker exec node-red-standalone-node-red-1 ls -la /nodes/pepper/showVideo/

# Expected:
# showVideo.js
# showVideo.html
# README.md
```

### Check Package Installation
```bash
# Verify node-red-contrib-pepper package
docker exec node-red-standalone-node-red-1 npm list node-red-contrib-pepper

# Expected: node-red-contrib-pepper@0.1.0 -> ./nodes/pepper
```

### View REST Server Logs
```bash
# Real-time logs from Pepper's REST server
docker compose -f docker-compose_pepper.yml logs -f rest-server-pepper

# Look for:
# - /robot/tablet/video endpoint calls
# - /video route requests
# - ALTabletService.loadUrl() calls
```

---

## 🎯 Key Concepts Explained

### Why URL Encoding?
```python
# Original URL
url = "http://localhost:1880/static/videos/squat demo.mp4"
                                                    ↑ space causes issues

# URL Encoded
encoded = "http%3A%2F%2Flocalhost%3A1880%2Fstatic%2Fvideos%2Fsquat%20demo.mp4"
                                                                      ↑ %20 = space

# Why: URLs can't contain spaces or special characters
# Solution: urllib.parse.quote() encodes them safely
```

### Why Autoplay + Muted?
```html
<video autoplay loop muted playsinline>
```

**Modern browsers block autoplay with sound** to prevent annoying users. The `muted` attribute tells the browser "this video has no sound" so autoplay is allowed.

### Why Multiple `<source>` Tags?
```html
<source src="video.mp4" type="video/mp4">
<source src="video.mp4" type="video/webm">
<source src="video.mp4" type="video/ogg">
```

**Browser fallback**: Different browsers support different formats. The browser tries each source until it finds one it can play.

### Why Socket.IO Instead of HTTP?
```javascript
// Socket.IO: Real-time, bidirectional
socket.emit("/robot/tablet/video", url);
socket.on("/robot/tablet/video/success", () => {...});

// vs. HTTP: Request-response only
fetch("/robot/tablet/video", { method: "POST", body: url });
```

**Socket.IO advantages**:
- Real-time updates (success/error events)
- Persistent connection (faster)
- Already used by other Pepper nodes (consistent)

---

## 📊 File Size Summary

```
New Files Added:
├── showVideo.js ...................... 2,692 bytes
├── showVideo.html .................... 1,557 bytes
├── video.py .......................... ~800 bytes
├── video.html ........................ ~600 bytes
├── README.md (this file) ............. ~15 KB
└── test_video_simple.json ............ ~1 KB
                                        ─────────
                                        ~22 KB total

Modified Files:
├── app.py ............................ +1 line
├── page_generator.py ................. +8 lines
├── package.json ...................... +1 line
└── fitbot_flow.json .................. 4 nodes updated
```

---

## 🚀 Deployment Checklist

When deploying to a new system, ensure:

- [ ] All new files are present in `node-red/nodes/pepper/showVideo/`
- [ ] All new files are present in `pepper-middleware/rest-server/`
- [ ] `package.json` includes `showVideo` entry
- [ ] `app.py` imports `video` module
- [ ] `page_generator.py` has `/video` route
- [ ] Docker containers are rebuilt: `./buildAll.sh`
- [ ] Node-RED browser cache is cleared: `Ctrl + F5`
- [ ] Test flow imports successfully
- [ ] Video plays on Pepper's tablet

---

## 📚 Related Documentation

- **Show Video Node README**: `node-red/nodes/pepper/showVideo/README.md`
- **Test Flows**: `fitbot/test_video_*.json`
- **FITBOT Flow**: `fitbot/fitbot_flow.json`

---

## 🤝 Contributing

If you need to modify the video node:

### Adding New Video Formats
Edit the regex in `showVideo.html` and `showVideo.js`:
```javascript
// Add |newformat to the regex
RED.validators.regex(/\.(mp4|webm|ogg|mov|avi|mkv|gif|newformat).*$/i)
```

### Changing Video Player Behavior
Edit `pepper-middleware/rest-server/package/templates/video.html`:
```html
<!-- Remove loop to play once -->
<video autoplay muted playsinline>

<!-- Add controls for user interaction -->
<video autoplay loop muted playsinline controls>
```

### Adding Video Controls
Modify `video.html` to add play/pause/volume controls:
```html
<video id="videoPlayer" autoplay loop muted playsinline controls>
<script>
  const video = document.getElementById('videoPlayer');
  // Add custom control logic here
</script>
```

---

## 📝 Summary

**What was implemented:**
- Complete video playback system for Pepper robot
- Custom Node-RED node with validation
- REST API endpoint for video display
- HTML5 video player with autoplay/loop
- Test flows for verification

**Technologies used:**
- **Node-RED**: Custom node development
- **Python/Flask**: REST API
- **Socket.IO**: Real-time communication
- **NAOqi**: Pepper robot SDK (ALTabletService)
- **HTML5**: Video player
- **Docker**: Containerization

**Result:**
Users can now display MP4, WebM, GIF, and other video formats on Pepper's tablet by simply adding a "Show Video" node to their Node-RED flow and providing a video URL. The video automatically plays full-screen, loops continuously, and integrates seamlessly with other Pepper nodes like "Say" and "Clear Tablet".

---

**Created by**: HMI Lab Team  
**Date**: December 7, 2025  
**Version**: 1.0
