# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/views.py
from google_auth.auth import connect_youtube, oauth_callback  # Import your functions (adjust path)

from flask import Blueprint, request, jsonify
from logger_config import logger
from datetime import datetime, timezone
import json
from bson import ObjectId

# ============================================
# CONFIGURATION - Change these settings
# ============================================

# DRY RUN MODE: Set to True for testing (no YouTube upload)
SKIP_YOUTUBE_UPLOAD = True  # <- CHANGE TO False FOR PRODUCTION

# ALWAYS REGENERATE: Set to True to always recreate videos (no skip if exists)
ALWAYS_REGENERATE_VIDEOS = True  # <- Keep True for testing

# ============================================
# CREATE BLUEPRINT
# ============================================
api_bp = Blueprint('api', __name__)


# ============================================
# HELPER FUNCTIONS
# ============================================

def log_mongodb_query(collection_name, query, update_doc, operation="update_one"):
    """Log MongoDB queries in a format that can be used in MongoDB Compass"""
    logger.info("")
    logger.info("="*80)
    logger.info("MONGODB QUERY - COPY TO COMPASS")
    logger.info("="*80)
    logger.info(f"Collection: {collection_name}")
    logger.info(f"Operation: db.{collection_name}.{operation}()")
    logger.info("")
    logger.info("FILTER (Query):")
    logger.info("-"*80)
    query_str = json.dumps(query, indent=2, default=str)
    logger.info(query_str)
    logger.info("")
    logger.info("UPDATE DOCUMENT:")
    logger.info("-"*80)
    update_str = json.dumps(update_doc, indent=2, default=str)
    logger.info(update_str)
    logger.info("="*80)
    logger.info("")


# ============================================
# MAIN PROCESSING FUNCTION
# ============================================

def start_loop(product_ids: list, user_id: str, action: str, **kwargs):
    """
    Main entry point for processing Kafka messages
    Called by kafka_consumer.py
    
    Args:
        product_ids: List of product IDs to process
        user_id: User ID who initiated the action
        action: Action type ('create_video' or 'improve_description')
        **kwargs: Additional fields from Kafka message (customer_id, access_token, etc.)
    
    Returns:
        tuple: (success: bool, result: dict)
    """
    from db import db
    
    logger.info("")
    logger.info("="*80)
    logger.info("START_LOOP INITIATED")
    logger.info("="*80)
    logger.info("")
    
    mode_text = "DRY RUN" if SKIP_YOUTUBE_UPLOAD else "PRODUCTION"
    logger.info(f"Mode: {mode_text}")
    logger.info(f"Action: {action}")
    logger.info(f"User ID: {user_id}")
    logger.info(f"Product Count: {len(product_ids)}")
    logger.info(f"Product IDs: {product_ids}")
    logger.info(f"Extra Params: {list(kwargs.keys())}")
    logger.info("")
    
    if SKIP_YOUTUBE_UPLOAD:
        logger.info("DRY RUN SETTINGS:")
        logger.info(f"  - Always regenerate: {ALWAYS_REGENERATE_VIDEOS}")
        logger.info(f"  - YouTube upload: DISABLED")
        logger.info("")
    
    logger.info("="*80)
    logger.info("")
    
    # Normalize action name
    action = action.replace('create_videos', 'create_video')
    
    try:
        # Get customer_id from kwargs
        customer_id = kwargs.get('customer_id')
        
        # Validate required fields
        if not customer_id:
            error_msg = "[ERROR] customer_id is required but was not provided"
            logger.error(error_msg)
            return False, {"error": error_msg}
        
        if not product_ids:
            error_msg = "[ERROR] product_ids is required but was empty"
            logger.error(error_msg)
            return False, {"error": error_msg}
        
        logger.info(f"[OK] Customer ID: {customer_id}")
        
        # Get database collections
        product_collection = db.get_collection('product')
        customer_collection = db.get_collection('customer')
        merchant_collection = db.get_collection('merchant')
        
        # Convert product IDs to ObjectId
        product_ids_obj = [ObjectId(pid) for pid in product_ids]
        
        # Get customer data
        user_data = customer_collection.find_one({"_id": ObjectId(customer_id)})
        if not user_data:
            error_msg = f"[ERROR] Customer not found: {customer_id}"
            logger.error(error_msg)
            return False, {"error": error_msg}
        
        logger.info(f"[OK] Found customer: {user_data.get('name', 'N/A')}")
        logger.info("")
        
        # Get products
        products = list(product_collection.find({"_id": {"$in": product_ids_obj}}))
        if not products:
            error_msg = f"[ERROR] No products found for IDs: {product_ids}"
            logger.error(error_msg)
            return False, {"error": error_msg}
        
        logger.info(f"[OK] Found {len(products)} products")
        logger.info("")
        
        # Process based on action type
        if action == "create_video":
            logger.info("="*80)
            logger.info("ACTION: CREATE VIDEO")
            logger.info("="*80)
            logger.info("")
            
            # Log product details
            logger.info("PRODUCTS TO PROCESS:")
            logger.info("-"*80)
            for idx, product in enumerate(products, 1):
                product_name = product.get('settings', {}).get('str_name', 'Unknown')
                product_id = str(product.get('_id', ''))
                vendor_code = product.get('settings', {}).get('str_vendorcode', 'N/A')
                
                logger.info(f"Product #{idx}:")
                logger.info(f"  Name: {product_name}")
                logger.info(f"  ID: {product_id}")
                logger.info(f"  Vendor Code: {vendor_code}")
                logger.info("")
            logger.info("-"*80)
            logger.info("")
            
            # Import the actual service
            from services import upload_video_on_youtube
            
            logger.info("Starting video creation service...")
            logger.info("")
            
            # Call the service
            status, result = upload_video_on_youtube(
                is_audio_dynamic=False,
                is_sheet_required=False,
                products=products,
                user_data=user_data,
                product_collection=product_collection,
                customer_collection=customer_collection,
                merchant_collection=merchant_collection,
                skip_youtube_upload=SKIP_YOUTUBE_UPLOAD,
                always_regenerate=ALWAYS_REGENERATE_VIDEOS
            )
            
            if status:
                logger.info("")
                logger.info("="*80)
                logger.info("[SUCCESS] VIDEO CREATION COMPLETED SUCCESSFULLY")
                if SKIP_YOUTUBE_UPLOAD:
                    logger.info("")
                    logger.info("DRY RUN MODE NOTES:")
                    logger.info("  - Videos created (or simulated)")
                    logger.info("  - YouTube upload was SKIPPED")
                    logger.info("  - Kafka message will be marked as CONSUMED")
                    logger.info("  - Database updated with dry_run status")
                logger.info("="*80)
                logger.info("")
            else:
                logger.error("")
                logger.error("="*80)
                logger.error("[ERROR] VIDEO CREATION FAILED")
                logger.error(f"Error: {result}")
                logger.error("="*80)
                logger.error("")
            
            return status, result
            
        elif action == "improve_description":
            logger.info("="*80)
            logger.info("ACTION: IMPROVE DESCRIPTION")
            logger.info("="*80)
            logger.info("")
            
            from services import improve_description_service
            
            logger.info(f"Processing {len(products)} products for description improvement...")
            logger.info("")
            
            status, result = improve_description_service(
                products=products,
                user_data=user_data
            )
            
            if status:
                logger.info("")
                logger.info("="*80)
                logger.info("[SUCCESS] DESCRIPTION IMPROVEMENT COMPLETED")
                logger.info("="*80)
                logger.info("")
            else:
                logger.error("")
                logger.error("="*80)
                logger.error("[ERROR] DESCRIPTION IMPROVEMENT FAILED")
                logger.error(f"Error: {result}")
                logger.error("="*80)
                logger.error("")
            
            return status, result
            
        else:
            error_msg = f"[ERROR] Unknown action: {action}"
            logger.error(error_msg)
            return False, {"error": error_msg}
            
    except Exception as e:
        import traceback
        error_msg = f"Error in start_loop: {str(e)}"
        logger.error("")
        logger.error("="*80)
        logger.error("[ERROR] FATAL ERROR IN START_LOOP")
        logger.error("="*80)
        logger.error(error_msg)
        logger.error("")
        logger.error("Stack Trace:")
        logger.error(traceback.format_exc())
        logger.error("="*80)
        logger.error("")
        return False, {"error": error_msg}
    
    finally:
        logger.info("="*80)
        logger.info("START_LOOP COMPLETED")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("="*80)
        logger.info("")


