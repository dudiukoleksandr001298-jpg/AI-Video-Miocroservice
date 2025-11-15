# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/views_token_endpoints.py
# Add these endpoints to your views.py file for token monitoring

"""
INSTRUCTIONS:
Add these endpoints to your existing views.py file by copying the code below
into your api_bp blueprint.
"""

from flask import jsonify
from canva.canva_token_manager import (
    get_canva_token,
    force_token_refresh,
    get_token_manager_info
)
from logger_config import logger


# ============================================
# CANVA TOKEN MONITORING ENDPOINTS
# ============================================

@api_bp.route('/canva/token/status', methods=['GET'])
def canva_token_status():
    """
    Get current Canva token status
    
    Returns:
        JSON with token information and expiration status
    """
    try:
        info = get_token_manager_info()
        
        return jsonify({
            "status": "success",
            "token_status": info
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting token status: {e}")
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


@api_bp.route('/canva/token/refresh', methods=['POST'])
def canva_token_refresh():
    """
    Force refresh the Canva token
    
    Returns:
        JSON with refresh result
    """
    try:
        logger.info("[API] Manual token refresh requested")
        
        # Get status before refresh
        before = get_token_manager_info()
        
        # Force refresh
        success = force_token_refresh()
        
        if success:
            # Get status after refresh
            after = get_token_manager_info()
            
            return jsonify({
                "status": "success",
                "message": "Token refreshed successfully",
                "before": before,
                "after": after
            }), 200
        else:
            return jsonify({
                "status": "error",
                "message": "Failed to refresh token",
                "current_status": get_token_manager_info()
            }), 500
            
    except Exception as e:
        logger.error(f"Error refreshing token: {e}")
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


@api_bp.route('/canva/token/test', methods=['GET'])
def canva_token_test():
    """
    Test the Canva token by making an actual API call
    
    Returns:
        JSON with test result
    """
    try:
        from canva.canva_client import get_brand_templates
        
        logger.info("[API] Testing Canva token with API call")
        
        # Get current token status
        token_status = get_token_manager_info()
        
        # Try to get brand templates
        templates = get_brand_templates()
        
        if templates and 'items' in templates:
            template_count = len(templates['items'])
            hammer_templates = [
                t['title'] for t in templates['items'] 
                if t.get('title', '').startswith('hammer_')
            ]
            
            return jsonify({
                "status": "success",
                "message": "Token is valid and working",
                "token_status": token_status,
                "api_test": {
                    "total_templates": template_count,
                    "hammer_templates": hammer_templates
                }
            }), 200
        else:
            return jsonify({
                "status": "warning",
                "message": "API call succeeded but returned unexpected data",
                "token_status": token_status,
                "response": templates
            }), 200
            
    except Exception as e:
        logger.error(f"Error testing token: {e}")
        return jsonify({
            "status": "error",
            "message": "Token test failed",
            "error": str(e),
            "token_status": get_token_manager_info()
        }), 500


# ============================================
# ENHANCED HEALTH CHECK (OPTIONAL)
# Update your existing /health endpoint with this
# ============================================

@api_bp.route('/health', methods=['GET'])
def health_check_with_token():
    """
    Enhanced health check including Canva token status
    """
    try:
        from db import db
        
        # Test MongoDB
        db.command('ping')
        mongo_status = "healthy"
    except Exception as e:
        mongo_status = f"unhealthy: {str(e)}"
    
    # Get Canva token status
    try:
        token_info = get_token_manager_info()
        canva_status = {
            "healthy": not token_info['is_expired'],
            "details": token_info
        }
    except Exception as e:
        canva_status = {
            "healthy": False,
            "error": str(e)
        }
    
    # Overall health
    is_healthy = mongo_status == "healthy" and canva_status['healthy']
    
    return jsonify({
        "status": "healthy" if is_healthy else "degraded",
        "service": "ai-video-microservice",
        "version": "2.0",
        "components": {
            "mongodb": mongo_status,
            "canva_token": canva_status
        }
    }), 200 if is_healthy else 503


# ============================================
# USAGE EXAMPLE IN VIEWS.PY
# ============================================

"""
To add these endpoints to your views.py, add this import at the top:

    from canva.canva_token_manager import (
        get_canva_token,
        force_token_refresh,
        get_token_manager_info
    )

Then copy the endpoint functions above into your views.py file.

The endpoints will be available at:
- GET  http://localhost:5026/canva/token/status   - Get token status
- POST http://localhost:5026/canva/token/refresh  - Force refresh token
- GET  http://localhost:5026/canva/token/test     - Test token with API call
- GET  http://localhost:5026/health               - Enhanced health check
"""

# ============================================
# CURL EXAMPLES FOR TESTING
# ============================================

"""
# Check token status
curl http://localhost:5026/canva/token/status

# Force token refresh
curl -X POST http://localhost:5026/canva/token/refresh

# Test token with real API call
curl http://localhost:5026/canva/token/test

# Check overall health including token status
curl http://localhost:5026/health
"""
