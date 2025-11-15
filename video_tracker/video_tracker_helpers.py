"""
Helper functions to integrate video tracker with your existing upload service
WITH DUPLICATE PREVENTION using str_vendorcode
"""

from datetime import datetime
from bson import ObjectId
from db import db
import logging

logger = logging.getLogger(__name__)
video_tracker_collection = db.get_collection('youtube_video_tracker')


def check_video_exists(customer_id: str, str_vendorcode: str) -> dict:
    """
    Check if a video already exists for this customer and vendor code
    
    Returns:
        {
            'exists': bool,
            'video': dict or None,
            'status': str or None
        }
    """
    existing_video = video_tracker_collection.find_one({
        'customer_id': str(customer_id),
        'str_vendorcode': str_vendorcode
    })
    
    if existing_video:
        return {
            'exists': True,
            'video': existing_video,
            'status': existing_video.get('status')
        }
    
    return {
        'exists': False,
        'video': None,
        'status': None
    }


def create_video_record(customer_id: str, merchant_id: str, product_id: str, 
                       str_vendorcode: str, product_data: dict) -> tuple:
    """
    Create a new video tracker record when video generation starts
    Returns: (success: bool, video_id: str or None, message: str)
    """
    
    # ? Check for existing video first
    existing = check_video_exists(customer_id, str_vendorcode)
    
    if existing['exists']:
        existing_video = existing['video']
        video_status = existing['status']
        
        logger.warning(f"Video already exists for vendor code {str_vendorcode}, status: {video_status}")
        
        # If video is failed or cancelled, we can allow recreation
        if video_status in ['failed', 'cancelled']:
            logger.info(f"Existing video was {video_status}, creating new record")
            # Delete old failed/cancelled record
            video_tracker_collection.delete_one({'_id': existing_video['_id']})
        else:
            # Video is pending, processing, or published - don't create duplicate
            return (
                False, 
                str(existing_video['_id']),
                f"Video already exists with status: {video_status}"
            )
    
    # ? Create new video record
    video_doc = {
        'customer_id': str(customer_id),
        'merchant_id': str(merchant_id),
        'product_id': str(product_id),
        'str_vendorcode': str_vendorcode,  # ? Store vendor code
        
        'video_title': f"{product_data.get('title', 'Product')} - Video",
        'product_title': product_data.get('title', ''),
        'video_description': product_data.get('description'),
        
        'video_filename': None,
        'video_path': None,
        'thumbnail_path': None,
        
        'youtube_video_id': None,
        'youtube_url': None,
        'youtube_status': None,
        'youtube_published_at': None,
        
        'status': 'pending',
        'queue_position': None,
        
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'generated_at': None,
        'uploaded_at': None,
        
        'error_message': None,
        'retry_count': 0,
        
        'tags': product_data.get('tags', []),
        'category': product_data.get('category'),
        'is_audio_dynamic': product_data.get('is_audio_dynamic', False)
    }
    
    try:
        result = video_tracker_collection.insert_one(video_doc)
        video_id = str(result.inserted_id)
        logger.info(f"? Created video record: {video_id} for vendor code: {str_vendorcode}")
        return (True, video_id, "Video record created successfully")
    
    except Exception as e:
        logger.error(f"? Error creating video record: {str(e)}")
        return (False, None, f"Error creating video record: {str(e)}")


def get_video_by_vendorcode(customer_id: str, str_vendorcode: str) -> dict:
    """Get video by customer and vendor code"""
    return video_tracker_collection.find_one({
        'customer_id': str(customer_id),
        'str_vendorcode': str_vendorcode
    })


def update_video_status(video_id: str, status: str, **kwargs):
    """Update video status and additional fields"""
    
    update_data = {
        'status': status,
        'updated_at': datetime.utcnow()
    }
    
    # Add any additional fields
    update_data.update(kwargs)
    
    # Set timestamp based on status
    if status == 'generated' and 'generated_at' not in kwargs:
        update_data['generated_at'] = datetime.utcnow()
    elif status == 'published' and 'uploaded_at' not in kwargs:
        update_data['uploaded_at'] = datetime.utcnow()
        update_data['youtube_published_at'] = datetime.utcnow()
    
    video_tracker_collection.update_one(
        {'_id': ObjectId(video_id)},
        {'$set': update_data}
    )


def update_after_youtube_upload(video_id: str, youtube_response: dict) -> bool:
    """Update video record after successful YouTube upload"""
    
    youtube_video_id = youtube_response.get('id')
    youtube_url = f"https://www.youtube.com/watch?v={youtube_video_id}"
    
    update_data = {
        'youtube_video_id': youtube_video_id,
        'youtube_url': youtube_url,
        'youtube_status': youtube_response.get('status', {}).get('privacyStatus', 'public'),
        'youtube_published_at': datetime.utcnow(),
        'status': 'published',
        'uploaded_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'error_message': None
    }
    
    result = video_tracker_collection.update_one(
        {'_id': ObjectId(video_id)},
        {'$set': update_data}
    )
    
    return result.modified_count > 0


def update_video_error(video_id: str, error_message: str):
    """Update video with error information"""
    
    video_tracker_collection.update_one(
        {'_id': ObjectId(video_id)},
        {
            '$set': {
                'status': 'failed',
                'error_message': error_message,
                'updated_at': datetime.utcnow()
            },
            '$inc': {'retry_count': 1}
        }
    )


def delete_video_record(video_id: str) -> bool:
    """Delete a video record (use with caution)"""
    result = video_tracker_collection.delete_one({'_id': ObjectId(video_id)})
    return result.deleted_count > 0