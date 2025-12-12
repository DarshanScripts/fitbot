# FITBOT Demo Images Setup

## How to Add Your Demo Images

Place your demo image/GIF files in this folder:
- `squat_demo.gif` - Animated GIF showing proper squat form
- `row_demo.gif` - Animated GIF showing proper dumbbell row form

**Note:** Pepper's tablet uses the "Show image" node which only supports images (not videos or HTML).

## Supported Formats

- **GIF** (recommended - supports animation!)
- PNG
- JPG/JPEG

## Image Specifications (Recommended)

- **Resolution**: 800x600 or similar (fits Pepper's tablet)
- **Format**: Animated GIF for exercise demonstrations
- **File size**: Keep under 5MB for fast loading

## How It Works

1. When a user selects an exercise (squats or rows), the flow displays a demo image on Pepper's tablet
2. The "Show image" node loads the animated GIF showing proper exercise form
3. Pepper simultaneously explains the technique verbally

## Creating Animated GIFs

You can create GIFs from videos using:
- **Online**: ezgif.com, giphy.com
- **ffmpeg**: `ffmpeg -i video.mp4 -vf "fps=10,scale=480:-1" output.gif`
- **GIMP**: Open video as layers, export as GIF

## Sample Demo GIFs

You can download free exercise GIFs from:
- [Giphy](https://giphy.com/search/exercise-form)
- [Tenor](https://tenor.com/search/squat-form-gifs)
- Create from YouTube videos using ezgif.com

Rename the files to `squat_demo.gif` and `row_demo.gif`.
