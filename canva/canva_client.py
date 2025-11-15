# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/canva/canva_client.py
# Updated with automatic token refresh

import datetime
import json
import mimetypes
import time

import requests
from flask import jsonify

from config import Config
from db import db
from logger_config import logger

from utils.api_request import send_api_request
from utils.helper import string_to_base64
from bson import ObjectId

# Import token manager for automatic refresh
from canva.canva_token_manager import get_canva_token, force_token_refresh


BASE_URL = Config.CANVA_BASE_URL


def _make_canva_request(url, method="GET", headers=None, data=None, retry_on_401=True):
    """
    Wrapper for making Canva API requests with automatic token refresh on 401.
    
    Args:
        url: API endpoint URL
        method: HTTP method (GET, POST, etc.)
        headers: Request headers
        data: Request data/payload
        retry_on_401: Whether to retry with refreshed token on 401 error
    
    Returns:
        dict: API response
    """
    try:
        response = send_api_request(url, method=method, headers=headers, data=data)
        return response
    except Exception as e:
        # Check if it's a 401 authentication error
        error_str = str(e).lower()
        if '401' in error_str or 'unauthorized' in error_str:
            if retry_on_401:
                logger.warning("[CANVA CLIENT] Received 401 error, forcing token refresh...")
                if force_token_refresh():
                    logger.info("[CANVA CLIENT] Token refreshed, retrying request...")
                    # Get new token and update headers
                    new_token = get_canva_token()
                    if headers and 'Authorization' in headers:
                        headers['Authorization'] = f"Bearer {new_token}"
                    # Retry once with new token
                    return send_api_request(url, method=method, headers=headers, data=data)
                else:
                    logger.error("[CANVA CLIENT] Token refresh failed")
        raise


def create_canva_design(token: str = None) -> str:
    """
    Create a new Canva design and return its design ID.
    Token parameter is optional - will use auto-managed token if not provided.
    """
    if token is None:
        token = get_canva_token()
        logger.info("[CANVA CLIENT] Using auto-managed token")
    
    url = f"{BASE_URL}/designs"
    headers = {"Authorization": f"Bearer {token}"}
    data = {
        "design_type": {
            "type": "preset",
            "name": "doc"},
        "title": "Product Presentation",
        "theme": "professional"
    }

    response = _make_canva_request(url, method="POST", headers=headers, data=data)

    design_id = response.get('design', {}).get('id')
    if not design_id:
        return response
    return design_id


def get_asset_uploads(job_id: str, token: str = None):
    """Get asset upload status"""
    if token is None:
        token = get_canva_token()
    
    url = f"{BASE_URL}/asset-uploads/{job_id}"
    headers = {
        "Authorization": f"Bearer {token}",
    }
    response = _make_canva_request(url=url, method="GET", headers=headers)
    return response


def get_asset(asset_id: str, token: str = None):
    """Get asset details"""
    if token is None:
        token = get_canva_token()
    
    url = f"{BASE_URL}/assets/{asset_id}"
    headers = {
        "Authorization": f"Bearer {token}",
    }
    response = _make_canva_request(url=url, method="GET", headers=headers)
    return response


def get_brand_templates(token: str = None):
    """Get brand templates"""
    if token is None:
        token = get_canva_token()
        logger.info("[CANVA CLIENT] Using auto-managed token for brand templates")
    
    url = f"{BASE_URL}/brand-templates"
    headers = {
        "Authorization": f"Bearer {token}",
    }
    response = _make_canva_request(url=url, method="GET", headers=headers)
    return response


def get_design_autofill_job(job_id: str, token: str = None):
    """Get autofill job status"""
    if token is None:
        token = get_canva_token()
    
    url = f"{BASE_URL}/autofills/{job_id}"
    headers = {
        "Authorization": f"Bearer {token}",
    }
    response = _make_canva_request(url=url, method="GET", headers=headers)
    return response


def get_design_export_job(job_id: str, token: str = None):
    """Get export job status"""
    if token is None:
        token = get_canva_token()
    
    url = f"{BASE_URL}/exports/{job_id}"
    headers = {
        "Authorization": f"Bearer {token}"
    }

    response = _make_canva_request(url=url, method="GET", headers=headers)
    return response


