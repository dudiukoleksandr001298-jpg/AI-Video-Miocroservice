# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/youtube_api.py
# Complete YouTube API with rate limiting

import os
from datetime import datetime, timezone, timedelta
from collections import defaultdict

import googleapiclient.http
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from google_auth.auth import get_user_credentials
from utils.helper import time_logger

CLIENT_SECRET_FILE = os.path.join(os.path.dirname(__file__), "client_secret.json")


# ============================================
# EMBEDDED YOUTUBE UPLOAD LIMITER
# ============================================

class YouTubeUploadLimiter:
    """
    Rate limiter for YouTube uploads - 5 uploads per day per customer
    Uses in-memory storage (resets on service restart)
    """
    
    MAX_UPLOADS_PER_DAY = 10
    
    def __init__(self):
        """Initialize the rate limiter with in-memory storage"""
        self._upload_counts = defaultdict(list)  # customer_id -> [timestamp1, timestamp2, ...]
    
    def _clean_old_uploads(self, customer_id: str):
        """Remove upload records older than 24 hours"""
        now = datetime.now(timezone.utc)
        cutoff_time = now - timedelta(days=1)
        
        # Keep only uploads from last 24 hours
        self._upload_counts[customer_id] = [
            timestamp for timestamp in self._upload_counts[customer_id]
            if timestamp > cutoff_time
        ]
    
    def can_upload(self, customer_id: str) -> bool:
        """
        Check if customer can upload another video today
        
        Args:
            customer_id: Customer identifier
            
        Returns:
            True if customer can upload, False if limit reached
        """
        self._clean_old_uploads(customer_id)
        current_count = len(self._upload_counts[customer_id])
        return current_count < self.MAX_UPLOADS_PER_DAY
    
    def record_upload(self, customer_id: str):
        """
        Record a successful upload for rate limiting
        
        Args:
            customer_id: Customer identifier
        """
        now = datetime.now(timezone.utc)
        self._upload_counts[customer_id].append(now)
        self._clean_old_uploads(customer_id)
    
    def get_upload_count(self, customer_id: str) -> int:
        """
        Get number of uploads today for a customer
        
        Args:
            customer_id: Customer identifier
            
        Returns:
            Number of uploads in last 24 hours
        """
        self._clean_old_uploads(customer_id)
        return len(self._upload_counts[customer_id])
    
    def get_remaining_uploads(self, customer_id: str) -> int:
        """
        Get number of remaining uploads allowed today
        
        Args:
            customer_id: Customer identifier
            
        Returns:
            Number of uploads remaining (0 if limit reached)
        """
        count = self.get_upload_count(customer_id)
        return max(0, self.MAX_UPLOADS_PER_DAY - count)


# Initialize rate limiter (singleton instance)
upload_limiter = YouTubeUploadLimiter()


# ============================================
# YOUTUBE UPLOAD FUNCTION
# ============================================

@time_logger
def upload_video(video_file, title, description, tags, category_id="22", customer_id: str = None):
    """
    Upload video to YouTube with daily rate limiting (MAX 5 uploads per day per customer).
    
    Args:
        video_file: Path to video file
        title: Video title
        description: Video description
        tags: List of tags
        category_id: YouTube category ID (default "22")
        customer_id: Customer identifier (required for rate limiting)
    
    Returns:
        Tuple: (success: bool, response: dict)
    """
    
    # Validate customer_id is provided
    if not customer_id:
        return False, {"error": "customer_id is required for rate limiting"}
    
    # CHECK RATE LIMIT BEFORE UPLOADING
    if not upload_limiter.can_upload(customer_id):
        remaining = upload_limiter.get_remaining_uploads(customer_id)
        count_today = upload_limiter.get_upload_count(customer_id)
        return False, {
            "error": "Daily upload limit reached",
            "message": f"Maximum {YouTubeUploadLimiter.MAX_UPLOADS_PER_DAY} uploads per day allowed. "
                      f"You have uploaded {count_today} videos today. "
                      f"Limit resets at midnight.",
            "uploads_today": count_today,
            "uploads_remaining": remaining,
            "max_daily_limit": YouTubeUploadLimiter.MAX_UPLOADS_PER_DAY
        }
    
    # Log remaining uploads before attempt
    remaining_before = upload_limiter.get_remaining_uploads(customer_id)
    print(f"Customer {customer_id}: {remaining_before} uploads remaining today")
    
    try:
        creds = get_user_credentials(customer_id)

        if not creds:
            return False, {"error": "User has not connected YouTube account. Please authorize first."}

        youtube = build("youtube", "v3", credentials=creds)

        request = youtube.videos().insert(
            part="snippet,status",
            body={
                "snippet": {
                    "title": title,
                    "description": description,
                    "tags": tags,
                    "categoryId": category_id,
                },
                "status": {
                    "privacyStatus": "public"
                },
            },
            media_body=googleapiclient.http.MediaFileUpload(video_file, chunksize=-1, resumable=True),
        )
        response = request.execute()
        
        # RECORD SUCCESSFUL UPLOAD
        upload_limiter.record_upload(customer_id)
        
        remaining_after = upload_limiter.get_remaining_uploads(customer_id)
        print(f"? Upload successful! Customer {customer_id}: {remaining_after} uploads remaining today")
        
        # Add rate limit info to response
        response['rate_limit_info'] = {
            'uploads_remaining': remaining_after,
            'max_daily_limit': YouTubeUploadLimiter.MAX_UPLOADS_PER_DAY
        }
        
        return True, response
        
    except HttpError as e:
        # Don't record upload if it failed
        print(f"? Upload failed for customer {customer_id}: {e}")
        return False, {'error': str(e)}
    except Exception as e:
        # Don't record upload if it failed
        print(f"? Unexpected error for customer {customer_id}: {e}")
        return False, {'error': str(e)}


def get_upload_status(customer_id: str) -> dict:
    """
    Get current upload status for a customer.
    
    Args:
        customer_id: Customer identifier
    
    Returns:
        dict with upload statistics
    """
    return {
        'customer_id': customer_id,
        'uploads_today': upload_limiter.get_upload_count(customer_id),
        'uploads_remaining': upload_limiter.get_remaining_uploads(customer_id),
        'max_daily_limit': YouTubeUploadLimiter.MAX_UPLOADS_PER_DAY,
        'can_upload': upload_limiter.can_upload(customer_id)
    }