# FILE: ai-video-microservice/daily_upload_tracker.py

"""
Daily Upload Tracker - Hybrid Counter System
Tracks YouTube uploads per day using both a fast counter and products verification
"""

from datetime import datetime, timedelta, timezone
from logger_config import logger
from db import db

# Get collections
youtube_upload_stats_collection = db.get_collection('youtube_upload_stats')
product_collection = db.get_collection('product')


# ============================================================================
# COUNTER OPERATIONS (FAST)
# ============================================================================

def get_or_create_today_stats():
    """
    Get today's stats from the counter collection, create if doesn't exist
    
    Returns:
        dict: {
            "date": "2025-10-14",
            "uploaded_count": 5,
            "daily_limit": 10
        }
    """
    today = datetime.now().strftime('%Y-%m-%d')
    
    stats = youtube_upload_stats_collection.find_one({"date": today})
    
    if not stats:
        logger.info(f"[UPLOAD TRACKER] Creating new stats document for {today}")
        
        # IMPORTANT: Start with the REAL count from products, not 0
        real_count = count_uploads_from_products()
        
        new_stats = {
            "date": today,
            "uploaded_count": real_count,  # Start with reality!
            "daily_limit": 10,
            "created_at": datetime.now(timezone.utc)
        }
        
        youtube_upload_stats_collection.insert_one(new_stats)
        stats = new_stats
        
        logger.info(f"[UPLOAD TRACKER] New day started with {real_count} existing uploads")
    
    return stats


def increment_upload_count():
    """
    Increment the upload counter for today (called after successful upload)
    
    Returns:
        bool: Success status
    """
    today = datetime.now().strftime('%Y-%m-%d')
    
    try:
        result = youtube_upload_stats_collection.update_one(
            {"date": today},
            {
                "$inc": {"uploaded_count": 1},
                "$set": {"last_updated": datetime.now(timezone.utc)}
            },
            upsert=True
        )
        
        logger.info(f"[UPLOAD TRACKER] Counter incremented for {today}")
        return True
        
    except Exception as e:
        logger.error(f"[UPLOAD TRACKER] Failed to increment counter: {e}")
        return False


def update_daily_limit(new_limit: int):
    """
    Update the daily upload limit
    
    Args:
        new_limit: New daily limit value
    
    Returns:
        bool: Success status
    """
    today = datetime.now().strftime('%Y-%m-%d')
    
    try:
        result = youtube_upload_stats_collection.update_one(
            {"date": today},
            {
                "$set": {
                    "daily_limit": new_limit,
                    "last_updated": datetime.now(timezone.utc)
                }
            },
            upsert=True
        )
        
        logger.info(f"[UPLOAD TRACKER] Daily limit updated to {new_limit}")
        return True
        
    except Exception as e:
        logger.error(f"[UPLOAD TRACKER] Failed to update limit: {e}")
        return False


# ============================================================================
# PRODUCTS VERIFICATION (ACCURATE BUT SLOWER)
# ============================================================================

def count_uploads_from_products():
    """
    Count actual uploads from products collection (source of truth)
    
    Returns:
        int: Number of products uploaded today
    """
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    
    try:
        count = product_collection.count_documents({
            "custom_fields.video_status": "uploaded",
            "custom_fields.uploaded_at": {
                "$gte": today_start,
                "$lt": today_end
            }
        })
        
        logger.info(f"[UPLOAD TRACKER] Actual count from products: {count}")
        return count
        
    except Exception as e:
        logger.error(f"[UPLOAD TRACKER] Error counting uploads: {e}")
        return 0


def sync_count_from_products():
    """
    Sync the counter with the actual count from products
    Use this to fix any drift between counter and reality
    
    Returns:
        dict: Updated stats
    """
    today = datetime.now().strftime('%Y-%m-%d')
    actual_count = count_uploads_from_products()
    
    # Get current counter
    old_stats = get_or_create_today_stats()
    counter_before = old_stats.get('uploaded_count', 0)
    
    if counter_before != actual_count:
        logger.warning("")
        logger.warning("="*80)
        logger.warning("[UPLOAD TRACKER] COUNT MISMATCH DETECTED!")
        logger.warning("="*80)
        logger.warning(f"Counter says: {counter_before}")
        logger.warning(f"Products say: {actual_count}")
        logger.warning(f"Difference: {abs(counter_before - actual_count)}")
        logger.warning("Syncing counter with reality...")
        logger.warning("="*80)
        logger.warning("")
    
    try:
        result = youtube_upload_stats_collection.update_one(
            {"date": today},
            {
                "$set": {
                    "uploaded_count": actual_count,
                    "last_synced": datetime.now(timezone.utc)
                }
            },
            upsert=True
        )
        
        logger.info(f"[UPLOAD TRACKER] Synced counter to real count: {actual_count}")
        
        return get_or_create_today_stats()
        
    except Exception as e:
        logger.error(f"[UPLOAD TRACKER] Error syncing count: {e}")
        return old_stats


