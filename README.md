# YouTube Transcript Extractor

A command-line tool that extracts transcripts from YouTube videos. It first tries to get existing subtitles/captions, and if none are available, it downloads the audio and uses OpenAI's Whisper for speech recognition.

## Features

- 🎯 **Smart transcript extraction**: First tries existing subtitles, falls back to speech recognition
- 🌍 **Multi-language support**: Works with any language available in subtitles
- 🎤 **High-quality speech recognition**: Uses OpenAI Whisper for accurate transcription
- 📝 **Clean output**: Saves transcripts as readable text files
- 🚀 **Easy to use**: Simple command-line interface

## Installation

### Prerequisites

- Python 3.7 or higher
- FFmpeg (required for audio processing)

#### Installing FFmpeg

**Windows:**
```bash
# Using chocolatey
choco install ffmpeg

# Or download from https://ffmpeg.org/download.html
```

**macOS:**
```bash
# Using homebrew
brew install ffmpeg
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt update
sudo apt install ffmpeg
```

### Install the tool

1. Clone or download this repository
2. Install Python dependencies:

```bash
pip install -r requirements.txt
```

**Note**: The first time you run the tool with speech recognition, Whisper will download its model files (~140MB for the base model).

## Usage

### Basic usage

```bash
python youtube_transcript_extractor.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

### Examples

```bash
# Extract transcript from a YouTube video
python youtube_transcript_extractor.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

# Save to a specific directory
python youtube_transcript_extractor.py "https://youtu.be/dQw4w9WgXcQ" -o ./transcripts/

# Force audio transcription (skip subtitle check)
python youtube_transcript_extractor.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --force-audio
```

### Command-line options

```
positional arguments:
  url                   YouTube video URL

options:
  -h, --help           show this help message and exit
  -o OUTPUT, --output OUTPUT
                       Output directory (default: current directory)
  --force-audio        Skip subtitle check and force audio transcription
```

## How it works

1. **Extract video ID** from the YouTube URL
2. **Check for existing subtitles** using YouTube's API
   - Prioritizes manually created subtitles (more accurate)
   - Falls back to auto-generated subtitles
   - Supports multiple languages
3. **If no subtitles found**:
   - Downloads audio using yt-dlp
   - Transcribes using OpenAI Whisper
   - Cleans up temporary files
4. **Saves transcript** as a text file with video title

## Output

The tool creates a text file named `{video_title}_transcript.txt` containing:
- Video title
- Full transcript text
- Proper formatting for readability

## Supported URL formats

- `https://www.youtube.com/watch?v=VIDEO_ID`
- `https://youtu.be/VIDEO_ID`
- `https://youtube.com/embed/VIDEO_ID`

## Troubleshooting

### Common issues

**"FFmpeg not found"**
- Make sure FFmpeg is installed and in your PATH

**"No module named 'torch'"**
- Install PyTorch: `pip install torch`

**"yt-dlp error"**
- The video might be private, age-restricted, or unavailable in your region
- Try a different video to test

**Slow transcription**
- Speech recognition can take time, especially for long videos
- Consider using `--force-audio` only when necessary

### Dependencies

- `youtube-transcript-api`: For accessing existing YouTube subtitles
- `yt-dlp`: For downloading YouTube audio
- `openai-whisper`: For speech recognition
- `torch`: Required by Whisper for machine learning

## License

This project is for educational purposes. Please respect YouTube's Terms of Service and copyright laws when using this tool.