# ============================================
# API ENDPOINTS
# ============================================

@api_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "ai-video-microservice",
        "mode": "dry_run" if SKIP_YOUTUBE_UPLOAD else "production",
        "dry_run_settings": {
            "enabled": SKIP_YOUTUBE_UPLOAD,
            "always_regenerate": ALWAYS_REGENERATE_VIDEOS
        } if SKIP_YOUTUBE_UPLOAD else None,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }, 200


@api_bp.route('/api/youtube/connect', methods=['GET'])  # Or @app.route if no blueprint
def api_youtube_connect():
    """API wrapper for connect_youtube - returns JSON for Flutter."""
    customer_id = request.args.get('customer_id')
    if not customer_id:
        return jsonify({"status": "error", "message": "Missing customer_id"}), 400
    
    # Pass 'req' (not 'request') to match function signature
    redirect_url = request.args.get('redirect_url', None)
    result = connect_youtube(customer_id, req=request, redirect_url=redirect_url)  # FIXED: req=request
    return jsonify(result)

@api_bp.route('/api/auth_callback_api')  # Matches your url_for("api.auth_callback_api")
def api_auth_callback():
    """Wrapper for oauth_callback - handles Google redirect."""
    return oauth_callback()

@api_bp.route('/config', methods=['GET'])
def get_config():
    """Get current configuration"""
    return {
        "skip_youtube_upload": SKIP_YOUTUBE_UPLOAD,
        "always_regenerate": ALWAYS_REGENERATE_VIDEOS,
        "mode": "dry_run" if SKIP_YOUTUBE_UPLOAD else "production",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }, 200


@api_bp.route('/config/mode', methods=['POST'])
def set_mode():
    """
    Temporarily change mode (for testing)
    Warning: This only affects the running process
    """
    try:
        data = request.get_json()
        new_mode = data.get('dry_run', True)
        
        # Update the global variables
        global SKIP_YOUTUBE_UPLOAD
        SKIP_YOUTUBE_UPLOAD = new_mode
        
        logger.info(f"Mode changed to: {'DRY RUN' if new_mode else 'PRODUCTION'}")
        
        return {
            "status": "success",
            "mode": "dry_run" if new_mode else "production",
            "message": f"Mode changed to {'DRY RUN' if new_mode else 'PRODUCTION'}",
            "warning": "This is temporary - will reset on service restart"
        }, 200
        
    except Exception as e:
        logger.error(f"Error changing mode: {e}")
        return {
            "status": "error",
            "message": str(e)
        }, 500