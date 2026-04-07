#!/usr/bin/env python3
"""
YouTube Transcript Extractor

A command-line tool that extracts transcripts from YouTube videos.
First tries to get existing subtitles, then falls back to speech recognition if needed.

Usage:
    py yt.py <youtube_url>
"""

import os
import sys
import argparse
import tempfile
import subprocess
from pathlib import Path
import re
from urllib.parse import urlparse, parse_qs

def _check_import(package_name, install_hint=None):
    """Wrapper to give useful errors on failed imports, including which Python is running."""
    import importlib
    hint = install_hint or package_name
    try:
        return importlib.import_module(package_name)
    except ImportError as e:
        print(f"Error: {e}")
        print(f"  Python executable: {sys.executable}")
        print(f"  Install with: pip install {hint}")
        sys.exit(1)

_yta = _check_import("youtube_transcript_api", "youtube-transcript-api")
YouTubeTranscriptApi = _yta.YouTubeTranscriptApi

_fmt = _check_import("youtube_transcript_api.formatters", "youtube-transcript-api")
TextFormatter = _fmt.TextFormatter

_check_import("yt_dlp", "yt-dlp")
import yt_dlp

_check_import("whisper", "openai-whisper")
import whisper

_check_import("langchain_core", "langchain langchain-community langchain-core")
from langchain_core.documents import Document
import json
import pickle


def extract_video_id(url):
    """Extract YouTube video ID from various YouTube URL formats."""
    # Handle different YouTube URL formats
    patterns = [
        r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([^&\n?#]+)',
        r'youtube\.com\/watch\?.*v=([^&\n?#]+)'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    # Try parsing as query parameter
    parsed = urlparse(url)
    if parsed.hostname in ['www.youtube.com', 'youtube.com']:
        query_params = parse_qs(parsed.query)
        if 'v' in query_params:
            return query_params['v'][0]
    
    raise ValueError(f"Could not extract video ID from URL: {url}")


def get_existing_transcript(video_id):
    """Try to get existing transcript/subtitles from YouTube."""
    try:
        print("🔍 Checking for existing subtitles...")
        
        # Try to get transcript using the correct API
        api = YouTubeTranscriptApi()
        transcript_data = api.fetch(video_id)
        print("✅ Found transcript with", len(transcript_data), "entries")
        
        # Format as plain text
        formatter = TextFormatter()
        text_transcript = formatter.format_transcript(transcript_data)
        
        # Clean up the transcript for better readability in JSON
        # Replace multiple newlines with single spaces and clean up formatting
        cleaned_transcript = ' '.join(text_transcript.split())
        
        return cleaned_transcript
        
    except Exception as e:
        print(f"❌ Could not get existing transcript: {e}")
        return None


def download_audio(video_url, output_path):
    """Download audio from YouTube video using yt-dlp."""
    try:
        print("⬇️ Downloading audio from video...")
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': str(output_path / '%(title)s.%(ext)s'),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
                'preferredquality': '192',
            }],
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Get video info to get the title
            info = ydl.extract_info(video_url, download=False)
            video_title = info.get('title', 'video')
            
            # Download audio
            ydl.download([video_url])
            
            # Find the downloaded file
            audio_files = list(output_path.glob("*.wav"))
            if audio_files:
                return audio_files[0], video_title
            else:
                raise Exception("Audio file not found after download")
                
    except Exception as e:
        print(f"❌ Error downloading audio: {e}")
        return None, None


def transcribe_audio(audio_file_path):
    """Transcribe audio using OpenAI Whisper."""
    try:
        print("🎤 Transcribing audio using Whisper...")
        print("⏳ This may take a while depending on video length...")
        
        # Load Whisper model (base is a good balance of speed and accuracy)
        model = whisper.load_model("base")
        
        # Transcribe
        result = model.transcribe(str(audio_file_path))
        
        return result["text"]
        
    except Exception as e:
        print(f"❌ Error transcribing audio: {e}")
        return None


def get_video_metadata(video_url):
    """Extract video metadata using yt-dlp."""
    try:
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=False)
            
            metadata = {
                'title': info.get('title', 'Unknown Title'),
                'description': info.get('description', ''),
                'upload_date': info.get('upload_date', ''),
                'uploader': info.get('uploader', ''),
                'channel': info.get('channel', ''),
                'duration': info.get('duration', 0),
                'view_count': info.get('view_count', 0),
                'like_count': info.get('like_count', 0),
                'video_id': info.get('id', ''),
                'url': video_url,
                'thumbnail': info.get('thumbnail', ''),
                'tags': info.get('tags', []),
                'categories': info.get('categories', []),
            }
            
            # Format upload date if available
            if metadata['upload_date']:
                try:
                    from datetime import datetime
                    date_obj = datetime.strptime(metadata['upload_date'], '%Y%m%d')
                    metadata['upload_date_formatted'] = date_obj.strftime('%Y-%m-%d')
                except:
                    metadata['upload_date_formatted'] = metadata['upload_date']
            
            return metadata
            
    except Exception as e:
        print(f"⚠️ Could not extract all metadata: {e}")
        return {
            'title': 'Unknown Title',
            'description': '',
            'upload_date': '',
            'url': video_url,
        }


def clean_filename(filename):
    """Clean filename to be filesystem-safe."""
    # Remove or replace invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    filename = re.sub(r'\s+', '_', filename)
    return filename[:100]  # Limit length