def get_brand_templates_dataset(brand_template_id: str, token: str = None):
    """Get brand template dataset"""
    if token is None:
        token = get_canva_token()
    
    url = f"{BASE_URL}/brand-templates/{brand_template_id}/dataset"
    headers = {
        "Authorization": f"Bearer {token}",
    }
    response = _make_canva_request(url=url, method="GET", headers=headers)
    return response


def upload_image_to_canva(image_path: str, token: str = None, name: str = None) -> any:
    """
    Upload an image from the local 'media' folder to Canva and return its image ID.

    Args:
        image_path (str): Path to the image file in the 'media' folder.
        token (str): Authorization token for Canva API (optional, will use auto-managed token).
        name (str): Name of the image to be used in Canva.

    Returns:
        str: Image ID returned by Canva, or the error response if upload fails.
    """
    if token is None:
        token = get_canva_token()
        logger.info("[CANVA CLIENT] Using auto-managed token for image upload")

    url = f"{BASE_URL}/asset-uploads"
    image_name = string_to_base64(input_string=name)

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/octet-stream",
        "Asset-Upload-Metadata": json.dumps({"name_base64": image_name})
    }

    try:
        with open(image_path, "rb") as image_file:
            # Direct request here since we're uploading binary data
            res = requests.post(url, headers=headers, data=image_file)
            
            # Handle 401 error with token refresh
            if res.status_code == 401:
                logger.warning("[CANVA CLIENT] Image upload got 401, refreshing token...")
                if force_token_refresh():
                    token = get_canva_token()
                    headers["Authorization"] = f"Bearer {token}"
                    # Retry with new token
                    image_file.seek(0)  # Reset file pointer
                    res = requests.post(url, headers=headers, data=image_file)
            
            res = res.json()

        job_id = res.get('job', {}).get('id')
        if not job_id:
            logger.error("Failed to upload image to Canva.")
            return "Upload failed"

        max_retries = 10
        interval = 2

        for attempt in range(max_retries):
            asset = get_asset_uploads(token=token, job_id=job_id)
            status = asset.get('job', {}).get('status')
            logger.info(f"[IMAGE UPLOAD] Attempt {attempt + 1}: Status = {status}")

            if status == 'success':
                image_id = asset.get('job', {}).get('asset', {}).get('id')
                return image_id

            elif status == 'failed':
                logger.error("Image upload failed.")
                return "Upload failed"

            time.sleep(interval)

        logger.warning("Max retries reached. Image upload is still in progress.")

    except FileNotFoundError:
        logger.error(f"Image file not found: {image_path}")
        return {"code": "file_not_found", "message": f"Image file not found: {image_path}"}
    except Exception as e:
        logger.error(f"Error uploading image: {e}")
        return {"code": "upload_error", "message": str(e)}


def autofill_job(design_id: str, token: str = None, image_id: str = None,
                 video_title: str = None, design_data_sets: list = None,
                 product_details: dict = None):
    """
    Add a slide to the Canva design with the given image.
    """
    if token is None:
        token = get_canva_token()
        logger.info("[CANVA CLIENT] Using auto-managed token for autofill")
    
    url = f"{BASE_URL}/autofills"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    inner_data = {}
    for data_set in design_data_sets:
        if data_set.startswith('image'):
            inner_data.update({data_set: {
                "type": "image",
                "asset_id": image_id
            }})
        elif data_set == 'title':
            inner_data.update({data_set: {
                "type": "text",
                "text": product_details.get('title')
            }})
        elif data_set == 'text':
            inner_data.update({data_set: {
                "type": "text",
                "text": product_details.get('short_description')
            }})

    data = {
        "brand_template_id": f"{design_id}",
        "title": product_details.get('title'),
        "data": inner_data
    }

    response = _make_canva_request(url=url, method="POST", headers=headers, data=data)
    if not response:
        return "Failed to get the response from api."

    job_id = response.get('job', {}).get('id')
    if not job_id:
        logger.error("Failed to add slide with image.")
        return "Failed to add slide with image."

    max_retries = 10
    interval = 2

    for attempt in range(max_retries):
        asset = get_design_autofill_job(token=token, job_id=job_id)

        status = asset.get('job', {}).get('status')
        logger.info(f"[AUTOFILL] Attempt {attempt + 1}: Status = {status}")

        if status == 'success':
            design = asset.get('job', {}).get('result', {}).get('design')
            return design

        elif status == 'failed':
            logger.error("Failed to add image in slide.")
            return "Failed to add image in slide"

        time.sleep(interval)

    logger.warning("Max retries reached. Autofill job still in progress.")


