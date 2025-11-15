import os

import ffmpeg
import requests

from logger_config import logger


def add_audio_to_video_ffmpeg(video_path, audio_path, output_path):
    try:
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Define the inputs
        video_input = ffmpeg.input(video_path)
        audio_input = ffmpeg.input(audio_path)

        # Combine video and audio streams
        (
            ffmpeg
            .output(
                video_input.video,  # Use the video stream from the input
                audio_input.audio,  # Use the audio stream from the input
                output_path,  # Output file
                vcodec="libx264",  # Re-encode video using H.264
                acodec="aac",  # Re-encode audio using AAC
                strict="experimental"
            )
            .run(overwrite_output=True)  # Overwrite the output if it exists
        )
        logger.info(f"Audio successfully added to video. Output saved at: {output_path}")
        return True, output_path
    except ffmpeg.Error as e:
        logger.info(f"An error occurred: {e.stderr.decode()}")
        return False, str(e)


def download_canva_video(url: str, output_path: str = None):
    try:
        logger.info('inside download canva video')
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # Send GET request to the URL
        response = requests.get(url, stream=True)
        response.raise_for_status()  # Check for HTTP request errors

        # Open a file in binary write mode
        with open(output_path, "wb") as file:
            for chunk in response.iter_content(chunk_size=8192):  # Download in chunks
                file.write(chunk)

        logger.info(f"File downloaded successfully as '{output_path}'")

    except requests.exceptions.RequestException as e:
        logger.info(f"An error occurred: {e}")

    except FileNotFoundError as e:
        logger.info(f"File path error: {e}")
    
    except Exception as e:
        logger.info(f'downloading error :: {e}')
