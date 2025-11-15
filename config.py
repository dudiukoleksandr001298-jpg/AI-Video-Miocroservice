# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/config.py
# Configuration with Canva OAuth tokens

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration from environment variables"""
    
    # Server Configuration
    SERVER_PORT = int(os.getenv('SERVER_PORT', 5026))
    
    # MongoDB Configuration
    MONGO_URI = os.getenv('MONGO_URI')
    DATABASE_NAME = os.getenv('DATABASE_NAME', 'honkio_prod')
    
    # Secret Key
    SECRET_KEY = os.getenv('SECRETE_KEY', 'testsecretkey')
    
    # Test Mode
    TEST_MODE_SKIP_YOUTUBE = os.getenv('TEST_MODE_SKIP_YOUTUBE', 'false').lower() == 'true'
    
    # ==================== CANVA OAUTH CONFIGURATION ====================
    # Application-level Canva credentials (from .env)
    CANVA_CLIENT_ID = os.getenv('CANVA_CLIENT_ID')
    CANVA_CLIENT_SECRET = os.getenv('CANVA_CLIENT_SECRET')
    CANVA_BASE_URL = os.getenv('CANVA_BASE_URL', 'https://api.canva.com/rest/v1')
    CANVA_REDIRECT_URI = os.getenv('CANVA_REDIRECT_URI')
    CANVA_TEMPLATE_ID = os.getenv('CANVA_TEMPLATE_ID')
    CANVA_APP_ID = os.getenv('CANVA_APP_ID')
    CANVA_APP_ORIGIN = os.getenv('CANVA_APP_ORIGIN')
    CANVA_ENABLE_HMR = os.getenv('CANVA_ENABLE_HMR', 'FALSE').upper() == 'TRUE'
    
    # Canva OAuth Tokens (managed automatically by CanvaTokenManager)
    CANVA_ACCESS_TOKEN = os.getenv('CANVA_ACCESS_TOKEN')
    CANVA_REFRESH_TOKEN = os.getenv('CANVA_REFRESH_TOKEN')
    # ===================================================================
    
    # OpenAI Configuration
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
    
    # Google Configuration
    GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
    GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET')
    
    # Hammer API
    HAMMER_SCRAPE_URL = os.getenv('HAMMER_SCRAPE_URL', 'https://www.hammer.fi/backend/api/v1/products/')
    
    # Kafka brokers
    KAFKA_BOOTSTRAP_SERVERS = os.getenv(
        'KAFKA_BOOTSTRAP_SERVERS',
        'fi3-honkio-db31.fi3.trivore.fi:9092'
    ).split(',')
        
    # Topic names
    KAFKA_VIDEO_TOPIC = os.getenv('KAFKA_VIDEO_TOPIC', 'ai_video_topic')
    KAFKA_DESCRIPTION_TOPIC = os.getenv('KAFKA_DESCRIPTION_TOPIC', 'ai_description_topic')
        
    # Consumer group
    KAFKA_CONSUMER_GROUP = os.getenv('KAFKA_CONSUMER_GROUP', 'unified-ai-consumer-group')
        
    # Processing mode
    KAFKA_PROCESS_MODE = os.getenv('KAFKA_PROCESS_MODE', 'unified')  # 'unified' or 'separate'
    

    
    
    @classmethod
    def validate(cls):
        """Validate that required configuration is present"""
        required_vars = [
            'MONGO_URI',
            'CANVA_CLIENT_ID',
            'CANVA_CLIENT_SECRET',
            'CANVA_ACCESS_TOKEN',
            'CANVA_REFRESH_TOKEN',
        ]
        
        missing = []
        for var in required_vars:
            if not getattr(cls, var):
                missing.append(var)
        
        if missing:
            raise ValueError(f"Missing required configuration: {', '.join(missing)}")
        
        return True


# Validate configuration on import (optional - comment out if causing issues)
try:
    Config.validate()
except ValueError as e:
    print(f"[CONFIG WARNING] {e}")