def add_audio_to_design(design_id: str, audio_url: str, token: str = None):
    """
    Add audio to the Canva design.
    """
    if token is None:
        token = get_canva_token()
    
    url = f"{BASE_URL}/designs/{design_id}/audio"
    headers = {"Authorization": f"Bearer {token}"}
    data = {"source": audio_url}

    response = _make_canva_request(url, method="POST", headers=headers, data=data)
    if response.get("status") != "success":
        return response


def export_design_to_video(design_id: str, token: str = None) -> str:
    """
    Export the Canva design to a video format and return the export URL.
    """
    if token is None:
        token = get_canva_token()
        logger.info("[CANVA CLIENT] Using auto-managed token for export")
    
    url = f"{BASE_URL}/exports"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    data = {
        "design_id": design_id,
        "format": {
            "type": "mp4",
            "quality": "horizontal_1080p"
        }
    }

    response = _make_canva_request(url, method="POST", headers=headers, data=data)

    job_id = response.get('job', {}).get('id')
    if not job_id:
        logger.error("Failed to export video job.")
        return "Failed to export video job."

    interval = 3
    max_interval = 60
    attempt = 0

    while True:
        attempt += 1
        export = get_design_export_job(token=token, job_id=job_id)
        status = export.get('job', {}).get('status')

        logger.info(f"[EXPORT] Attempt {attempt}: Status = {status}")

        if status == 'success':
            design_url = export.get('job', {}).get('urls', [None])[0]
            if design_url:
                return design_url
            else:
                logger.error("Export job succeeded, but no URL found.")
                return "Export job succeeded, but no URL found."

        elif status == 'failed':
            logger.error("Failed to export video.")
            return "Failed to export video."

        time.sleep(interval)
        interval = min(interval * 2, max_interval)


def get_canva_refresh_token(merchant: dict):
    """
    Refresh the Canva access token for a merchant (merchant-specific tokens).
    This is separate from the application-level token management.
    """
    custom_fields = merchant.get('custom_fields', {})
    canva_refresh_token = custom_fields.get('canva_refresh_token')
    if not canva_refresh_token:
        logger.info("canva_refresh_token not found for merchant.")
        return False, "No refresh token found"

    data = {
        "grant_type": "refresh_token",
        "client_id": Config.CANVA_CLIENT_ID,
        "client_secret": Config.CANVA_CLIENT_SECRET,
        "refresh_token": canva_refresh_token,
    }
    canva_token_url = f"{Config.CANVA_BASE_URL}/oauth/token"

    response = requests.post(canva_token_url, data=data, headers={"Accept": "application/json"})
    logger.info(f'[MERCHANT TOKEN] Response status: {response.status_code}')
    
    if response.status_code == 200:
        token_data = response.json()
        new_access_token = token_data["access_token"]
        new_refresh_token = token_data.get("refresh_token", canva_refresh_token)
        expires_in = token_data.get("expires_in", 14400)
        expires_at = datetime.datetime.now() + datetime.timedelta(seconds=expires_in)

        db.merchant.update_one(
            {"_id": ObjectId(merchant["_id"])},
            {"$set": {
                "custom_fields.canva_api_key": new_access_token,
                "custom_fields.canva_refresh_token": new_refresh_token,
                "custom_fields.canva_expires_at": expires_at
            }}
        )

        logger.info(f"Merchant {merchant['_id']} token refreshed successfully.")
        return True, new_access_token
    else:
        logger.error(f"Failed to refresh token for merchant {merchant['_id']}: {response.text}")
        return False, f"Failed to refresh token: {response.text}"
