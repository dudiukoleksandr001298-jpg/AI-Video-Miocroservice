# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/canva/canva_token_manager.py
# Automatic Canva Token Management System

import datetime
import threading
import requests
from logger_config import logger
from config import Config


class CanvaTokenManager:
    """
    Manages Canva OAuth tokens with automatic refresh.
    Thread-safe singleton pattern for application-wide token management.
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(CanvaTokenManager, cls).__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self._initialized = True
        self._access_token = None
        self._refresh_token = None
        self._expires_at = None
        self._token_lock = threading.Lock()
        
        # Initialize from environment variables
        self._load_from_env()
        
        logger.info("[TOKEN MANAGER] Initialized")
        logger.info(f"[TOKEN MANAGER] Token expires at: {self._expires_at}")
    
    def _load_from_env(self):
        """Load initial tokens from environment variables"""
        self._access_token = Config.CANVA_ACCESS_TOKEN
        self._refresh_token = Config.CANVA_REFRESH_TOKEN
        
        # Assume token is valid for 4 hours from now if not specified
        # (Canva tokens typically last 4 hours)
        self._expires_at = datetime.datetime.now() + datetime.timedelta(hours=4)
        
        logger.info("[TOKEN MANAGER] Loaded tokens from environment")
    
    def _is_token_expired(self):
        """
        Check if token is expired or will expire soon (within 5 minutes).
        Returns True if token needs refresh.
        """
        if not self._expires_at:
            return True
        
        # Refresh 5 minutes before expiry to avoid edge cases
        buffer_time = datetime.timedelta(minutes=5)
        return datetime.datetime.now() >= (self._expires_at - buffer_time)
    
    def _refresh_access_token(self):
        """
        Refresh the Canva access token using the refresh token.
        Returns True if successful, False otherwise.
        """
        logger.info("[TOKEN MANAGER] Refreshing access token...")
        
        if not self._refresh_token:
            logger.error("[TOKEN MANAGER] No refresh token available")
            return False
        
        try:
            data = {
                "grant_type": "refresh_token",
                "client_id": Config.CANVA_CLIENT_ID,
                "client_secret": Config.CANVA_CLIENT_SECRET,
                "refresh_token": self._refresh_token,
            }
            
            token_url = f"{Config.CANVA_BASE_URL}/oauth/token"
            
            response = requests.post(
                token_url,
                data=data,
                headers={"Accept": "application/json"},
                timeout=30
            )
            
            logger.info(f"[TOKEN MANAGER] Refresh response status: {response.status_code}")
            
            if response.status_code == 200:
                token_data = response.json()
                
                # Update tokens
                self._access_token = token_data["access_token"]
                
                # Some OAuth providers return a new refresh token
                if "refresh_token" in token_data:
                    self._refresh_token = token_data["refresh_token"]
                    logger.info("[TOKEN MANAGER] New refresh token received")
                
                # Calculate expiration time
                expires_in = token_data.get("expires_in", 14400)  # Default 4 hours
                self._expires_at = datetime.datetime.now() + datetime.timedelta(seconds=expires_in)
                
                logger.info(f"[TOKEN MANAGER] Token refreshed successfully")
                logger.info(f"[TOKEN MANAGER] New token expires at: {self._expires_at}")
                
                return True
            else:
                logger.error(f"[TOKEN MANAGER] Failed to refresh token: {response.status_code}")
                logger.error(f"[TOKEN MANAGER] Response: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            logger.error(f"[TOKEN MANAGER] Network error during token refresh: {e}")
            return False
        except Exception as e:
            logger.error(f"[TOKEN MANAGER] Unexpected error during token refresh: {e}")
            return False
    
    def get_valid_token(self):
        """
        Get a valid access token, refreshing if necessary.
        This is thread-safe and the main method to use.
        
        Returns:
            str: Valid access token, or None if refresh failed
        """
        with self._token_lock:
            # Check if token needs refresh
            if self._is_token_expired():
                logger.info("[TOKEN MANAGER] Token expired or expiring soon, refreshing...")
                
                if not self._refresh_access_token():
                    logger.error("[TOKEN MANAGER] Failed to refresh token")
                    # Return current token anyway, might still work
                    return self._access_token
            
            return self._access_token
    
    def force_refresh(self):
        """
        Force a token refresh regardless of expiration status.
        Useful for handling 401 errors.
        
        Returns:
            bool: True if refresh successful, False otherwise
        """
        with self._token_lock:
            logger.info("[TOKEN MANAGER] Forcing token refresh...")
            return self._refresh_access_token()
    
    def get_token_info(self):
        """
        Get current token information for debugging.
        
        Returns:
            dict: Token information including expiration status
        """
        with self._token_lock:
            return {
                "has_access_token": bool(self._access_token),
                "has_refresh_token": bool(self._refresh_token),
                "expires_at": self._expires_at.isoformat() if self._expires_at else None,
                "is_expired": self._is_token_expired(),
                "time_until_expiry": str(self._expires_at - datetime.datetime.now()) if self._expires_at else None
            }


# Global singleton instance
_token_manager = CanvaTokenManager()


def get_canva_token():
    """
    Convenience function to get a valid Canva token.
    Use this in your code instead of accessing Config.CANVA_ACCESS_TOKEN directly.
    
    Returns:
        str: Valid Canva access token
    """
    return _token_manager.get_valid_token()


def force_token_refresh():
    """
    Force a token refresh (useful when receiving 401 errors).
    
    Returns:
        bool: True if refresh successful
    """
    return _token_manager.force_refresh()


def get_token_manager_info():
    """
    Get token manager information for debugging.
    
    Returns:
        dict: Token information
    """
    return _token_manager.get_token_info()
