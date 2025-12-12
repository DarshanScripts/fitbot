# FITBOT Images

This directory contains visual assets for the FITBOT flow to enhance user experience.

## Required Images

### 1. `fitbot_welcome.png`
**Purpose**: Welcome screen shown when FITBOT session starts
**Specifications**:
- **Size**: 1280x800px (Pepper tablet resolution)
- **Content**: 
  - FITBOT logo or mascot
  - Welcome text: "Welcome to FITBOT!"
  - Tagline: "Your Personal Fitness Coach"
  - Colorful, motivating design
- **Colors**: Bright, energetic (blues, greens, oranges)
- **Format**: PNG with transparency support

**Design Tips**:
- Keep text large and readable
- Use fitness-themed imagery (dumbbells, people exercising)
- Include Pepper robot silhouette if possible
- Make it friendly and approachable

---

### 2. `exercise_menu.png`
**Purpose**: Side-by-side comparison showing exercise options
**Specifications**:
- **Size**: 1280x800px (Pepper tablet resolution)
- **Layout**: Split screen (50/50 or 60/40)
- **Content**:
  - **Left side**: Squat image + text "SQUATS"
    - Show person doing squat (silhouette or photo)
    - Target muscles: Legs, Glutes
    - Icon: 🦵
  - **Right side**: Row image + text "ROWS"
    - Show person doing dumbbell row (silhouette or photo)
    - Target muscles: Back, Arms
    - Icon: 💪
- **Additional elements**:
  - Title at top: "Choose Your Exercise"
  - Instructions: "Say SQUATS or ROWS"
  - Visual divider between options
- **Colors**: High contrast for visibility
- **Format**: PNG

**Design Tips**:
- Use clear, simple illustrations
- Make each side visually distinct (different colors)
- Keep text minimal but clear
- Ensure images are recognizable at a glance
- Consider using exercise form diagrams

---

## How to Create These Images

### Option 1: Using Canva (Easiest)
1. Go to https://canva.com
2. Create custom size: 1280x800px
3. Search for fitness templates
4. Add text, icons, and images
5. Export as PNG

### Option 2: Using GIMP (Free)
1. Install GIMP: `sudo apt install gimp`
2. Create new image: 1280x800px
3. Use text tool and shape tools
4. Import exercise photos/silhouettes
5. Export as PNG

### Option 3: Using Python (Programmatic)
See `create_fitbot_images.py` for automated generation

### Option 4: Using Figma (Professional)
1. Go to https://figma.com
2. Create 1280x800 frame
3. Design with components and assets
4. Export as PNG

---

## Quick Placeholder Solution

If you need to test the flow immediately, create simple colored rectangles with text:

```bash
# Install ImageMagick
sudo apt install imagemagick

# Create welcome screen
convert -size 1280x800 xc:'#2196F3' \
  -gravity center \
  -pointsize 72 -fill white -annotate +0-100 "FITBOT" \
  -pointsize 36 -annotate +0+0 "Your Personal Fitness Coach" \
  -pointsize 24 -annotate +0+60 "Let's Get Moving!" \
  /home/darshan/Desktop/hmi-lab-scenario/node-red/static/images/fitbot_welcome.png

# Create exercise menu
convert -size 1280x800 xc:white \
  \( -size 640x800 xc:'#4CAF50' -gravity center -pointsize 64 -fill white -annotate +0-100 "SQUATS" -pointsize 32 -annotate +0+0 "Legs & Glutes" -annotate +0+60 "🦵" \) -geometry +0+0 -composite \
  \( -size 640x800 xc:'#FF9800' -gravity center -pointsize 64 -fill white -annotate +0-100 "ROWS" -pointsize 32 -annotate +0+0 "Back & Arms" -annotate +0+60 "💪" \) -geometry +640+0 -composite \
  /home/darshan/Desktop/hmi-lab-scenario/node-red/static/images/exercise_menu.png
```

---

## Testing the Images

After creating the images:

1. **Verify files exist**:
   ```bash
   ls -lh /home/darshan/Desktop/hmi-lab-scenario/node-red/static/images/
   ```

2. **Check image dimensions**:
   ```bash
   identify /home/darshan/Desktop/hmi-lab-scenario/node-red/static/images/*.png
   ```

3. **Test in browser**:
   - Navigate to: `http://localhost:1880/static/images/fitbot_welcome.png`
   - Navigate to: `http://localhost:1880/static/images/exercise_menu.png`

4. **Deploy and test flow**:
   - Import updated `fitbot_flow.json` into Node-RED
   - Click Deploy
   - Trigger Start node
   - Verify images appear on Pepper's tablet

---

## Free Image Resources

### Exercise Photos/Illustrations:
- **Unsplash**: https://unsplash.com/s/photos/exercise (free stock photos)
- **Pexels**: https://www.pexels.com/search/fitness/ (free stock photos)
- **Flaticon**: https://www.flaticon.com/ (free icons, requires attribution)
- **The Noun Project**: https://thenounproject.com/ (simple icons)

### Fitness Silhouettes:
- **Freepik**: https://www.freepik.com/vectors/fitness-silhouette
- **Vecteezy**: https://www.vecteezy.com/free-vector/exercise

### Fonts for Impact:
- **Montserrat**: Modern, bold
- **Roboto**: Clean, readable
- **Bebas Neue**: Athletic, strong

---

## Current Status

- [ ] `fitbot_welcome.png` - Not created yet
- [ ] `exercise_menu.png` - Not created yet

**Next Steps**: Run the ImageMagick commands above to create placeholder images, or design custom ones using Canva/GIMP.
