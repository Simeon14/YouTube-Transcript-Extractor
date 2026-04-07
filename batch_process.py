#!/usr/bin/env python3
"""
Batch YouTube Transcript Processor

Processes multiple YouTube videos from a text file and creates LangChain documents.

Usage:
    py batch_process.py links-to-run
    py batch_process.py links-to-run --format json --output ./documents/
"""

import sys
import argparse
from pathlib import Path
import time
from datetime import datetime

# Import our existing YouTube transcript extractor
import yt


def read_links_file(file_path):
    """Read YouTube links from a text file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            links = []
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if line and not line.startswith('#'):  # Skip empty lines and comments
                    if 'youtube.com/watch' in line or 'youtu.be/' in line:
                        links.append((line_num, line))
                    else:
                        print(f"⚠️  Line {line_num}: Not a YouTube link - {line}")
            return links
    except FileNotFoundError:
        print(f"❌ Error: File '{file_path}' not found")
        return []
    except Exception as e:
        print(f"❌ Error reading file: {e}")
        return []


def process_video(url, args, line_num, total_videos):
    """Process a single video and return success status."""
    try:
        print(f"\n🎬 Processing video {line_num}/{total_videos}")
        print(f"🔗 URL: {url}")
        
        # Extract video ID
        video_id = yt.extract_video_id(url)
        print(f"📋 Video ID: {video_id}")
        
        # Get video metadata
        print("📊 Extracting video metadata...")
        metadata = yt.get_video_metadata(url)
        video_title = metadata.get('title', 'Unknown_Video')
        print(f"🎥 Title: {video_title}")
        
        # Add transcript source to metadata
        metadata['transcript_source'] = 'unknown'
        metadata['extraction_method'] = 'unknown'
        metadata['batch_processed'] = True
        metadata['batch_line_number'] = line_num
        
        transcript = None
        
        # Try to get existing transcript first
        if not args.force_audio:
            transcript = yt.get_existing_transcript(video_id)
            if transcript:
                metadata['transcript_source'] = 'youtube_subtitles'
                metadata['extraction_method'] = 'subtitle_extraction'
        
        # If no existing transcript, use speech recognition
        if not transcript:
            print("🔄 No existing transcript found. Using speech recognition...")
            metadata['transcript_source'] = 'audio_transcription'
            metadata['extraction_method'] = 'whisper_ai'
            
            # This would require FFmpeg for audio processing
            print("⚠️  Audio transcription requires FFmpeg (not available)")
            print("⏭️  Skipping this video...")
            return False
        
        # Clean up metadata if requested
        if not args.include_description:
            metadata.pop('description', None)
        
        # Add processing timestamp
        metadata['processed_at'] = datetime.now().isoformat()
        metadata['video_id'] = video_id
        
        # Save transcript in requested format
        if transcript:
            if args.format == "txt":
                saved_file = yt.save_transcript(transcript, video_title, args.output)
                if saved_file:
                    print("✅ Text transcript saved successfully!")
                    return True
                else:
                    print("❌ Failed to save transcript")
                    return False
            else:
                saved_file, document = yt.save_as_langchain_document(transcript, metadata, args.output, args.format)
                if saved_file:
                    print("✅ LangChain document saved successfully!")
                    return True
                else:
                    print("❌ Failed to save LangChain document")
                    return False
        else:
            print("❌ Failed to extract transcript")
            return False
            
    except Exception as e:
        print(f"❌ Error processing video: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Batch process YouTube videos from a text file",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    py batch_process.py links-to-run
    py batch_process.py links-to-run --format json --output ./documents/
    py batch_process.py links-to-run --format pickle --include-description
        """
    )
    parser.add_argument("links_file", help="Text file containing YouTube URLs (one per line)")
    parser.add_argument("-o", "--output", default=".", help="Output directory (default: current directory)")
    parser.add_argument("--force-audio", action="store_true", help="Skip subtitle check and force audio transcription")
    parser.add_argument("--format", choices=["json", "pickle", "txt"], default="json", 
                       help="Output format: json (LangChain JSON), pickle (LangChain pickle), txt (plain text)")
    parser.add_argument("--include-description", action="store_true", 
                       help="Include video description in metadata")
    parser.add_argument("--delay", type=float, default=1.0, 
                       help="Delay between requests in seconds (default: 1.0)")
    parser.add_argument("--continue-on-error", action="store_true", 
                       help="Continue processing even if some videos fail")
    
    args = parser.parse_args()
    
    # Read links from file
    print(f"📁 Reading links from: {args.links_file}")
    links = read_links_file(args.links_file)
    
    if not links:
        print("❌ No valid YouTube links found")
        return 1
    
    print(f"🎯 Found {len(links)} YouTube videos to process")
    print(f"💾 Output format: {args.format}")
    print(f"📂 Output directory: {args.output}")
    
    # Create output directory if it doesn't exist
    Path(args.output).mkdir(parents=True, exist_ok=True)
    
    # Process each video
    successful = 0
    failed = 0
    start_time = time.time()
    
    for line_num, url in links:
        success = process_video(url, args, line_num, len(links))
        
        if success:
            successful += 1
        else:
            failed += 1
            if not args.continue_on_error:
                print(f"\n⛔ Stopping due to error. Use --continue-on-error to skip failed videos.")
                break
        
        # Add delay between requests to be respectful
        if line_num < len(links):  # Don't delay after the last video
            print(f"⏳ Waiting {args.delay} seconds before next video...")
            time.sleep(args.delay)
    
    # Summary
    end_time = time.time()
    duration = end_time - start_time
    
    print(f"\n{'='*50}")
    print(f"📊 BATCH PROCESSING SUMMARY")
    print(f"{'='*50}")
    print(f"✅ Successful: {successful}")
    print(f"❌ Failed: {failed}")
    print(f"⏱️  Total time: {duration:.1f} seconds")
    print(f"📁 Files saved to: {args.output}")
    
    if successful > 0:
        print(f"🎉 Successfully processed {successful} out of {len(links)} videos!")
        return 0
    else:
        print("😞 No videos were processed successfully")
        return 1


if __name__ == "__main__":
    sys.exit(main())
