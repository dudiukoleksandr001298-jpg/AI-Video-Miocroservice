# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/kafka_consumer.py
# UNIFIED CONSUMER: Handles BOTH video creation AND description improvement
# 
# Topics: 
#   - ai_video_topic (video creation with Canva)
#   - ai_description_topic (description improvement with OpenAI)
# 
# Routes based on message "action" field:
#   - action="create_video" ? process_single_product_video()
#   - action="improve_description" ? process_description_improvement()


import json
import os
import time
import traceback
import requests
from datetime import datetime, timezone, timedelta
from base64 import b64encode

from bson import ObjectId
from kafka.consumer.group import KafkaConsumer
from kafka.producer import KafkaProducer
from kafka.errors import KafkaError, NoBrokersAvailable
from db import db
from logger_config import logger
from youtube.youtube_api import upload_video

# YouTube upload is now ENABLED - removed dry_run mode

# ============================================
# KAFKA PRODUCER FOR AUTO-TRIGGERING VIDEO CREATION
# ============================================

# Kafka configuration
KAFKA_SERVERS = ['fi3-honkio-db31.fi3.trivore.fi:9092']
VIDEO_TOPIC = 'ai_video_topic'

# Initialize Kafka producer (lazy initialization)
_kafka_producer = None

def get_kafka_producer():
    """Get or create Kafka producer instance"""
    global _kafka_producer
    if _kafka_producer is None:
        try:
            _kafka_producer = KafkaProducer(
                bootstrap_servers=KAFKA_SERVERS,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                acks='all',  # Wait for all replicas
                retries=3
            )
            logger.info("[KAFKA PRODUCER] Producer initialized successfully")
        except Exception as e:
            logger.error(f"[KAFKA PRODUCER] Failed to initialize producer: {e}")
            _kafka_producer = None
    return _kafka_producer


def send_video_creation_message(product_id, customer_id, user_id, merchant_id=None, role=None):
    """
    Send a message to ai_video_topic to trigger video creation
    
    Args:
        product_id: Product ID to create video for
        customer_id: Customer ID
        user_id: User ID
        merchant_id: Merchant ID (optional)
        role: User role (optional)
    
    Returns:
        bool: True if message sent successfully, False otherwise
    """
    try:
        producer = get_kafka_producer()
        if not producer:
            logger.error("[KAFKA PRODUCER] Producer not available")
            return False
        
        # Create video creation message
        message = {
            "product_id": product_id,
            "customer_id": customer_id,
            "user_id": user_id,
            "merchant_id": merchant_id or customer_id,
            "role": role,
            "action": "create_video",
            "source": "ai-video-microservice-auto",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "application_id": "ai-video-microservice;auto;1.0",
            "version": 3,
            "triggered_by": "description_improvement"
        }
        
        logger.info("")
        logger.info("="*80)
        logger.info("AUTO-TRIGGERING VIDEO CREATION")
        logger.info("="*80)
        logger.info(f"  Product ID: {product_id}")
        logger.info(f"  Customer ID: {customer_id}")
        logger.info(f"  Target Topic: {VIDEO_TOPIC}")
        logger.info("")
        logger.info("Message to send:")
        logger.info(json.dumps(message, indent=2))
        logger.info("")
        
        # Send message
        future = producer.send(VIDEO_TOPIC, value=message)
        
        # Wait for acknowledgment (with timeout)
        record_metadata = future.get(timeout=10)
        
        logger.info(f"[OK] Video creation message sent successfully")
        logger.info(f"  Topic: {record_metadata.topic}")
        logger.info(f"  Partition: {record_metadata.partition}")
        logger.info(f"  Offset: {record_metadata.offset}")
        logger.info("="*80)
        logger.info("")
        
        return True
        
    except Exception as e:
        logger.error(f"[ERROR] Failed to send video creation message: {e}")
        logger.error(traceback.format_exc())
        return False



# ============================================
# DESCRIPTION IMPROVEMENT FUNCTIONS (OpenAI)
# ============================================

def get_openai_prompt_from_settings(customer_id):
    """Get the predefined OpenAI prompt from customer settings"""
    try:
        customer_collection = db.get_collection('customer')
        customer = customer_collection.find_one({"_id": ObjectId(customer_id)})
        
        if customer and 'description_improvement_prompt' in customer:
            prompt = customer['description_improvement_prompt']
            logger.info(f"[OK] Loaded custom prompt for customer {customer_id}")
            return prompt
        else:
            # Default prompt
            default_prompt = """You are a professional product description writer.

Improve the following product description to be more engaging, detailed, and SEO-friendly.
Keep the same language as the original. Add relevant details about features, benefits, and use cases.

Original Description:
{original_description}

Improved Description:"""
            logger.info(f"[INFO] Using default prompt")
            return default_prompt
            
    except Exception as e:
        logger.error(f"[ERROR] Failed to get prompt: {e}")
        return """Improve this product description:

{original_description}

Improved:"""


def get_openai_config(customer_id):
    """Get OpenAI API configuration"""
    try:
        customer_collection = db.get_collection('customer')
        customer = customer_collection.find_one({"_id": ObjectId(customer_id)})
        
        config = {'api_key': None, 'model': 'gpt-4o-mini'}
        
        if customer and 'openai_api_key' in customer:
            config['api_key'] = customer['openai_api_key']
            logger.info("[OK] Using customer OpenAI API key")
        else:
            config['api_key'] = os.getenv('OPENAI_API_KEY')
            logger.info("[OK] Using shared OpenAI API key")
        
        if customer and 'openai_model' in customer:
            config['model'] = customer['openai_model']
        
        return config
    except Exception as e:
        logger.error(f"[ERROR] Failed to get OpenAI config: {e}")
        return {'api_key': os.getenv('OPENAI_API_KEY'), 'model': 'gpt-4o-mini'}