# ============================================================================
# MAIN API FUNCTIONS
# ============================================================================

def can_upload_today():
    """
    Check if we can upload more videos today (fast check using counter)
    
    Returns:
        tuple: (can_upload: bool, stats: dict)
    """
    stats = get_or_create_today_stats()
    
    uploaded = stats.get('uploaded_count', 0)
    limit = stats.get('daily_limit', 10)
    can_upload = uploaded < limit
    
    logger.info("")
    logger.info("="*80)
    logger.info("[UPLOAD TRACKER] DAILY LIMIT CHECK")
    logger.info("="*80)
    logger.info(f"Date: {stats['date']}")
    logger.info(f"Uploaded today (counter): {uploaded}")
    logger.info(f"Daily limit: {limit}")
    logger.info(f"Remaining: {max(0, limit - uploaded)}")
    logger.info(f"Can upload: {can_upload}")
    logger.info("="*80)
    logger.info("")
    
    return can_upload, stats


def get_upload_stats(verify=False):
    """
    Get current upload statistics
    
    Args:
        verify: If True, sync with products first (slower but accurate)
    
    Returns:
        dict: Upload statistics
    """
    if verify:
        logger.info("[UPLOAD TRACKER] Verification requested - syncing with products")
        stats = sync_count_from_products()
    else:
        stats = get_or_create_today_stats()
    
    uploaded = stats.get('uploaded_count', 0)
    limit = stats.get('daily_limit', 10)
    
    return {
        "date": stats['date'],
        "uploaded_today": uploaded,
        "daily_limit": limit,
        "remaining_today": max(0, limit - uploaded),
        "can_upload": uploaded < limit,
        "verified": verify
    }


def get_stats_summary(days=7):
    """
    Get upload history for the last N days
    
    Args:
        days: Number of days to retrieve (default: 7)
    
    Returns:
        list: List of daily stats
    """
    try:
        stats_list = list(
            youtube_upload_stats_collection.find()
            .sort("date", -1)
            .limit(days)
        )
        
        result = []
        for stats in stats_list:
            result.append({
                "date": stats['date'],
                "uploaded": stats.get('uploaded_count', 0),
                "limit": stats.get('daily_limit', 10)
            })
        
        return result
        
    except Exception as e:
        logger.error(f"[UPLOAD TRACKER] Error getting history: {e}")
        return []


# ============================================================================
# INTEGRATION WITH UPLOAD SERVICE
# ============================================================================

def on_video_uploaded_successfully(product_id):
    """
    Call this after successfully uploading a video to YouTube
    
    Args:
        product_id: Product ID that was uploaded
    """
    logger.info(f"[UPLOAD TRACKER] Video uploaded for product: {product_id}")
    
    # Increment the counter
    success = increment_upload_count()
    
    if success:
        stats = get_or_create_today_stats()
        uploaded = stats.get('uploaded_count', 0)
        limit = stats.get('daily_limit', 10)
        
        logger.info(f"[UPLOAD TRACKER] New count: {uploaded}/{limit}")
        
        # Warn if approaching limit
        if uploaded >= limit:
            logger.warning(f"[UPLOAD TRACKER] DAILY LIMIT REACHED: {uploaded}/{limit}")
        elif uploaded >= limit - 2:
            logger.warning(f"[UPLOAD TRACKER] APPROACHING LIMIT: {uploaded}/{limit}")
    else:
        logger.error("[UPLOAD TRACKER] Failed to increment counter!")


# ============================================================================
# CLEANUP
# ============================================================================

def cleanup_old_stats(days_to_keep=30):
    """
    Remove stats older than N days to keep collection small
    
    Args:
        days_to_keep: Number of days to retain (default: 30)
    """
    cutoff_date = (datetime.now() - timedelta(days=days_to_keep)).strftime('%Y-%m-%d')
    
    try:
        result = youtube_upload_stats_collection.delete_many({
            "date": {"$lt": cutoff_date}
        })
        
        if result.deleted_count > 0:
            logger.info(f"[UPLOAD TRACKER] Cleaned up {result.deleted_count} old stats records")
        
    except Exception as e:
        logger.error(f"[UPLOAD TRACKER] Error during cleanup: {e}")