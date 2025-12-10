# Show Video Node 📹

A custom Node-RED node for displaying videos on Pepper robot's tablet screen.

## 📋 Table of Contents
- [What Does This Node Do?](#what-does-this-node-do)
- [Supported Video Formats](#supported-video-formats)
- [How to Use](#how-to-use)
- [Configuration](#configuration)
- [Examples](#examples)
- [Troubleshooting](#troubleshooting)
- [Technical Details](#technical-details)

---

## 🎯 What Does This Node Do?

The **Show Video** node allows you to display videos on Pepper robot's tablet screen. This is useful for:

- 🏋️ Showing exercise demonstrations (e.g., squats, rows)
- 📚 Displaying educational content
- 🎬 Playing animations or instructions
- 🔄 Looping videos continuously

**Simple Explanation**: Think of this node as a "play video" button for Pepper's tablet. You give it a video URL, and Pepper shows that video on its screen!

---

## 📦 Supported Video Formats

The node supports the following video formats:

| Format | Extension | Best For |
|--------|-----------|----------|
| MP4 | `.mp4` | ✅ **Recommended** - Works everywhere |
| WebM | `.webm` | Good for web, smaller file sizes |
| OGG | `.ogg` | Open format, good compatibility |
| MOV | `.mov` | Apple/iPhone videos |
| AVI | `.avi` | Older format, widely compatible |
| MKV | `.mkv` | High quality, large files |
| GIF | `.gif` | Animated images (now supported!) |

**💡 Tip**: We recommend using **MP4 format** as it has the best compatibility with Pepper's tablet browser.

---

## 🚀 How to Use

### Basic Usage

1. **Drag and drop** the "Show Video" node from the Pepper category into your flow
2. **Double-click** the node to configure it
3. **Enter a video URL** in the configuration panel
4. **Connect** it to other nodes in your flow
5. **Deploy** your flow
6. **Trigger** the node to play the video!

### Quick Example Flow

```
[Inject] → [Show Video] → [Debug]
    ↓
  Click         
```

**What happens:**
1. Click the inject button
2. Video plays on Pepper's tablet
3. Debug node shows confirmation message

---

## ⚙️ Configuration

### Node Properties

When you double-click the node, you'll see these settings:

#### **Video URL** (Required)
- The web address of your video
- Can be a full URL or relative path
- **Examples:**
  - `https://example.com/videos/exercise.mp4` (online video)
  - `http://localhost:1880/static/videos/demo.mp4` (local video)
  - `/static/videos/squat.mp4` (relative path)

#### **Name** (Optional)
- A friendly name for this node
- Helps you identify it in complex flows
- **Example:** "Show Squat Demo" or "Play Exercise Video"

---

## 📝 Examples

### Example 1: Simple Video Player

**Use Case:** Play a single video when button is clicked

```
Flow:
[Inject: "Play Video"] → [Show Video: "exercise.mp4"] → [Debug]
```

**Configuration:**
- **Show Video URL:** `http://localhost:1880/static/videos/exercise.mp4`
- **Name:** "Exercise Demo"

**Result:** When you click the inject button, the exercise video plays on Pepper's tablet.

---

### Example 2: Say Then Show

**Use Case:** Pepper announces something, then shows a video

```
Flow:
[Inject] → [Say: "Let me show you"] → [Show Video] → [Say: "Now try it!"]
```

**Configuration:**
- **Say Node 1:** "Let me show you how to do a squat"
- **Show Video URL:** `https://example.com/squat_demo.mp4`
- **Say Node 2:** "Now it's your turn! Try it yourself"

**Result:** 
1. Pepper says: "Let me show you how to do a squat"
2. Video of squat demonstration plays on tablet
3. Pepper says: "Now it's your turn! Try it yourself"

---

### Example 3: Exercise Flow with Clear

**Use Case:** Show video, wait, then clear the screen

```
Flow:
[Inject] → [Say] → [Show Video] → [Delay: 10s] → [Clear Tablet]
```

**Configuration:**
- **Say:** "Watch this demonstration carefully"
- **Show Video URL:** `http://localhost:1880/static/videos/row_demo.mp4`
- **Delay:** 10 seconds
- **Clear Tablet:** (default settings)

**Result:**
1. Pepper says the message
2. Rowing exercise video plays
3. After 10 seconds, screen clears automatically

---

### Example 4: Online Video from Internet

**Use Case:** Play a video hosted on the internet

```
Flow:
[Inject] → [Show Video: Online URL] → [Debug]
```

**Configuration:**
- **Show Video URL:** `https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4`

**Result:** Plays the Big Buck Bunny sample video from Google's servers.

**💡 Tip:** Use online videos for testing without needing to host files yourself!

---

## 🔧 Troubleshooting

### Problem: Node shows "unknown: Show Video"

**Cause:** Node-RED hasn't loaded the node definition yet.

**Solution:**
1. **Hard refresh** your browser: `Ctrl + F5` (Windows/Linux) or `Cmd + Shift + R` (Mac)
2. **Restart Node-RED container:**
   ```bash
   docker compose -f docker-compose_pepper.yml restart node-red
   ```
3. **Check node registration:**
   ```bash
   docker exec node-red-standalone-node-red-1 npm list node-red-contrib-pepper
   ```

---

### Problem: Video doesn't play on Pepper's tablet

**Possible Causes & Solutions:**

#### 1. **Video URL is wrong**
- Check if the URL is accessible
- Test it in a web browser first
- Make sure there are no typos

#### 2. **Pepper is not connected**
- Verify Pepper's REST server is running:
  ```bash
  docker compose -f docker-compose_pepper.yml ps
  ```
- Check if `rest-server-pepper` shows as **healthy**

#### 3. **Video format not supported**
- Convert video to MP4 format (most compatible)
- Use online converters like CloudConvert or HandBrake

#### 4. **Network issues**
- If using online video, check internet connection
- If using local video, verify Node-RED can access the file

---

### Problem: Video shows but doesn't play

**Solutions:**
1. **Check video encoding:** MP4 with H.264 codec works best
2. **File size:** Very large videos (>100MB) may have issues
3. **Check browser console:** On Pepper's tablet, open developer tools to see errors

---

### Problem: "404 Not Found" error in logs

**Cause:** The video file or endpoint doesn't exist.

**Solution:**
1. **For local files:** Make sure the file exists in the correct directory
2. **Check static file serving:** Verify Node-RED is serving the `/static/` directory
3. **For REST endpoint:** Ensure the `/video` route is registered in `page_generator.py`

---

## 🔍 Technical Details

### How It Works

```
┌─────────────┐      ┌──────────────┐      ┌─────────────┐
│  Node-RED   │──────→│ REST Server  │──────→│   Pepper    │
│  Show Video │ HTTP  │  /video      │ NAOqi │   Tablet    │
└─────────────┘      └──────────────┘      └─────────────┘
```

**Step-by-step process:**

1. **User triggers node** (e.g., clicks inject button)
2. **Node validates URL** (checks format and accessibility)
3. **Sends request** to Pepper's REST server at `/robot/tablet/video`
4. **REST server receives** the video URL
5. **Generates video player page** using `video.html` template
6. **Calls NAOqi's ALTabletService** to load the page
7. **Video plays** on Pepper's tablet with autoplay and loop

### Video Player Features

The video player (`video.html`) has these features:

- ✅ **Autoplay**: Video starts automatically
- 🔄 **Loop**: Video repeats continuously
- 🔇 **Muted**: No audio (prevents autoplay blocking)
- 📱 **Responsive**: Full-screen display
- 🎨 **Styled**: Black background, centered video

### File Structure

```
node-red/nodes/pepper/showVideo/
├── showVideo.js        # Node logic (backend)
├── showVideo.html      # Node UI definition (frontend)
└── README.md          # This file!

pepper-middleware/rest-server/
├── package/endpoints/robot/video.py   # REST endpoint
└── package/templates/video.html       # Video player page
```

### Dependencies

**Node-RED Side:**
- `got`: HTTP requests for URL validation
- `ConnectionHelper`: Manages Pepper connection
- `EventPubSub`: Event system for state management

**REST Server Side:**
- `Flask`: Web framework
- `Socket.IO`: Real-time communication
- `ALTabletService`: NAOqi service for tablet control

---

## 🎓 For Beginners: Key Concepts

### What is a Node-RED Node?

A **node** is like a building block in Node-RED. Each node does one specific job:
- Some nodes **receive data** (like inject buttons)
- Some nodes **process data** (like function nodes)
- Some nodes **output data** (like debug nodes)
- Our **Show Video node** sends commands to Pepper!

### What is a URL?

A **URL** (Uniform Resource Locator) is like an address for a file on the internet:
- `https://example.com/video.mp4` ← Full URL to online video
- `/static/videos/demo.mp4` ← Relative path to local file

### What is Docker?

**Docker** is like a container that holds our software:
- Keeps everything organized and separate
- Makes it easy to start/stop services
- Our Node-RED and Pepper services run in Docker containers

### What is REST?

**REST** (Representational State Transfer) is a way for computers to talk to each other:
- Our Node-RED node **sends a request** to the REST server
- The REST server **does the work** (tells Pepper to show video)
- The REST server **sends back a response** (success or error)

---

## 📚 Related Nodes

### Other Pepper Nodes You Can Use:

- **Say**: Make Pepper speak text
- **Show Image**: Display images on tablet (PNG/JPEG only)
- **Clear Tablet**: Clear the tablet screen
- **LED**: Control Pepper's eye LEDs
- **Move**: Make Pepper move or gesture

### Common Flow Patterns:

```
1. Announcement + Video:
   [Say] → [Show Video]

2. Video + Confirmation:
   [Show Video] → [Say "Did you see it?"]

3. Sequential Videos:
   [Show Video 1] → [Delay] → [Show Video 2]

4. Interactive Flow:
   [MQTT In: Pose Detected] → [Show Video: Correction] → [Say: Feedback]
```

---

## 🤝 Contributing

Found a bug or have an improvement idea?

1. Check the Node-RED debug panel for errors
2. Look at Docker logs: `docker compose logs -f rest-server-pepper`
3. Test with the simple test flows in `/fitbot/test_video_*.json`
4. Report issues to your team lead with error messages

---

## 📄 License

This node is part of the HMI Lab Scenario project. See the main LICENSE file for details.

---

## 🙋 FAQ

**Q: Can I play YouTube videos?**  
A: No, YouTube videos require special embedding. You need direct video file URLs (ending in .mp4, .webm, etc.)

**Q: How long can the video be?**  
A: Technically unlimited, but shorter videos (<2 minutes) work best. The video loops automatically.

**Q: Can I stop a video once it starts?**  
A: Yes! Use the "Clear Tablet" node to stop and clear the screen.

**Q: Does the video have sound?**  
A: The player is muted by default to ensure autoplay works. For sound, you'd need to modify `video.html`.

**Q: Can I use GIF animations?**  
A: Yes! GIF files are supported and will loop automatically.

**Q: Where should I store video files?**  
A: Put them in `node-red/static/videos/` directory, then access via `http://localhost:1880/static/videos/filename.mp4`

---

## 📞 Need Help?

If you're stuck:

1. ✅ Read the [Troubleshooting](#troubleshooting) section above
2. ✅ Try the test flows in `/fitbot/test_video_simple.json`
3. ✅ Check Docker logs for error messages
4. ✅ Ask your team members
5. ✅ Review the Node-RED debug panel

---

**Happy Video Playing! 🎬🤖**