def improve_description_with_openai(original_description, prompt_template, customer_id):
    """Call OpenAI API to improve product description"""
    try:
        logger.info("")
        logger.info("="*80)
        logger.info("CALLING OPENAI API")
        logger.info("="*80)
        
        config = get_openai_config(customer_id)
        
        if not config['api_key']:
            logger.error("[ERROR] No OpenAI API key found!")
            return None
        
        full_prompt = prompt_template.replace('{original_description}', original_description)
        
        logger.info(f"Original: {len(original_description)} chars | Model: {config['model']}")
        
        headers = {
            'Authorization': f"Bearer {config['api_key']}",
            'Content-Type': 'application/json'
        }
        
        payload = {
            'model': config['model'],
            'messages': [{'role': 'user', 'content': full_prompt}],
            'temperature': 0.7,
            'max_tokens': 2000
        }
        
        logger.info("Sending request to OpenAI...")
        
        response = requests.post(
            'https://api.openai.com/v1/chat/completions',
            headers=headers,
            json=payload,
            timeout=60
        )
        
        logger.info(f"Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            improved = result['choices'][0]['message']['content'].strip()
            logger.info(f"[OK] Improved: {len(improved)} chars | Tokens: {result.get('usage', {}).get('total_tokens', 'N/A')}")
            logger.info("="*80)
            return improved
        else:
            logger.error(f"[ERROR] OpenAI error: {response.status_code}")
            return None
            
    except Exception as e:
        logger.error(f"[ERROR] Failed to improve description: {e}")
        logger.error(traceback.format_exc())
        return None


def process_description_improvement(product_id, message_data):
    """Process description improvement for a single product"""
    start_time = time.time()
    product_collection = db.get_collection('product')
    
    try:
        logger.info("")
        logger.info("*"*80)
        logger.info("DESCRIPTION IMPROVEMENT PIPELINE - START")
        logger.info("*"*80)
        logger.info(f"Function: process_description_improvement()")
        logger.info(f"Product ID: {product_id}")
        logger.info(f"Started at: {datetime.now(timezone.utc).isoformat()}")
        logger.info("*"*80)
        logger.info("")
        
        logger.info("")
        logger.info("="*80)
        logger.info("DESCRIPTION IMPROVEMENT - GET PRODUCT")
        logger.info("="*80)
        
        product = product_collection.find_one({"_id": ObjectId(product_id)})
        
        if not product:
            logger.error(f"[ERROR] Product not found: {product_id}")
            return False
        
        product_name = product.get('settings', {}).get('str_name', 'Unknown')
        original_description = product.get('settings', {}).get('str_description', '')
        customer_id = message_data.get('customer_id') or product.get('custom_fields', {}).get('customer_id')
        
        logger.info(f"[OK] Product: {product_name}")
        logger.info(f"[OK] Description: {len(original_description)} chars")
        logger.info("="*80)
        
        if not original_description or len(original_description) < 20:
            logger.warning("[WARNING] Description too short, skipping")
            return False
        
        prompt_template = get_openai_prompt_from_settings(customer_id)
        improved_description = improve_description_with_openai(original_description, prompt_template, customer_id)
        
        if not improved_description:
            logger.error("[ERROR] Failed to improve description")
            return False
        
        logger.info("")
        logger.info("="*80)
        logger.info("UPDATING MONGODB")
        logger.info("="*80)
        
        update_doc = {
            "$set": {
                "custom_fields.enhanced_long_description": improved_description,
                "custom_fields.is_description_improved": True,
                "custom_fields.description_improved_at": datetime.now(timezone.utc),
                "custom_fields.approval_status": "pending",
                "custom_fields.description_improvement_metadata": {
                    "original_length": len(original_description),
                    "improved_length": len(improved_description),
                    "improved_by": "openai",
                    "model_used": get_openai_config(customer_id)['model'],
                    "improved_at": datetime.now(timezone.utc)
                }
            }
        }
        
        result = product_collection.update_one({"_id": ObjectId(product_id)}, update_doc)
        
        if result.modified_count > 0:
            logger.info("[OK] Product updated: is_description_improved=true, approval_status=pending")
        
        logger.info("="*80)
        logger.info("[SUCCESS] Description improvement complete!")
        
        elapsed_time = time.time() - start_time
        logger.info("")
        logger.info("*"*80)
        logger.info("DESCRIPTION IMPROVEMENT PIPELINE - COMPLETED")
        logger.info("*"*80)
        logger.info(f"Product ID: {product_id}")
        logger.info(f"Completed at: {datetime.now(timezone.utc).isoformat()}")
        logger.info(f"Processing time: {elapsed_time:.2f} seconds")
        logger.info(f"Status: SUCCESS")
        logger.info("*"*80)
        logger.info("")
        
        # ========================================
        # AUTO-TRIGGER VIDEO CREATION
        # ========================================
        logger.info("")
        logger.info(">"*80)
        logger.info("AUTO-TRIGGER: SENDING VIDEO CREATION MESSAGE")
        logger.info(">"*80)
        
        # Extract customer info from message
        customer_id = message_data.get('customer_id')
        user_id = message_data.get('user_id')
        merchant_id = message_data.get('merchant_id')
        role = message_data.get('role')
        
        if customer_id:
            video_message_sent = send_video_creation_message(
                product_id=product_id,
                customer_id=customer_id,
                user_id=user_id,
                merchant_id=merchant_id,
                role=role
            )
            
            if video_message_sent:
                logger.info("[OK] Video creation message sent - video will be created automatically")
                logger.info("[OK] Product will go through video creation pipeline next")
            else:
                logger.warning("[WARNING] Failed to send video creation message")
                logger.warning("[WARNING] Video must be triggered manually")
        else:
            logger.warning("[WARNING] No customer_id in message - cannot auto-trigger video creation")
        
        logger.info(">"*80)
        logger.info("")
        
        return True
        
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error("")
        logger.error("*"*80)
        logger.error("DESCRIPTION IMPROVEMENT PIPELINE - FAILED")
        logger.error("*"*80)
        logger.error(f"Product ID: {product_id}")
        logger.error(f"Failed at: {datetime.now(timezone.utc).isoformat()}")
        logger.error(f"Processing time: {elapsed_time:.2f} seconds")
        logger.error(f"Error: {e}")
        logger.error(f"Description improvement failed: {e}")
        logger.error(traceback.format_exc())
        logger.error("*"*80)
        logger.error("")
        return False


# ============================================
# YOUTUBE UPLOAD LIMIT FUNCTIONS
# ============================================

def get_daily_upload_stats(customer_id):
    """
    Get today's upload statistics for daily limit checking
    
    Args:
        customer_id: Customer ID to check limits for
        
    Returns:
        dict: {
            'uploaded_today': int,
            'daily_limit': int,
            'can_upload': bool,
            'remaining': int
        }
    """
    try:
        product_collection = db.get_collection('product')
        customer_collection = db.get_collection('customer')
        
        # Get customer's daily limit (default: 10)
        customer = customer_collection.find_one({"_id": ObjectId(customer_id)})
        daily_limit = 10  # Default YouTube limit for new channels
        
        if customer and 'youtube_daily_upload_limit' in customer:
            daily_limit = customer['youtube_daily_upload_limit']
        
        # Count uploads today (UTC)
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        
        uploaded_today = product_collection.count_documents({
            "custom_fields.customer_id": customer_id,
            "custom_fields.is_uploaded": True,
            "custom_fields.uploaded_at": {"$gte": today_start}
        })
        
        remaining = max(0, daily_limit - uploaded_today)
        can_upload = remaining > 0
        
        logger.info(f"[LIMIT CHECK] Customer: {customer_id}")
        logger.info(f"[LIMIT CHECK] Uploaded today: {uploaded_today}/{daily_limit}")
        logger.info(f"[LIMIT CHECK] Remaining: {remaining}")
        logger.info(f"[LIMIT CHECK] Can upload: {can_upload}")
        
        return {
            'uploaded_today': uploaded_today,
            'daily_limit': daily_limit,
            'can_upload': can_upload,
            'remaining': remaining,
            'reset_time': (today_start + timedelta(days=1)).isoformat()
        }
        
    except Exception as e:
        logger.error(f"[ERROR] Failed to get daily upload stats: {e}")
        # Return safe defaults on error
        return {
            'uploaded_today': 0,
            'daily_limit': 10,
            'can_upload': True,
            'remaining': 10,
            'reset_time': None
        }


def check_daily_limit_before_processing(customer_id):
    """
    Check if we can process more videos today
    
    Returns:
        tuple: (can_proceed: bool, stats: dict)
    """
    stats = get_daily_upload_stats(customer_id)
    
    if not stats['can_upload']:
        logger.warning("")
        logger.warning("="*80)
        logger.warning("DAILY UPLOAD LIMIT REACHED")
        logger.warning("="*80)
        logger.warning(f"  Uploaded today: {stats['uploaded_today']}/{stats['daily_limit']}")
        logger.warning(f"  Remaining: {stats['remaining']}")
        logger.warning(f"  Limit resets at: {stats['reset_time']}")
        logger.warning("="*80)
        logger.warning("  ACTION: Pausing video processing until limit resets")
        logger.warning("  NOTE: Messages remain in Kafka queue")
        logger.warning("="*80)
        logger.warning("")
        return False, stats
    
    return True, stats


def mark_product_as_limit_reached(product_id, reset_time):
    """
    Mark product as waiting for daily limit reset
    """
    try:
        product_collection = db.get_collection('product')
        
        update_doc = {
            "$set": {
                "custom_fields.video_status": "waiting_for_limit_reset",
                "custom_fields.limit_wait_started_at": datetime.now(timezone.utc),
                "custom_fields.limit_reset_time": reset_time,
                "custom_fields.is_queued": True  # Keep it queued
            }
        }
        
        product_collection.update_one(
            {"_id": ObjectId(product_id)},
            update_doc
        )
        
        logger.info(f"[LIMIT WAIT] Product {product_id} marked as waiting for limit reset")
        
    except Exception as e:
        logger.error(f"[ERROR] Failed to mark product as waiting: {e}")


# ============================================
# CANVA VIDEO CREATION FUNCTIONS
# ============================================

def validate_canva_config():
    """Validate Canva configuration on startup"""
    client_id = os.getenv('CANVA_CLIENT_ID')
    client_secret = os.getenv('CANVA_CLIENT_SECRET')
    
    logger.info("")
    logger.info("="*80)
    logger.info("VALIDATING CANVA CONFIGURATION")
    logger.info("="*80)
    
    if not client_id:
        logger.error("[ERROR] CANVA_CLIENT_ID not set in .env file")
        logger.error("[ERROR] Canva video creation will not work")
        return False
    
    if not client_secret:
        logger.error("[ERROR] CANVA_CLIENT_SECRET not set in .env file")
        logger.error("[ERROR] Token refresh will not work")
        return False
    
    logger.info(f"[OK] CANVA_CLIENT_ID: {client_id}")
    logger.info(f"[OK] CANVA_CLIENT_SECRET: {'*' * 20}... (hidden)")
    logger.info(f"[OK] CANVA_BASE_URL: {os.getenv('CANVA_BASE_URL', 'https://api.canva.com/rest/v1')}")
    logger.info(f"[OK] CANVA_REDIRECT_URI: {os.getenv('CANVA_REDIRECT_URI', 'Not set')}")
    logger.info(f"[OK] Default Template ID: {os.getenv('CANVA_TEMPLATE_ID', 'default-template-123')}")
    logger.info("")
    logger.info("[NOTE] Customer-specific tokens will be read from MongoDB")
    logger.info("[NOTE] Tokens will be automatically refreshed when expired")
    logger.info("="*80)
    logger.info("")
    
    return True


def get_canva_credentials(customer_collection, customer_id):
    """
    Get Canva credentials with proper fallback logic
    
    Priority:
    1. Customer-specific credentials from MongoDB
    2. Application-level credentials from environment
    
    Returns:
        dict with client_id, client_secret, access_token, refresh_token, token_expires_at, template_id
    """
    credentials = {
        'client_id': os.getenv('CANVA_CLIENT_ID'),
        'client_secret': os.getenv('CANVA_CLIENT_SECRET'),
        'template_id': os.getenv('CANVA_TEMPLATE_ID', 'default-template-123'),
        'access_token': None,
        'refresh_token': None,
        'token_expires_at': None
    }
    
    # Get customer-specific tokens
    customer = customer_collection.find_one({"_id": ObjectId(customer_id)})
    
    if customer:
        # Customer can override client_id/secret if they have their own app
        credentials['client_id'] = customer.get('canva_client_id') or credentials['client_id']
        credentials['client_secret'] = customer.get('canva_client_secret') or credentials['client_secret']
        credentials['template_id'] = customer.get('canva_template_id') or credentials['template_id']
        
        # Tokens are always customer-specific
        credentials['access_token'] = customer.get('canva_access_token')
        credentials['refresh_token'] = customer.get('canva_refresh_token')
        credentials['token_expires_at'] = customer.get('canva_token_expires_at')
    
    return credentials


def refresh_canva_token(refresh_token: str, client_id: str, client_secret: str) -> dict:
    """
    Refresh Canva access token using refresh token
    
    CRITICAL: Canva uses ROTATING refresh tokens!
    - Each refresh token can only be used ONCE
    - You get a NEW refresh token with each refresh
    - MUST save the new refresh token to MongoDB
    
    Args:
        refresh_token: Current refresh token
        client_id: Canva client ID
        client_secret: Canva client secret
        
    Returns:
        dict with 'access_token', 'refresh_token', 'expires_in', 'token_type'
        or None if refresh fails
    """
    try:
        logger.info("")
        logger.info("="*80)
        logger.info("REFRESHING CANVA ACCESS TOKEN")
        logger.info("="*80)
        logger.info(f"Using refresh token: {refresh_token[:20]}...")
        logger.info(f"Using client ID: {client_id}")
        logger.info("")
        
        # Create Basic Auth header (recommended by Canva)
        credentials = f"{client_id}:{client_secret}"
        encoded_credentials = b64encode(credentials.encode()).decode()
        
        # Call Canva token endpoint
        response = requests.post(
            'https://api.canva.com/rest/v1/oauth/token',
            headers={
                'Authorization': f'Basic {encoded_credentials}',
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            data={
                'grant_type': 'refresh_token',
                'refresh_token': refresh_token,
            },
            timeout=30
        )
        
        logger.info(f"[RESPONSE] Status code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            
            logger.info(f"[OK] Token refreshed successfully")
            logger.info(f"[OK] New access token: {data['access_token'][:20]}...")
            logger.info(f"[OK] New refresh token: {data['refresh_token'][:20]}...")
            logger.info(f"[OK] Expires in: {data['expires_in']} seconds")
            logger.info("="*80)
            logger.info("")
            
            return {
                'access_token': data['access_token'],
                'refresh_token': data['refresh_token'],  # NEW refresh token!
                'expires_in': data['expires_in'],
                'token_type': data.get('token_type', 'Bearer')
            }
        else:
            logger.error(f"[ERROR] Failed to refresh token")
            logger.error(f"[ERROR] Status: {response.status_code}")
            logger.error(f"[ERROR] Response: {response.text}")
            logger.error("="*80)
            logger.error("")
            return None
            
    except Exception as e:
        logger.error(f"[ERROR] Exception while refreshing token: {e}")
        logger.error(traceback.format_exc())
        logger.error("="*80)
        logger.error("")
        return None


def process_single_product_video(product_id, message_data):
    """
    Process video creation for a single product
    This function handles ALL steps and logs each one clearly
    
    IMPORTANT: Checks daily YouTube upload limit BEFORE processing
    Returns "LIMIT_REACHED" if daily limit is reached (message NOT committed)
    """
    start_time = time.time()
    product_collection = db.get_collection('product')
    customer_collection = db.get_collection('customer')
    
    try:
        logger.info("")
        logger.info("*"*80)
        logger.info("VIDEO CREATION PIPELINE - START")
        logger.info("*"*80)
        logger.info(f"Function: process_single_product_video()")
        logger.info(f"Product ID: {product_id}")
        logger.info(f"Customer ID: {message_data.get('customer_id', 'N/A')}")
        logger.info(f"Started at: {datetime.now(timezone.utc).isoformat()}")
        logger.info("*"*80)
        logger.info("")
        
        # ========================================
        # STEP 1: CHECK DAILY UPLOAD LIMIT
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 1: DAILY UPLOAD LIMIT CHECK")
        logger.info("="*80)
        
        customer_id = message_data.get('customer_id')
        
        if not customer_id:
            logger.error("[ERROR] No customer_id in message, cannot check limit")
            logger.error("[ERROR] Will proceed without limit check (UNSAFE)")
        else:
            can_proceed, stats = check_daily_limit_before_processing(customer_id)
            
            if not can_proceed:
                # ========================================
                # DAILY LIMIT REACHED - PAUSE PROCESSING
                # ========================================
                logger.warning("[PAUSE] Daily upload limit reached")
                logger.warning("[PAUSE] Message will NOT be committed")
                logger.warning("[PAUSE] Message stays in Kafka queue")
                logger.warning("[PAUSE] Will retry when limit resets")
                logger.warning("="*80)
                logger.warning("")
                
                # Mark product as waiting for limit reset
                mark_product_as_limit_reached(product_id, stats['reset_time'])
                
                # Return special code to indicate limit reached
                # This tells the consumer NOT to commit this message
                return "LIMIT_REACHED"
        
        logger.info("[OK] Daily limit check passed, proceeding with video creation")
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 2: EXTRACT PRODUCT FROM MONGODB
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 2: EXTRACT PRODUCT FROM MONGODB")
        logger.info("="*80)
        
        query = {"_id": ObjectId(product_id)}
        logger.info("MongoDB Query:")
        logger.info(f"  Collection: product")
        logger.info(f"  Filter: {json.dumps(query, indent=2, default=str)}")
        logger.info("")
        
        product = product_collection.find_one(query)
        
        if not product:
            logger.error(f"[ERROR] Product not found: {product_id}")
            return False
        
        product_name = product.get('settings', {}).get('str_name', 'Unknown')
        vendor_code = product.get('settings', {}).get('str_vendorcode', 'N/A')
        description = product.get('settings', {}).get('str_description', 'N/A')
        
        logger.info("[OK] Product Found:")
        logger.info(f"  ID: {product_id}")
        logger.info(f"  Name: {product_name}")
        logger.info(f"  Vendor Code: {vendor_code}")
        logger.info(f"  Description: {description[:100]}..." if len(description) > 100 else f"  Description: {description}")
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 3: UPDATE STATUS TO "PROCESSING"
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 3: UPDATE PRODUCT STATUS TO 'PROCESSING'")
        logger.info("="*80)
        
        update_query = {"_id": ObjectId(product_id)}
        update_doc = {
            "$set": {
                "custom_fields.video_status": "processing",
                "custom_fields.processing_started_at": datetime.now(timezone.utc),
                "custom_fields.is_queued": True
            }
        }
        
        logger.info("MongoDB Update Query:")
        logger.info(f"  Collection: product")
        logger.info(f"  Filter: {json.dumps(update_query, indent=2, default=str)}")
        logger.info(f"  Update: {json.dumps(update_doc, indent=2, default=str)}")
        logger.info("")
        
        result = product_collection.update_one(update_query, update_doc)
        
        if result.modified_count > 0:
            logger.info("[OK] Status updated to 'processing'")
        else:
            logger.warning("[WARNING] Status not updated (already set or product not found)")
        
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 4: GET IMAGE LINK FROM HAMMER API
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 4: GET IMAGE LINK FROM HAMMER API")
        logger.info("="*80)
        logger.info(f"  Product ID: {product_id}")
        logger.info(f"  Product Name: {product_name}")
        logger.info(f"  Vendor Code: {vendor_code}")
        logger.info("")
        
        # TODO: Replace with actual Hammer API call
        hammer_api_url = os.getenv('HAMMER_API_URL')
        hammer_api_key = os.getenv('HAMMER_API_KEY')
        
        logger.info("[API] Calling Hammer API...")
        logger.info(f"  Endpoint: {hammer_api_url}/products/{vendor_code}/image")
        logger.info("")
        
        # REAL API CALL
        try:
            image_response = requests.get(
                f"{hammer_api_url}/products/{vendor_code}/image",
                headers={'Authorization': f'Bearer {hammer_api_key}'},
                timeout=30
            )
            
            if image_response.status_code == 200:
                image_data = image_response.json()
                image_url = image_data.get('url')
                logger.info("[OK] Image Retrieved from Hammer API:")
                logger.info(f"  Image URL: {image_url}")
            else:
                logger.error(f"[ERROR] Hammer API failed: {image_response.status_code}")
                # Fallback to simulated URL
                image_url = f"https://hammer-api.example.com/images/{vendor_code}.jpg"
                logger.warning(f"[FALLBACK] Using simulated URL: {image_url}")
        except Exception as e:
            logger.error(f"[ERROR] Hammer API exception: {e}")
            # Fallback to simulated URL
            image_url = f"https://hammer-api.example.com/images/{vendor_code}.jpg"
            logger.warning(f"[FALLBACK] Using simulated URL: {image_url}")
        
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 5: UPDATE PRODUCT WITH IMAGE URL
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 5: UPDATE PRODUCT WITH IMAGE URL IN MONGODB")
        logger.info("="*80)
        
        update_query = {"_id": ObjectId(product_id)}
        update_doc = {
            "$set": {
                "custom_fields.product_image_url": image_url,
                "custom_fields.image_fetched_at": datetime.now(timezone.utc)
            }
        }
        
        logger.info("MongoDB Update Query:")
        logger.info(f"  Collection: product")
        logger.info(f"  Filter: {json.dumps(update_query, indent=2, default=str)}")
        logger.info(f"  Update: {json.dumps(update_doc, indent=2, default=str)}")
        logger.info("")
        
        result = product_collection.update_one(update_query, update_doc)
        
        if result.modified_count > 0:
            logger.info("[OK] Product updated with image URL")
        else:
            logger.warning("[WARNING] Image URL not saved (already set or product not found)")
        
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 6: START CANVA VIDEO CREATION
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 6: START CANVA VIDEO CREATION PROCESS")
        logger.info("="*80)
        logger.info(f"  Product: {product_name}")
        logger.info(f"  Image URL: {image_url}")
        logger.info("")
        
        # Get customer ID and credentials
        customer_id = message_data.get('customer_id')
        
        if not customer_id:
            raise Exception("customer_id not found in message data")
        
        # Get Canva credentials using new helper function
        canva_creds = get_canva_credentials(customer_collection, customer_id)
        
        canva_client_id = canva_creds['client_id']
        canva_client_secret = canva_creds['client_secret']
        canva_template_id = canva_creds['template_id']
        canva_access_token = canva_creds['access_token']
        canva_refresh_token = canva_creds['refresh_token']
        canva_token_expires_at = canva_creds['token_expires_at']
        
        # Validation
        if not canva_client_id or not canva_client_secret:
            raise Exception("Canva client credentials not configured. Set CANVA_CLIENT_ID and CANVA_CLIENT_SECRET in .env")
        
        # Check if we have Canva credentials
        use_real_canva = bool(canva_access_token and canva_refresh_token)
        
        if use_real_canva:
            logger.info(f"[CONFIG] Canva Mode: REAL API CALLS")
            logger.info(f"[CONFIG] Canva Client ID: {canva_client_id}")
            logger.info(f"[CONFIG] Canva Template ID: {canva_template_id}")
            logger.info(f"[CONFIG] Canva Access Token: {canva_access_token[:20]}...")
            logger.info(f"[CONFIG] Token Expires At: {canva_token_expires_at}")
            
            # Check if token is expired and refresh if needed
            if canva_token_expires_at:
                try:
                    # Parse ISO format datetime string
                    expires_at = datetime.fromisoformat(canva_token_expires_at.replace('Z', '+00:00'))
                except (ValueError, AttributeError) as e:
                    logger.warning(f"[TOKEN] Invalid expiry format: {canva_token_expires_at}")
                    expires_at = datetime.now(timezone.utc) - timedelta(hours=1)  # Force refresh
                
                if expires_at <= datetime.now(timezone.utc):
                    logger.warning(f"[TOKEN] Access token expired, refreshing...")
                    
                    # Refresh the access token
                    new_tokens = refresh_canva_token(
                        refresh_token=canva_refresh_token,
                        client_id=canva_client_id,
                        client_secret=canva_client_secret
                    )
                    
                    if new_tokens:
                        canva_access_token = new_tokens['access_token']
                        canva_refresh_token = new_tokens['refresh_token']  # NEW refresh token!
                        
                        # Calculate new expiry time
                        new_expires_at = datetime.now(timezone.utc) + timedelta(seconds=new_tokens['expires_in'])
                        
                        # CRITICAL: Update BOTH tokens in MongoDB
                        customer_collection.update_one(
                            {'_id': ObjectId(customer_id)},
                            {
                                '$set': {
                                    'canva_access_token': canva_access_token,
                                    'canva_refresh_token': canva_refresh_token,
                                    'canva_token_expires_at': new_expires_at.isoformat(),
                                    'canva_token_refreshed_at': datetime.now(timezone.utc).isoformat()
                                }
                            }
                        )
                        
                        logger.info(f"[TOKEN] Successfully refreshed access token")
                        logger.info(f"[TOKEN] New access token: {canva_access_token[:20]}...")
                        logger.info(f"[TOKEN] New refresh token: {canva_refresh_token[:20]}...")
                        logger.info(f"[TOKEN] New expiry: {new_expires_at.isoformat()}")
                    else:
                        logger.error(f"[TOKEN] Failed to refresh token, will use simulation mode")
                        use_real_canva = False
                else:
                    logger.info(f"[TOKEN] Access token still valid")
            else:
                logger.warning(f"[TOKEN] No expiry time set, token may be expired")
        else:
            logger.warning(f"[CONFIG] Canva Mode: SIMULATION (tokens not found)")
            logger.warning(f"[CONFIG] To enable real Canva API:")
            logger.warning(f"[CONFIG]   - Add 'canva_access_token' and 'canva_refresh_token' to customer document")
            logger.warning(f"[CONFIG]   - Tokens must be obtained via OAuth flow in Flutter app")
        
        logger.info("")
        
        # Variables to store Canva IDs
        design_id = None
        export_id = None
        video_filename = None
        video_path = None
        
        if use_real_canva:
            # ============================================
            # REAL CANVA API EXECUTION
            # ============================================
            
            # Prepare video data
            video_data = {
                'template_id': canva_template_id,
                'title': product_name,
                'description': description,
                'images': [image_url],
                'output_format': 'mp4',
                'duration': 15  # 15 second video
            }
            
            logger.info("[CANVA] Step 1: Creating design from template...")
            logger.info(f"  Template ID: {canva_template_id}")
            logger.info(f"  Product: {product_name}")
            logger.info(f"  Request URL: https://api.canva.com/v1/designs")
            logger.info(f"  Method: POST")
            logger.info(f"  Authorization: Bearer {canva_access_token[:20]}...")
            logger.info("")
            
            logger.info("  Request Payload:")
            logger.info(f"    - template_id: {canva_template_id}")
            logger.info(f"    - title: {product_name}")
            logger.info(f"    - description: {description[:50]}...")
            logger.info(f"    - images count: {len([image_url])}")
            logger.info(f"    - output_format: mp4")
            logger.info(f"    - duration: 15 seconds")
            logger.info("")
            
            # REAL CANVA API CALL - Create Design
            logger.info("[API CALL] Sending request to Canva API...")
            api_call_start = time.time()
            design_response = requests.post(
                'https://api.canva.com/v1/designs',
                headers={
                    'Authorization': f'Bearer {canva_access_token}',
                    'Content-Type': 'application/json'
                },
                json=video_data,
                timeout=30
            )
            
            api_call_duration = time.time() - api_call_start
            logger.info(f"[API RESPONSE] Received response in {api_call_duration:.2f} seconds")
            logger.info(f"[API RESPONSE] Status Code: {design_response.status_code}")
            logger.info("")
            
            if design_response.status_code not in [200, 201]:
                logger.error(f"[ERROR] Canva API failed: {design_response.status_code}")
                logger.error(f"[ERROR] Response Headers: {dict(design_response.headers)}")
                logger.error(f"[ERROR] Response Body: {design_response.text}")
                raise Exception(f"Canva design creation failed: {design_response.status_code}")
            
            design_result = design_response.json()
            design_id = design_result.get('id')
            
            logger.info(f"[OK] Design created successfully")
            logger.info(f"[OK] Design ID: {design_id}")
            logger.info(f"[OK] API call time: {api_call_duration:.2f}s")
            logger.info("")
            
            # Start export process
            logger.info("[CANVA] Step 2: Starting video export...")
            logger.info(f"  Design ID: {design_id}")
            logger.info(f"  Export Format: MP4")
            logger.info(f"  Quality: High")
            logger.info(f"  Request URL: https://api.canva.com/v1/designs/{design_id}/export")
            logger.info(f"  Method: POST")
            logger.info("")
            
            logger.info("[API CALL] Sending export request to Canva...")
            export_start = time.time()
            export_response = requests.post(
                f'https://api.canva.com/v1/designs/{design_id}/export',
                headers={
                    'Authorization': f'Bearer {canva_access_token}',
                    'Content-Type': 'application/json'
                },
                json={
                    'format': 'mp4',
                    'quality': 'high'
                },
                timeout=30
            )
            
            export_call_duration = time.time() - export_start
            logger.info(f"[API RESPONSE] Export request completed in {export_call_duration:.2f} seconds")
            logger.info(f"[API RESPONSE] Status Code: {export_response.status_code}")
            logger.info("")
            
            if export_response.status_code not in [200, 201]:
                logger.error(f"[ERROR] Canva export failed: {export_response.status_code}")
                logger.error(f"[ERROR] Response Headers: {dict(export_response.headers)}")
                logger.error(f"[ERROR] Response Body: {export_response.text}")
                raise Exception(f"Canva export failed: {export_response.status_code}")
            
            export_result = export_response.json()
            export_id = export_result.get('id')
            
            logger.info(f"[OK] Export started successfully")
            logger.info(f"[OK] Export ID: {export_id}")
            logger.info(f"[OK] API call time: {export_call_duration:.2f}s")
            logger.info("")
            
            # Poll for completion
            logger.info("[CANVA] Step 3: Waiting for video export to complete...")
            logger.info(f"  Export ID: {export_id}")
            logger.info(f"  Polling interval: 5 seconds")
            logger.info(f"  Max wait time: 5 minutes ({max_attempts} attempts)")
            logger.info("")
            
            max_attempts = 60  # 5 minutes max
            attempt = 0
            video_url = None
            poll_start_time = time.time()
            
            while attempt < max_attempts:
                attempt += 1
                logger.info(f"[POLLING] Attempt {attempt}/{max_attempts} - Checking export status...")
                
                status_response = requests.get(
                    f'https://api.canva.com/v1/exports/{export_id}',
                    headers={'Authorization': f'Bearer {canva_access_token}'},
                    timeout=30
                )
                
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    status = status_data.get('status')
                    
                    logger.info(f"[POLLING] Status: {status}")
                    
                    if status == 'completed':
                        video_url = status_data.get('url')
                        poll_duration = time.time() - poll_start_time
                        logger.info(f"[OK] Video export completed!")
                        logger.info(f"[OK] Export Status: {status}")
                        logger.info(f"[OK] Video URL: {video_url}")
                        logger.info(f"[OK] Total polling time: {poll_duration:.2f} seconds")
                        logger.info(f"[OK] Total attempts: {attempt}")
                        break
                    elif status == 'failed':
                        logger.error(f"[ERROR] Video export failed")
                        logger.error(f"[ERROR] Status data: {status_data}")
                        raise Exception("Canva export failed")
                    else:
                        logger.info(f"  Export status: {status} (waiting...)")
                else:
                    logger.warning(f"[WARNING] Status check returned {status_response.status_code}")
                
                if attempt < max_attempts:
                    time.sleep(5)
            
            poll_duration = time.time() - poll_start_time
            
            if not video_url:
                logger.error(f"[ERROR] Video export timeout after {poll_duration:.2f} seconds")
                logger.error(f"[ERROR] Max attempts ({max_attempts}) reached")
                raise Exception("Video export timeout - took longer than 5 minutes")
            
            logger.info("")
            
            # Download video file
            logger.info("[CANVA] Step 4: Downloading video file from Canva...")
            logger.info(f"  Source URL: {video_url}")
            logger.info(f"  Target directory: /app/videos/")
            logger.info("")
            
            logger.info("[DOWNLOAD] Starting video download...")
            download_start = time.time()
            video_download_response = requests.get(video_url, timeout=120)
            download_duration = time.time() - download_start
            
            logger.info(f"[DOWNLOAD] Download completed in {download_duration:.2f} seconds")
            logger.info(f"[DOWNLOAD] Status Code: {video_download_response.status_code}")
            logger.info(f"[DOWNLOAD] Content Length: {len(video_download_response.content)} bytes")
            logger.info("")
            
            if video_download_response.status_code != 200:
                logger.error(f"[ERROR] Failed to download video: HTTP {video_download_response.status_code}")
                raise Exception(f"Failed to download video: {video_download_response.status_code}")
            
            # Save video file
            safe_name = product_name.replace(' ', '_').replace('/', '_')[:30]
            video_filename = f"{product_id}_{safe_name}_{int(time.time())}.mp4"
            video_path = f"/app/videos/{video_filename}"
            
            logger.info("[FILE] Preparing to save video file...")
            logger.info(f"  Filename: {video_filename}")
            logger.info(f"  Full path: {video_path}")
            logger.info(f"  Content size: {len(video_download_response.content)} bytes")
            logger.info("")
            
            os.makedirs('/app/videos', exist_ok=True)
            logger.info("[FILE] Directory '/app/videos' ensured to exist")
            
            logger.info("[FILE] Writing video content to disk...")
            file_write_start = time.time()
            with open(video_path, 'wb') as f:
                f.write(video_download_response.content)
            file_write_duration = time.time() - file_write_start
            
            # Verify file was written
            if os.path.exists(video_path):
                actual_size = os.path.getsize(video_path)
                logger.info(f"[OK] Video saved successfully")
                logger.info(f"[OK] File path: {video_path}")
                logger.info(f"[OK] File size: {actual_size} bytes ({actual_size / (1024*1024):.2f} MB)")
                logger.info(f"[OK] Write time: {file_write_duration:.2f} seconds")
                logger.info(f"[OK] Write speed: {(actual_size / (1024*1024)) / file_write_duration:.2f} MB/s")
            else:
                logger.error(f"[ERROR] File not found after write: {video_path}")
                raise Exception("Video file was not saved successfully")
            logger.info("")
            
        else:
            # ============================================
            # SIMULATED CANVA EXECUTION (NO API KEY)
            # ============================================
            
            
            logger.info("[CANVA - SIMULATED] Step 1: Creating design from template...")
            logger.info(f"  Template ID: {canva_template_id}")
            logger.info(f"  Product: {product_name}")
            time.sleep(0.1)
            
            design_id = f"simulated-design-{product_id}"
            logger.info(f"[OK - SIMULATED] Design created")
            logger.info(f"[OK - SIMULATED] Design ID: {design_id}")
            logger.info("")
            
            logger.info("[CANVA - SIMULATED] Step 2: Starting video export...")
            time.sleep(0.1)
            
            export_id = f"simulated-export-{product_id}"
            logger.info(f"[OK - SIMULATED] Export started")
            logger.info(f"[OK - SIMULATED] Export ID: {export_id}")
            logger.info("")
            
            logger.info("[CANVA - SIMULATED] Step 3: Waiting for video export...")
            logger.info("  Export status: processing (simulated)")
            time.sleep(0.2)
            logger.info("  Export status: completed (simulated)")
            logger.info(f"[OK - SIMULATED] Video export completed")
            logger.info("")
            
            logger.info("[CANVA - SIMULATED] Step 4: Downloading video file...")
            time.sleep(0.1)
            
            # Create simulated video file
            safe_name = product_name.replace(' ', '_').replace('/', '_')[:30]
            video_filename = f"{product_id}_{safe_name}_{int(time.time())}.mp4"
            video_path = f"/app/videos/{video_filename}"
            
            os.makedirs('/app/videos', exist_ok=True)
            
            # Create placeholder video file
            with open(video_path, 'wb') as f:
                f.write(b'simulated_video_content_placeholder')
            
            logger.info(f"[OK - SIMULATED] Video file created")
            logger.info(f"[OK - SIMULATED] Saved to: {video_path}")
            logger.info("")
            logger.info("[NOTE] This is a SIMULATED video creation")
            logger.info("[NOTE] Customer needs OAuth tokens to use real Canva API")
            logger.info("")
        
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 7: VIDEO CREATED - GET FILENAME
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 7: VIDEO FILE CREATED AND READY")
        logger.info("="*80)
        
        video_size = os.path.getsize(video_path)
        video_size_mb = video_size / (1024 * 1024)
        
        logger.info("[OK] Video File Details:")
        logger.info(f"  Filename: {video_filename}")
        logger.info(f"  Full Path: {video_path}")
        logger.info(f"  File Size: {video_size_mb:.2f} MB ({video_size} bytes)")
        logger.info(f"  Format: MP4")
        logger.info(f"  Created At: {datetime.now(timezone.utc).isoformat()}")
        logger.info(f"  Canva Design ID: {design_id}")
        logger.info(f"  Canva Export ID: {export_id}")
        logger.info(f"  Canva Mode: {'REAL API' if use_real_canva else 'SIMULATED'}")
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 8: ADD VIDEO INFO TO MONGODB
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 8: UPDATE MONGODB WITH VIDEO FILE INFO")
        logger.info("="*80)
        
        update_query = {"_id": ObjectId(product_id)}
        update_doc = {
            "$set": {
                "custom_fields.video_filename": video_filename,
                "custom_fields.video_path": video_path,
                "custom_fields.video_size_mb": video_size_mb,
                "custom_fields.video_created_at": datetime.now(timezone.utc),
                "custom_fields.canva_design_id": design_id,
                "custom_fields.canva_export_id": export_id,
                "custom_fields.canva_mode": "real_api" if use_real_canva else "simulated"
            }
        }
        
        logger.info("MongoDB Update Query:")
        logger.info(f"  Collection: product")
        logger.info(f"  Filter: {json.dumps(update_query, indent=2, default=str)}")
        logger.info(f"  Update: {json.dumps(update_doc, indent=2, default=str)}")
        logger.info("")
        
        result = product_collection.update_one(update_query, update_doc)
        
        if result.modified_count > 0:
            logger.info("[OK] Video file info saved to MongoDB")
        else:
            logger.warning("[WARNING] Video info not saved")
        
        logger.info("="*80)
        logger.info("")
        
        
        # ========================================
        # STEP 9: YOUTUBE UPLOAD (PRODUCTION MODE)
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 9: YOUTUBE UPLOAD PROCESS (PRODUCTION MODE)")
        logger.info("="*80)
        logger.info(f"  Video File: {video_filename}")
        logger.info(f"  File Size: {video_size_mb:.2f} MB")
        logger.info(f"  Product: {product_name}")
        logger.info("")
        
        # Prepare YouTube metadata
        youtube_title = product_name[:100]  # YouTube max title length is 100
        youtube_description = product.get("custom_fields", {}).get("youtube_description", description)
        youtube_tags = [product_name, vendor_code, "product", "video"]
        
        logger.info("[UPLOAD] Uploading video to YouTube...")
        logger.info(f"  Title: {youtube_title}")
        logger.info(f"  Tags: {youtube_tags}")
        logger.info("")
        
        try:
            # Call YouTube upload function
            success, response = upload_video(
                video_file=video_path,
                title=youtube_title,
                description=youtube_description[:5000],  # YouTube max description is 5000 chars
                tags=youtube_tags,
                category_id="22",  # People & Blogs category
                customer_id=customer_id
            )
            
            if success:
                video_id = response.get("id")
                youtube_link = f"https://www.youtube.com/watch?v={video_id}"
                youtube_embed_url = f"https://www.youtube.com/embed/{video_id}"
                
                logger.info("[OK] Video uploaded successfully to YouTube!")
                logger.info(f"  Video ID: {video_id}")
                logger.info(f"  YouTube URL: {youtube_link}")
                logger.info(f"  Embed URL: {youtube_embed_url}")
                
                # Log rate limit info
                rate_info = response.get("rate_limit_info", {})
                logger.info(f"  Uploads remaining today: {rate_info.get('uploads_remaining', 'N/A')}")
            else:
                error_msg = response.get("error", "Unknown error")
                logger.error(f"[ERROR] YouTube upload failed: {error_msg}")
                
                # Check if it's a rate limit error
                if "Daily upload limit reached" in str(error_msg):
                    logger.error("[ERROR] Daily upload limit reached")
                    logger.error(f"  Uploads today: {response.get('uploads_today', 'N/A')}")
                    logger.error(f"  Limit: {response.get('max_daily_limit', 'N/A')}")
                    
                    # Mark product with failed upload
                    product_collection.update_one(
                        {"_id": ObjectId(product_id)},
                        {"$set": {
                            "custom_fields.video_status": "upload_failed",
                            "custom_fields.upload_error": error_msg,
                            "custom_fields.is_queued": False
                        }}
                    )
                    return False
                
                # Other upload errors
                product_collection.update_one(
                    {"_id": ObjectId(product_id)},
                    {"$set": {
                        "custom_fields.video_status": "upload_failed",
                        "custom_fields.upload_error": error_msg,
                        "custom_fields.is_queued": False
                    }}
                )
                return False
                
        except Exception as e:
            logger.error(f"[ERROR] YouTube upload exception: {e}")
            logger.error(f"[ERROR] Traceback: {traceback.format_exc()}")
            
            product_collection.update_one(
                {"_id": ObjectId(product_id)},
                {"$set": {
                    "custom_fields.video_status": "upload_failed",
                    "custom_fields.upload_error": str(e),
                    "custom_fields.is_queued": False
                }}
            )
            return False
        
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 10: FINAL PRODUCT STATUS UPDATE
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 10: FINAL PRODUCT STATUS UPDATE")
        logger.info("="*80)
        logger.info(f"  Updating product: {product_id}")
        logger.info(f"  Setting status: uploaded")
        logger.info(f"  YouTube link: {youtube_link}")
        logger.info("")
        
        update_query = {"_id": ObjectId(product_id)}
        update_doc = {
            "$set": {
                "custom_fields.video_status": "uploaded",
                "custom_fields.youtube_link": youtube_link,
                "custom_fields.youtube_video_url": youtube_link,
                "custom_fields.youtube_embed_url": youtube_embed_url,
                "custom_fields.uploaded_at": datetime.now(timezone.utc),
                "custom_fields.is_uploaded": True,
                "custom_fields.is_queued": False,
                "custom_fields.video_processed_at": datetime.now(timezone.utc)
            }
        }
        
        logger.info("MongoDB Update Operation:")
        logger.info(f"  Database: {db.name}")
        logger.info(f"  Collection: product")
        logger.info(f"  Filter: {json.dumps(update_query, indent=2, default=str)}")
        logger.info("")
        logger.info("  Update Document:")
        logger.info(f"    video_status: 'uploaded'")
        logger.info(f"    youtube_link: {youtube_link}")
        logger.info(f"    youtube_video_url: {youtube_link}")
        logger.info(f"    youtube_embed_url: {youtube_embed_url}")
        logger.info(f"    uploaded_at: {datetime.now(timezone.utc).isoformat()}")
        logger.info(f"    is_uploaded: true")
        logger.info(f"    is_queued: false")
        logger.info(f"    video_processed_at: {datetime.now(timezone.utc).isoformat()}")
        logger.info("")
        
        logger.info("[MONGODB] Executing update operation...")
        mongo_start = time.time()
        result = product_collection.update_one(update_query, update_doc)
        mongo_duration = time.time() - mongo_start
        
        logger.info(f"[MONGODB] Update completed in {mongo_duration:.3f} seconds")
        logger.info(f"[MONGODB] Matched: {result.matched_count} document(s)")
        logger.info(f"[MONGODB] Modified: {result.modified_count} document(s)")
        logger.info("")
        
        if result.modified_count > 0:
            logger.info("[OK] Product Status Updated Successfully:")
            logger.info(f"  - video_status: uploaded")
            logger.info(f"  - youtube_link: {youtube_link}")
            logger.info(f"  - is_queued: false")
            logger.info(f"  - is_uploaded: true")
        else:
            logger.warning("[WARNING] Status not updated (matched={}, modified={})".format(
                result.matched_count, result.modified_count))
        
        logger.info("="*80)
        logger.info("")
        
        # ========================================
        # STEP 11: LOOP END
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 11: VIDEO CREATION LOOP COMPLETED")
        logger.info("="*80)
        logger.info(f"  Product ID: {product_id}")
        logger.info(f"  Product Name: {product_name}")
        logger.info(f"  Status: SUCCESS")
        logger.info(f"  Video File: {video_filename}")
        logger.info(f"  Canva Design: {design_id}")
        logger.info(f"  Processing Time: {datetime.now(timezone.utc).isoformat()}")
        logger.info("="*80)
        logger.info("")
        
        elapsed_time = time.time() - start_time
        logger.info("")
        logger.info("*"*80)
        logger.info("VIDEO CREATION PIPELINE - COMPLETED SUCCESSFULLY")
        logger.info("*"*80)
        logger.info(f"Product ID: {product_id}")
        logger.info(f"Product Name: {product_name}")
        logger.info(f"Completed at: {datetime.now(timezone.utc).isoformat()}")
        logger.info(f"Total processing time: {elapsed_time:.2f} seconds")
        logger.info(f"Video file: {video_filename}")
        logger.info(f"Video size: {video_size_mb:.2f} MB")
        logger.info(f"YouTube URL: {youtube_link}")
        logger.info(f"Canva Design ID: {design_id}")
        logger.info(f"Status: SUCCESS")
        logger.info("*"*80)
        logger.info("")
        
        return True
        
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error("")
        logger.error("*"*80)
        logger.error("VIDEO CREATION PIPELINE - FAILED")
        logger.error("*"*80)
        logger.error(f"Product ID: {product_id}")
        logger.error(f"Failed at: {datetime.now(timezone.utc).isoformat()}")
        logger.error(f"Total processing time: {elapsed_time:.2f} seconds")
        logger.error(f"Error: {e}")
        logger.error("")
        logger.error("="*80)
        logger.error(f"[ERROR] PROCESSING PRODUCT FAILED: {product_id}")
        logger.error("="*80)
        logger.error(f"Error Type: {type(e).__name__}")
        logger.error(f"Error Message: {e}")
        logger.error(f"Full Traceback:")
        logger.error(traceback.format_exc())
        logger.error("="*80)
        logger.error("*"*80)
        logger.error("")
        
        # Update product status to failed
        try:
            product_collection.update_one(
                {"_id": ObjectId(product_id)},
                {
                    "$set": {
                        "custom_fields.video_status": "failed",
                        "custom_fields.video_error": str(e),
                        "custom_fields.is_queued": False,
                        "custom_fields.failed_at": datetime.now(timezone.utc)
                    },
                    "$inc": {"custom_fields.video_retry_count": 1}
                }
            )
        except Exception as update_error:
            logger.error(f"Failed to update product status to failed: {update_error}")
        
        return False


def handle_message(message_value):
    """
    Process a single Kafka message
    
    NOTE: NO SKIP LOGIC - Always processes every message
    """
    message_data = None

    try:
        message_data = json.loads(message_value)
        
        # ========================================
        # STEP 1: MESSAGE RECEIVED - SHOW CONTENT
        # ========================================
        logger.info("")
        logger.info("="*80)
        logger.info("STEP 1: KAFKA MESSAGE RECEIVED")
        logger.info("="*80)
        logger.info(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
        logger.info("")
        logger.info("Message Content (Structured):")
        logger.info("-"*80)
        logger.info(f"  customer_id:      {message_data.get('customer_id', 'N/A')}")
        logger.info(f"  user_id:          {message_data.get('user_id', 'N/A')}")
        logger.info(f"  source:           {message_data.get('source', 'N/A')}")
        logger.info(f"  product_id:       {message_data.get('product_id', 'N/A')}")
        logger.info(f"  action:           {message_data.get('action', 'N/A')}")
        logger.info(f"  timestamp:        {message_data.get('timestamp', 'N/A')}")
        logger.info(f"  role:             {message_data.get('role', 'N/A')}")
        logger.info(f"  merchant_id:      {message_data.get('merchant_id', 'N/A')}")
        logger.info(f"  application_id:   {message_data.get('application_id', 'N/A')}")
        logger.info(f"  version:          {message_data.get('version', 'N/A')}")
        logger.info("-"*80)
        logger.info("")
        logger.info("Raw JSON:")
        logger.info(json.dumps(message_data, indent=2, sort_keys=True))
        logger.info("="*80)
        logger.info("")

        # Convert product_id (singular) to product_ids (plural) for compatibility
        if 'product_id' in message_data and 'product_ids' not in message_data:
            product_id = message_data['product_id']
            message_data['product_ids'] = [product_id]
            logger.info(f"[OK] Converted product_id '{product_id}' to product_ids array")
            logger.info("")
        elif 'product_ids' not in message_data and 'product_id' not in message_data:
            raise ValueError("Message must contain either 'product_id' or 'product_ids'")

        # Process each product in the message
        all_success = True
        limit_reached = False
        
        for product_id in message_data['product_ids']:
            logger.info("")
            logger.info("#"*80)
            logger.info(f">>> PROCESSING PRODUCT: {product_id} <<<")
            logger.info("#"*80)
            logger.info("")
            
            # Route based on action
            action = message_data.get('action', 'create_video')
            logger.info(f"[ROUTING] Action: '{action}'")
            
            if action == 'improve_description':
                # DESCRIPTION IMPROVEMENT PIPELINE
                logger.info("[PIPELINE] Using DESCRIPTION IMPROVEMENT with OpenAI")
                success = process_description_improvement(product_id, message_data)
            else:
                # VIDEO CREATION PIPELINE
                logger.info("[PIPELINE] Using VIDEO CREATION with Canva")
                success = process_single_product_video(product_id, message_data)
            
            # Check if daily limit was reached
            if success == "LIMIT_REACHED":
                logger.warning(f"[LIMIT] Product {product_id} - Daily limit reached")
                limit_reached = True
                all_success = False
                break  # Stop processing remaining products
            elif not success:
                all_success = False
                logger.error(f"[ERROR] Product {product_id} failed to process")
            else:
                logger.info(f"[SUCCESS] Product {product_id} processed successfully")
        
        # Return special status if limit was reached
        if limit_reached:
            return "LIMIT_REACHED", {"status": "limit_reached", "message": "Daily upload limit reached"}
        
        return all_success, {"status": "success" if all_success else "partial"}

    except Exception as e:
        logger.error("")
        logger.error("="*80)
        logger.error(f"[ERROR] FAILED TO PROCESS MESSAGE")
        logger.error("="*80)
        logger.error(f"Error: {e}")
        logger.error(traceback.format_exc())
        logger.error("="*80)
        logger.error("")

        return False, {"error": str(e)}


def start_kafka_consumer():
    """Start Kafka consumer with proper offset management"""
    
    logger.info("")
    logger.info("="*80)
    logger.info("KAFKA CONSUMER STARTING")
    logger.info("="*80)
    
    # Validate Canva configuration first
    if not validate_canva_config():
        logger.error("[FATAL] Canva configuration invalid. Cannot start consumer.")
        logger.error("[FATAL] Please set CANVA_CLIENT_ID and CANVA_CLIENT_SECRET in .env file")
        return
    
    kafka_servers = ['fi3-honkio-db31.fi3.trivore.fi:9092']
    topics = ['ai_video_topic', 'ai_description_topic']  # Both topics!
    consumer_group = 'unified-ai-consumer-group'  # Handles both video and description
    
    logger.info(f"Configuration:")
    logger.info(f"  - Kafka Servers: {kafka_servers}")
    logger.info(f"  - Topics: {topics}")
    logger.info(f"  - Consumer Group: {consumer_group}")
    logger.info(f"  - Mode: UNIFIED (Video + Description)")
    logger.info(f"  - YouTube Upload: ENABLED (Production Mode)")
    logger.info(f"  - Canva API: Uses customer tokens dynamically (auto-refresh)")
    logger.info(f"  - Skip Logic: DISABLED (always processes)")
    logger.info(f"  - Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*80)
    logger.info("")
    
    consumer = None
    message_count = 0
    processed_count = 0
    failed_count = 0

    try:
        logger.info("[MONGO] Checking MongoDB connection...")
        try:
            db.command('ping')
            logger.info("[OK] MongoDB connection OK")
        except Exception as e:
            logger.warning(f"[WARNING] MongoDB connection warning: {e}")

        logger.info("[KAFKA] Connecting to Kafka brokers...")
        logger.info("")
        logger.info("Kafka Configuration:")
        logger.info(f"  - Bootstrap servers: {kafka_servers}")
        logger.info(f"  - Topics: {topics}")
        logger.info(f"  - Consumer group: {consumer_group}")
        logger.info(f"  - Auto offset reset: earliest")
        logger.info(f"  - Auto commit: False (manual commit after each message)")
        logger.info(f"  - Max poll interval: 600000ms (10 minutes)")
        logger.info(f"  - Max poll records: 10")
        logger.info(f"  - Session timeout: 60000ms (1 minute)")
        logger.info(f"  - Heartbeat interval: 3000ms (3 seconds)")
        logger.info("")
        
        logger.info("[KAFKA] Initializing consumer...")
        consumer_init_start = time.time()
        
        consumer = KafkaConsumer(
            *topics,  # Unpack the topics list: ['ai_video_topic', 'ai_description_topic']
            bootstrap_servers=kafka_servers,
            auto_offset_reset='earliest',
            enable_auto_commit=False,
            group_id=consumer_group,
            max_poll_interval_ms=600000,
            max_poll_records=10,
            session_timeout_ms=60000,
            heartbeat_interval_ms=3000,
            # consumer_timeout_ms removed - will poll forever
            value_deserializer=lambda m: m.decode('utf-8')
        )

        consumer_init_duration = time.time() - consumer_init_start
        logger.info(f"[OK] Consumer initialized in {consumer_init_duration:.2f} seconds")
        logger.info("[OK] Connected to Kafka successfully!")
        logger.info("")
        
        # Log assigned partitions
        logger.info("[KAFKA] Checking partition assignments...")
        assigned_partitions = consumer.assignment()
        if assigned_partitions:
            logger.info(f"[OK] Assigned to {len(assigned_partitions)} partition(s):")
            for partition in assigned_partitions:
                logger.info(f"  - Topic: {partition.topic}, Partition: {partition.partition}")
        else:
            logger.info("[INFO] No partitions assigned yet (will be assigned on first poll)")
        logger.info("")
        
        logger.info("[LISTEN] Listening for messages continuously...")
        logger.info("[LISTEN] Press Ctrl+C to stop")
        logger.info("="*80)
        logger.info("")

        # Process messages continuously (no limit)
        for message in consumer:
            message_count += 1
            logger.info(f"\n{'#'*80}")
            logger.info(f"KAFKA MESSAGE #{message_count} RECEIVED")
            logger.info(f"   Topic: {message.topic}")
            logger.info(f"   Partition: {message.partition} | Offset: {message.offset}")
            logger.info(f"   Timestamp: {datetime.fromtimestamp(message.timestamp/1000)}")
            logger.info(f"   Message size: {len(message.value)} bytes")
            logger.info(f"{'#'*80}\n")
            
            # Show statistics every 10 messages
            if message_count % 10 == 0:
                success_rate = (processed_count / message_count * 100) if message_count > 0 else 0
                logger.info("")
                logger.info("@"*80)
                logger.info(f"PROCESSING STATISTICS (Message #{message_count})")
                logger.info("@"*80)
                logger.info(f"  Total messages received: {message_count}")
                logger.info(f"  Successfully processed: {processed_count}")
                logger.info(f"  Failed: {failed_count}")
                logger.info(f"  Success rate: {success_rate:.1f}%")
                logger.info(f"  Current time: {datetime.now(timezone.utc).isoformat()}")
                logger.info("@"*80)
                logger.info("")

            message_value = message.value
            should_commit = False

            try:
                # ALWAYS PROCESS - No skip logic
                status, result = handle_message(message_value)

                # Check if daily limit was reached
                if status == "LIMIT_REACHED":
                    logger.warning("")
                    logger.warning("="*80)
                    logger.warning("DAILY LIMIT REACHED - MESSAGE NOT COMMITTED")
                    logger.warning("="*80)
                    logger.warning(f"  Message will remain in Kafka queue")
                    logger.warning(f"  Offset: partition={message.partition}, offset={message.offset}")
                    logger.warning(f"  Will retry when limit resets (next day)")
                    logger.warning("="*80)
                    logger.warning("")
                    should_commit = False  # DO NOT COMMIT - keep message in queue
                    # Sleep for 5 minutes before checking again
                    logger.info("[SLEEP] Waiting 5 minutes before checking limit again...")
                    time.sleep(300)  # 5 minutes
                elif status:
                    logger.info("[SUCCESS] Message processed successfully")
                    processed_count += 1
                    should_commit = True
                else:
                    logger.error(f"[ERROR] Message processing failed: {result}")
                    failed_count += 1
                    should_commit = True  # Commit failed messages to avoid blocking queue

            except Exception as e:
                logger.error(f"[ERROR] Error processing message: {e}")
                logger.error(traceback.format_exc())
                failed_count += 1
                should_commit = True

            finally:
                if should_commit:
                    # COMMIT IMMEDIATELY after each message
                    try:
                        logger.info("[COMMIT] Preparing to commit offset...")
                        logger.info(f"[COMMIT]   Topic: {message.topic}")
                        logger.info(f"[COMMIT]   Partition: {message.partition}")
                        logger.info(f"[COMMIT]   Offset: {message.offset}")
                        commit_start = time.time()
                        consumer.commit()
                        commit_duration = time.time() - commit_start
                        logger.info(f"[COMMIT] Offset committed successfully in {commit_duration:.3f}s")
                        logger.info(f"[COMMIT]   Partition={message.partition}, Offset={message.offset}")
                    except Exception as commit_error:
                        logger.error(f"[ERROR] Failed to commit offset: {commit_error}")
                        logger.error(f"[ERROR] This message may be reprocessed on restart")
                else:
                    logger.info("[SKIP COMMIT] Offset NOT committed (message will be retried)")
                    logger.info(f"[SKIP COMMIT]   Reason: Daily limit reached or explicit skip")
                    logger.info(f"[SKIP COMMIT]   Topic: {message.topic}, Partition: {message.partition}, Offset: {message.offset}")

                logger.info(f"{'='*80}\n")
        
        # This point should never be reached in normal operation
        # (consumer runs forever unless exception occurs)
        logger.info("")
        logger.info("="*80)
        logger.info("CONSUMER LOOP EXITED")
        logger.info("="*80)
        logger.info(f"  Total processed: {message_count}")
        logger.info(f"  [OK] Successful: {processed_count}")
        logger.info(f"  [ERROR] Failed: {failed_count}")
        logger.info("="*80)
        logger.info("")

    except Exception as e:
        logger.error(f"[ERROR] KAFKA ERROR: {e}")
        logger.error(traceback.format_exc())

    finally:
        if consumer:
            try:
                consumer.close()
                logger.info("[OK] Consumer closed")
            except Exception as e:
                logger.error(f"Error closing consumer: {e}")
        
        # Close Kafka producer
        global _kafka_producer
        if _kafka_producer:
            try:
                _kafka_producer.flush()  # Ensure all messages are sent
                _kafka_producer.close()
                logger.info("[OK] Producer closed")
            except Exception as e:
                logger.error(f"Error closing producer: {e}")

        logger.info("")
        logger.info("="*80)
        logger.info("KAFKA CONSUMER STOPPED")
        logger.info(f"   Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("="*80)
        logger.info("")


if __name__ == '__main__':
    start_kafka_consumer()