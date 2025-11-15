"""
setup_video_tracker_indexes.py
Run this once to set up the MongoDB indexes with unique constraint
"""

from db import db
from models.video_tracker_schema import VIDEO_TRACKER_INDEXES
import logging

logger = logging.getLogger(__name__)

def setup_video_tracker_indexes():
    """Create all necessary indexes for video tracker collection"""
    
    video_tracker = db.get_collection('youtube_video_tracker')
    
    print("🔧 Setting up video tracker indexes...")
    
    for index_def in VIDEO_TRACKER_INDEXES:
        try:
            keys = index_def.pop('keys')
            video_tracker.create_index(keys, **index_def)
            print(f"✅ Created index: {index_def.get('name', keys)}")
        except Exception as e:
            print(f"❌ Error creating index {index_def.get('name', keys)}: {str(e)}")
    
    print("✅ Video tracker indexes setup complete!")
    
    # Show all indexes
    print("\n📋 Current indexes:")
    for index in video_tracker.list_indexes():
        print(f"  - {index['name']}: {index.get('key', {})}")


if __name__ == '__main__':
    setup_video_tracker_indexes()