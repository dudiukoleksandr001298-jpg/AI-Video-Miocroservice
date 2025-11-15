from datetime import datetime
from typing import Dict
import json
import os

class YouTubeUploadLimiter:
    """
    Manages daily upload limits per customer to prevent YouTube API quota issues.
    Hardcoded limit: 5 uploads per day per customer.
    """
    
    MAX_UPLOADS_PER_DAY = 10
    
    def __init__(self, storage_file: str = "upload_limits.json"):
        """
        Initialize the limiter with persistent storage.
        
        Args:
            storage_file: Path to JSON file for storing upload counts
        """
        self.storage_file = storage_file
        self.limits = self._load_limits()
    
    def _load_limits(self) -> Dict:
        """Load upload tracking data from file."""
        if os.path.exists(self.storage_file):
            try:
                with open(self.storage_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}
    
    def _save_limits(self):
        """Save upload tracking data to file."""
        try:
            with open(self.storage_file, 'w') as f:
                json.dump(self.limits, f, indent=2)
        except IOError as e:
            print(f"Error saving limits: {e}")
    
    def _get_today_key(self) -> str:
        """Get today's date as YYYY-MM-DD string."""
        return datetime.now().strftime("%Y-%m-%d")
    
    def _cleanup_old_entries(self, customer_id: str):
        """Remove entries older than today for a customer."""
        if customer_id not in self.limits:
            return
        
        today = self._get_today_key()
        customer_data = self.limits[customer_id]
        
        # Keep only today's data
        if today in customer_data:
            self.limits[customer_id] = {today: customer_data[today]}
        else:
            self.limits[customer_id] = {}
    
    def can_upload(self, customer_id: str) -> bool:
        """
        Check if customer can upload another video today.
        
        Args:
            customer_id: Unique identifier for the customer
            
        Returns:
            True if customer hasn't reached daily limit (5), False otherwise
        """
        today = self._get_today_key()
        
        if customer_id not in self.limits:
            return True
        
        self._cleanup_old_entries(customer_id)
        
        customer_data = self.limits.get(customer_id, {})
        today_count = customer_data.get(today, 0)
        
        return today_count < self.MAX_UPLOADS_PER_DAY
    
    def get_remaining_uploads(self, customer_id: str) -> int:
        """
        Get number of remaining uploads for customer today.
        
        Args:
            customer_id: Unique identifier for the customer
            
        Returns:
            Number of uploads remaining (0 to 5)
        """
        today = self._get_today_key()
        
        if customer_id not in self.limits:
            return self.MAX_UPLOADS_PER_DAY
        
        self._cleanup_old_entries(customer_id)
        
        customer_data = self.limits.get(customer_id, {})
        today_count = customer_data.get(today, 0)
        
        return max(0, self.MAX_UPLOADS_PER_DAY - today_count)
    
    def get_upload_count(self, customer_id: str) -> int:
        """
        Get number of uploads customer has done today.
        
        Args:
            customer_id: Unique identifier for the customer
            
        Returns:
            Number of uploads done today
        """
        today = self._get_today_key()
        
        if customer_id not in self.limits:
            return 0
        
        self._cleanup_old_entries(customer_id)
        
        customer_data = self.limits.get(customer_id, {})
        return customer_data.get(today, 0)
    
    def record_upload(self, customer_id: str) -> bool:
        """
        Record a successful upload. Call this AFTER successful YouTube upload.
        
        Args:
            customer_id: Unique identifier for the customer
            
        Returns:
            True if recorded successfully, False if limit already reached
        """
        if not self.can_upload(customer_id):
            return False
        
        today = self._get_today_key()
        
        # Initialize customer if needed
        if customer_id not in self.limits:
            self.limits[customer_id] = {}
        
        # Increment count
        current_count = self.limits[customer_id].get(today, 0)
        self.limits[customer_id][today] = current_count + 1
        
        # Save to file
        self._save_limits()
        
        return True
    
    def reset_customer(self, customer_id: str):
        """
        Reset upload count for a customer (admin function).
        
        Args:
            customer_id: Unique identifier for the customer
        """
        if customer_id in self.limits:
            del self.limits[customer_id]
            self._save_limits()


# Example integration with your youtube_api.py:
"""
# In your youtube_api.py or main service file:

from youtube_upload_limiter import YouTubeUploadLimiter

# Initialize once at startup
upload_limiter = YouTubeUploadLimiter()

def upload_video_to_youtube(customer_id: str, video_path: str, metadata: dict):
    '''Upload video to YouTube with rate limiting'''
    
    # CHECK LIMIT BEFORE UPLOAD
    if not upload_limiter.can_upload(customer_id):
        remaining = upload_limiter.get_remaining_uploads(customer_id)
        raise Exception(
            f"Daily upload limit reached. Customer has {remaining} uploads remaining today. "
            f"Limit resets at midnight. Max: {YouTubeUploadLimiter.MAX_UPLOADS_PER_DAY} per day."
        )
    
    # Get remaining count for logging
    remaining_before = upload_limiter.get_remaining_uploads(customer_id)
    print(f"Customer {customer_id} has {remaining_before} uploads remaining today")
    
    try:
        # YOUR EXISTING YOUTUBE UPLOAD CODE HERE
        request = youtube.videos().insert(
            part="snippet,status",
            body=metadata,
            media_body=video_path
        )
        response = request.execute()
        
        # RECORD SUCCESSFUL UPLOAD
        upload_limiter.record_upload(customer_id)
        
        remaining_after = upload_limiter.get_remaining_uploads(customer_id)
        print(f"Upload successful! Customer {customer_id} has {remaining_after} uploads remaining today")
        
        return response
        
    except Exception as e:
        # Don't record if upload failed
        print(f"Upload failed for customer {customer_id}: {str(e)}")
        raise
"""