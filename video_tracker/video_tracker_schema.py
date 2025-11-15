"""
Updated Video Tracker Schema for AI Video Tool
Supports merchant/customer separation, YouTube links, and video listing
WITH VENDOR CODE for duplicate prevention
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from bson import ObjectId

class VideoStatus:
    """Video processing status constants"""
    PENDING = "pending"
    PROCESSING = "processing"
    GENERATED = "generated"
    UPLOADING = "uploading"
    PUBLISHED = "published"
    FAILED = "failed"
    CANCELLED = "cancelled"


class VideoTrackerDocument(BaseModel):
    """MongoDB document schema for video tracker"""
    
    # IDs
    _id: Optional[ObjectId] = Field(default_factory=ObjectId, alias="_id")
    customer_id: str = Field(..., description="Customer ID who owns this video")
    merchant_id: str = Field(..., description="Merchant ID this video belongs to")
    product_id: str = Field(..., description="Product ID this video is for")
    
    # ? NEW: Vendor Code for duplicate prevention
    str_vendorcode: str = Field(..., description="Unique vendor code to prevent duplicates")
    
    # Video Information
    video_title: str = Field(..., description="Title of the video")
    video_description: Optional[str] = Field(None, description="Video description")
    product_title: str = Field(..., description="Original product title")
    
    # File Information
    video_filename: Optional[str] = Field(None, description="Generated video filename")
    video_path: Optional[str] = Field(None, description="Local/S3 path to video file")
    thumbnail_path: Optional[str] = Field(None, description="Path to video thumbnail")
    video_duration: Optional[float] = Field(None, description="Video duration in seconds")
    video_size_mb: Optional[float] = Field(None, description="Video file size in MB")
    
    # YouTube Information
    youtube_video_id: Optional[str] = Field(None, description="YouTube video ID")
    youtube_url: Optional[str] = Field(None, description="Full YouTube URL")
    youtube_status: Optional[str] = Field(None, description="YouTube upload status")
    youtube_published_at: Optional[datetime] = Field(None, description="When video was published to YouTube")
    
    # Status and Tracking
    status: str = Field(VideoStatus.PENDING, description="Current video status")
    queue_position: Optional[int] = Field(None, description="Position in upload queue")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow, description="When video record was created")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    generated_at: Optional[datetime] = Field(None, description="When video generation completed")
    uploaded_at: Optional[datetime] = Field(None, description="When video upload to YouTube completed")
    
    # Error Tracking
    error_message: Optional[str] = Field(None, description="Error message if failed")
    retry_count: int = Field(0, description="Number of retry attempts")
    
    # Additional Metadata
    tags: List[str] = Field(default_factory=list, description="Video tags")
    category: Optional[str] = Field(None, description="Video category")
    is_audio_dynamic: bool = Field(False, description="Whether audio is dynamic")
    
    class Config:
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}


# Example document structure
EXAMPLE_VIDEO_DOCUMENT = {
    "_id": ObjectId("507f1f77bcf86cd799439011"),
    "customer_id": "657c2e1b5e052d6ce3eba200",
    "merchant_id": "merchant_123",
    "product_id": "product_456",
    "str_vendorcode": "PROD-12345-XYZ",  # ? NEW: Unique vendor code
    
    "video_title": "Amazing Product Demo Video",
    "video_description": "Check out this amazing product!",
    "product_title": "Wireless Bluetooth Headphones",
    
    "video_filename": "product_456_video_20241013.mp4",
    "video_path": "s3://videos/customer_123/product_456_video_20241013.mp4",
    "thumbnail_path": "s3://thumbnails/customer_123/product_456_thumb.jpg",
    "video_duration": 45.5,
    "video_size_mb": 12.3,
    
    "youtube_video_id": "dQw4w9WgXcQ",
    "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "youtube_status": "public",
    "youtube_published_at": datetime(2024, 10, 13, 10, 30, 0),
    
    "status": "published",
    "queue_position": None,
    
    "created_at": datetime(2024, 10, 13, 8, 0, 0),
    "updated_at": datetime(2024, 10, 13, 10, 30, 15),
    "generated_at": datetime(2024, 10, 13, 9, 15, 0),
    "uploaded_at": datetime(2024, 10, 13, 10, 30, 0),
    
    "error_message": None,
    "retry_count": 0,
    
    "tags": ["product_demo", "bluetooth", "headphones"],
    "category": "Electronics",
    "is_audio_dynamic": True
}


# MongoDB indexes for optimal performance
VIDEO_TRACKER_INDEXES = [
    # ? NEW: Unique index on customer_id + str_vendorcode to prevent duplicates
    {
        "keys": [("customer_id", 1), ("str_vendorcode", 1)],
        "unique": True,
        "name": "unique_customer_vendorcode"
    },
    
    # Query by customer to list their videos
    {"keys": [("customer_id", 1), ("created_at", -1)]},
    
    # Query by merchant to list merchant's videos
    {"keys": [("merchant_id", 1), ("created_at", -1)]},
    
    # Query by status to find pending/processing videos
    {"keys": [("status", 1), ("created_at", 1)]},
    
    # Query videos pending upload
    {"keys": [("status", 1), ("customer_id", 1)]},
    
    # Find video by YouTube ID
    {"keys": [("youtube_video_id", 1)], "unique": True, "sparse": True},
    
    # Query by product
    {"keys": [("product_id", 1)]},
    
    # Compound index for customer's published videos
    {"keys": [("customer_id", 1), ("status", 1), ("youtube_published_at", -1)]},
    
    # ? NEW: Find by vendor code
    {"keys": [("str_vendorcode", 1)]},
]