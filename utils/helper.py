import base64
import time

from logger_config import logger


def string_to_base64(input_string: str):
    encoded_bytes = base64.b64encode(input_string.encode('utf-8'))
    # Decode the Base64 bytes back to string
    encoded_string = encoded_bytes.decode('utf-8')
    return encoded_string


def generate_sheet_data(video, product_details: dict = None):
    youtube_video_url = "https://www.youtube.com/watch?v={}"

    video_id = video.get('id')
    video_snippet = video.get('snippet')
    channel_id = video_snippet.get('channelId')
    video_published_at = video_snippet.get('publishedAt')
    video_title = video_snippet.get('title')
    video_description = video_snippet.get('description')
    channel_title = video_snippet.get('channelTitle')
    category_id = video_snippet.get('categoryId')
    upload_status = video.get('status').get('uploadStatus')
    privacy_status = video.get('status').get('privacyStatus')
    product_modified_date = product_details.get('modifieddate') if product_details.get('modifieddate') else None
    product_modified_time = product_details.get('modifiedtime') if product_details.get('modifiedtime') else None
    product_title = product_details.get('title') if product_details.get('title') else None

    # data.append([video_id, youtube_video_url.format(video_id), video_published_at, channel_id, video_title,
    #              video_description, channel_title, category_id, upload_status, privacy_status,
    #              product_modified_date, product_modified_time, product_title, video_description])

    return [video_id, youtube_video_url.format(video_id), video_published_at, channel_id, video_title,
                 video_description, channel_title, category_id, upload_status, privacy_status,
                 product_modified_date, product_modified_time, product_title, video_description]


def time_logger(func):
    def wrapper(*args, **kwargs):
        start_time = time.perf_counter()
        result = func(*args, **kwargs)
        end_time = time.perf_counter()
        logger.info(f'start_time::{start_time}')
        logger.info(f'end_time::{end_time}')
        logger.info(f"Function '{func.__name__}' took {end_time - start_time:.4f} seconds.")
        return result
    return wrapper