def save_as_langchain_document(transcript, metadata, output_dir=".", format_type="json"):
    """Save transcript as a LangChain document with metadata."""
    try:
        # Create LangChain Document
        document = Document(
            page_content=transcript,
            metadata=metadata
        )
        
        # Clean the title for use as filename
        clean_title = clean_filename(metadata.get('title', 'video'))
        
        if format_type == "json":
            filename = f"{clean_title}_langchain.json"
            filepath = Path(output_dir) / filename
            
            # Make sure we don't overwrite existing files
            counter = 1
            while filepath.exists():
                filename = f"{clean_title}_langchain_{counter}.json"
                filepath = Path(output_dir) / filename
                counter += 1
            
            # Convert to JSON-serializable format with metadata first
            doc_dict = {
                "metadata": document.metadata,
                "page_content": document.page_content
            }
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(doc_dict, f, ensure_ascii=False, indent=2)
                
        elif format_type == "pickle":
            filename = f"{clean_title}_langchain.pkl"
            filepath = Path(output_dir) / filename
            
            # Make sure we don't overwrite existing files
            counter = 1
            while filepath.exists():
                filename = f"{clean_title}_langchain_{counter}.pkl"
                filepath = Path(output_dir) / filename
                counter += 1
            
            with open(filepath, 'wb') as f:
                pickle.dump(document, f)
        
        print(f"💾 LangChain document saved to: {filepath}")
        print(f"📊 Metadata includes: {', '.join(metadata.keys())}")
        return filepath, document
        
    except Exception as e:
        print(f"❌ Error saving LangChain document: {e}")
        return None, None


def save_transcript(transcript, video_title, output_dir="."):
    """Save transcript to a text file (legacy function)."""
    try:
        # Clean the title for use as filename
        clean_title = clean_filename(video_title)
        filename = f"{clean_title}_transcript.txt"
        filepath = Path(output_dir) / filename
        
        # Make sure we don't overwrite existing files
        counter = 1
        while filepath.exists():
            filename = f"{clean_title}_transcript_{counter}.txt"
            filepath = Path(output_dir) / filename
            counter += 1
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"YouTube Video Transcript\n")
            f.write(f"Title: {video_title}\n")
            f.write(f"{'='*50}\n\n")
            f.write(transcript)
        
        print(f"💾 Transcript saved to: {filepath}")
        return filepath
        
    except Exception as e:
        print(f"❌ Error saving transcript: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Extract transcript from YouTube video as LangChain document",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    py yt.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    py yt.py "https://youtu.be/dQw4w9WgXcQ" --format json
    py yt.py "https://youtu.be/dQw4w9WgXcQ" --format pickle --output ./documents/
        """
    )
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("-o", "--output", default="D:\\DOCUMENTS\\YT transcripts", help="Output directory (default: D:\\DOCUMENTS\\YT transcripts)")
    parser.add_argument("--force-audio", action="store_true", help="Skip subtitle check and force audio transcription")
    parser.add_argument("--format", choices=["json", "pickle", "txt"], default="json", 
                       help="Output format: json (LangChain JSON), pickle (LangChain pickle), txt (plain text)")
    parser.add_argument("--include-description", action="store_true", 
                       help="Include video description in metadata")
    
    args = parser.parse_args()
    
    try:
        # Extract video ID
        print(f"🎥 Processing YouTube video: {args.url}")
        video_id = extract_video_id(args.url)
        print(f"📋 Video ID: {video_id}")
        
        # Get video metadata first
        print("📊 Extracting video metadata...")
        metadata = get_video_metadata(args.url)
        video_title = metadata.get('title', 'Unknown_Video')
        
        # Add transcript source to metadata
        metadata['transcript_source'] = 'unknown'
        metadata['extraction_method'] = 'unknown'
        
        transcript = None
        
        # Try to get existing transcript first (unless forced to use audio)
        if not args.force_audio:
            transcript = get_existing_transcript(video_id)
            if transcript:
                metadata['transcript_source'] = 'youtube_subtitles'
                metadata['extraction_method'] = 'subtitle_extraction'
        
        # If no existing transcript, use speech recognition
        if not transcript:
            print("🔄 No existing transcript found. Using speech recognition...")
            metadata['transcript_source'] = 'audio_transcription'
            metadata['extraction_method'] = 'whisper_ai'
            
            # Create temporary directory for audio download
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)
                
                # Download audio
                audio_file, audio_title = download_audio(args.url, temp_path)
                
                if audio_file:
                    # Transcribe audio
                    transcript = transcribe_audio(audio_file)
                    if audio_title:
                        video_title = audio_title
                        metadata['title'] = audio_title
                else:
                    print("❌ Failed to download audio")
                    return 1
        
        # Clean up metadata if requested
        if not args.include_description:
            metadata.pop('description', None)
        
        # Add processing timestamp
        from datetime import datetime
        metadata['processed_at'] = datetime.now().isoformat()
        metadata['video_id'] = video_id
        
        # Save transcript in requested format
        if transcript:
            if args.format == "txt":
                saved_file = save_transcript(transcript, video_title, args.output)
                if saved_file:
                    print("✅ Transcript extraction completed successfully!")
                    return 0
                else:
                    print("❌ Failed to save transcript")
                    return 1
            else:
                saved_file, document = save_as_langchain_document(transcript, metadata, args.output, args.format)
                if saved_file:
                    print("✅ LangChain document extraction completed successfully!")
                    # Force cleanup and exit
                    import os
                    sys.stdout.flush()
                    sys.stderr.flush()
                    os._exit(0)
                else:
                    print("❌ Failed to save LangChain document")
                    return 1
        else:
            print("❌ Failed to extract transcript")
            return 1
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1


if __name__ == "__main__":
    try:
        result = main()
        sys.stdout.flush()
        sys.stderr.flush()
        sys.exit(result)
    except KeyboardInterrupt:
        print("\n⏹️ Process interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)
