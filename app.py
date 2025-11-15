# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/app.py
# Complete Flask application with Kafka consumer in background

from flask import Flask, request, jsonify
from flask_cors import CORS
from logger_config import logger
from db import db
import threading
import time
import json

# Import blueprints
from views import api_bp

# Create Flask app
app = Flask(__name__)

# Enable CORS for Flutter app
# CORS(app, resources={
#     r"/*": {
#         "origins": [
#             "*",
#             "http://localhost:*",
#             "http://admin.honkio.com",
#             "https://admin.honkio.com"
#         ],
#         "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
#         "allow_headers": ["Content-Type", "Authorization"]
#     }
# })
CORS(app,
     resources={
         r"/*": {
             "origins": [
                 "http://localhost:3000",
                 "http://127.0.0.1:8080",
                 "http://localhost:51477",
                 "http://localhost:5173",
                 "http://localhost:8000",
                 r"http://localhost:*",
                 "http://localhost:63893",
                 "http://admin.honkio.com",
                 "https://admin.honkio.com"
             ],
             "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
             "allow_headers": ["Content-Type", "Authorization"],
             "supports_credentials": True
         }
     })

# Register blueprints
app.register_blueprint(api_bp, url_prefix='/')


# ============================================
# ROOT ENDPOINT
# ============================================

@app.route('/', methods=['GET'])
def root():
    """Root endpoint - API info"""
    from views import SKIP_YOUTUBE_UPLOAD
    
    return {
        "service": "ai-video-microservice",
        "version": "2.0",
        "mode": "dry_run" if SKIP_YOUTUBE_UPLOAD else "production",
        "status": "running",
        "kafka_consumer": "running in background",
        "endpoints": {
            "health": "/health",
            "config": "/config"
        }
    }, 200


# ============================================
# NOTE: Token validation removed
# This microservice only processes Kafka messages
# Token validation should be done by the main Honkio API
# ============================================


# ============================================
# ERROR HANDLERS
# ============================================

@app.errorhandler(404)
def not_found(error):
    return {
        "status": "error",
        "error": "Endpoint not found",
        "message": str(error)
    }, 404


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return {
        "status": "error",
        "error": "Internal server error",
        "message": str(error)
    }, 500


# ============================================
# KAFKA CONSUMER BACKGROUND THREAD
# ============================================

def run_kafka_consumer_loop():
    """Run Kafka consumer in a loop with auto-restart"""
    from kafka_consumer import start_kafka_consumer
    
    logger.info("")
    logger.info("="*80)
    logger.info("[KAFKA THREAD] CONSUMER THREAD STARTED")
    logger.info("="*80)
    logger.info("")
    
    consecutive_errors = 0
    max_consecutive_errors = 5
    
    while True:
        try:
            logger.info("[KAFKA THREAD] Starting consumer cycle...")
            start_kafka_consumer()
            
            # Reset error counter on successful run
            consecutive_errors = 0
            
            # Wait 60 seconds before next check
            logger.info("[KAFKA THREAD] Waiting 60 seconds before next check...")
            time.sleep(60)
            
        except KeyboardInterrupt:
            logger.info("[KAFKA THREAD] Stopped by user (Ctrl+C)")
            break
            
        except Exception as e:
            consecutive_errors += 1
            logger.error(f"[KAFKA THREAD] Error (#{consecutive_errors}): {e}")
            
            if consecutive_errors >= max_consecutive_errors:
                logger.error(f"[KAFKA THREAD] Too many consecutive errors ({consecutive_errors})")
                logger.error("[KAFKA THREAD] Waiting 5 minutes before retry...")
                time.sleep(300)  # Wait 5 minutes
                consecutive_errors = 0  # Reset counter
            else:
                logger.info(f"[KAFKA THREAD] Waiting 30 seconds before retry...")
                time.sleep(30)
    
    logger.info("[KAFKA THREAD] Thread stopped")


# ============================================
# STARTUP
# ============================================

def startup_log():
    """Log startup information"""
    from views import SKIP_YOUTUBE_UPLOAD, ALWAYS_REGENERATE_VIDEOS
    
    logger.info("")
    logger.info("="*80)
    logger.info("AI VIDEO MICROSERVICE - STARTING")
    logger.info("="*80)
    logger.info("Version: 2.0")
    logger.info("Port: 5026")
    logger.info("="*80)
    logger.info("")
    
    # Configuration
    logger.info("CONFIGURATION:")
    logger.info("-"*80)
    
    if SKIP_YOUTUBE_UPLOAD:
        logger.info("DRY RUN MODE ENABLED")
        logger.info("  - Videos will be created (or simulated)")
        logger.info("  - YouTube upload will be SKIPPED")
        logger.info("  - Kafka messages will be marked as consumed")
        logger.info("  - Database will be updated with dry_run status")
    else:
        logger.info("PRODUCTION MODE")
        logger.info("  - Videos WILL be uploaded to YouTube!")
    
    logger.info("")
    logger.info(f"Settings:")
    logger.info(f"  - Always regenerate videos: {ALWAYS_REGENERATE_VIDEOS}")
    logger.info(f"  - Skip YouTube upload: {SKIP_YOUTUBE_UPLOAD}")
    logger.info("")
    logger.info("-"*80)
    logger.info("")
    
    # Test MongoDB
    try:
        db.command('ping')
        logger.info("[OK] MongoDB connection successful")
    except Exception as e:
        logger.error(f"[ERROR] MongoDB connection failed: {e}")
    
    logger.info("")
    logger.info("NOTE: Token validation endpoint has been removed.")
    logger.info("This microservice only processes Kafka messages.")
    logger.info("Token validation should be done by the main Honkio API.")
    logger.info("")


if __name__ == '__main__':
    # Startup log
    startup_log()
    
    # Start Kafka consumer in background thread
    kafka_thread = threading.Thread(
        target=run_kafka_consumer_loop,
        daemon=True,
        name="KafkaConsumerThread"
    )
    kafka_thread.start()
    
    logger.info("="*80)
    logger.info("[OK] Kafka consumer thread started")
    logger.info("="*80)
    logger.info("")
    
    logger.info("Starting Flask server...")
    logger.info("")
    
    app.run(
        host='0.0.0.0',
        port=5026,
        debug=False,
        threaded=True,
        use_reloader=False
    )