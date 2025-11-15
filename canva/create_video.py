# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/canva/create_video.py
# Updated to use automatic token management

import os
import random
from pathlib import Path

import requests

from canva.canva_client import upload_image_to_canva, get_brand_templates, get_brand_templates_dataset, autofill_job, \
    export_design_to_video
from canva.helper import add_audio_to_video_ffmpeg, download_canva_video
from canva.canva_token_manager import get_canva_token, get_token_manager_info
from logger_config import logger


def download_images_to_media(image_urls: list, media_folder: str = "media") -> list:
    """Download product images to local media folder"""
    Path(media_folder).mkdir(parents=True, exist_ok=True)
    image_paths = []

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/121.0.0.0 Safari/537.36",
        "Referer": "https://www.hammer.fi/"
    }

    for image_url in image_urls:
        try:
            file_name = image_url.split("/")[-1]
            file_path = os.path.join(media_folder, file_name)
            response = requests.get(image_url, headers=headers, stream=True)
            if response.status_code == 200:
                with open(file_path, "wb") as file:
                    for chunk in response.iter_content(1024):
                        file.write(chunk)
                image_paths.append(file_path)
                logger.info(f"[DOWNLOAD] Downloaded: {file_path}")
            else:
                logger.warning(f"[DOWNLOAD] Failed ({response.status_code}) to download image from {image_url}")
        except Exception as e:
            logger.error(f"[DOWNLOAD] Error downloading image from {image_url}: {e}")
    return image_paths


def create_video(token: str = None, product_details: dict = None, is_audio_dynamic: bool = False, 
                audio_path: str = None, product_images: list = []):
    """
    Create a video using Canva API with automatic token management.
    
    Args:
        token (str): Optional - if not provided, will use auto-managed token
        product_details (dict): Product information (title, description, etc.)
        is_audio_dynamic (bool): Whether to add dynamic audio
        audio_path (str): Path to audio file if is_audio_dynamic is True
        product_images (list): List of product image URLs
    
    Returns:
        dict: Video creation result with temp_path, template_used, template_id
    """
    logger.info("")
    logger.info("="*80)
    logger.info("[VIDEO CREATION] Starting video creation process")
    logger.info("="*80)
    
    # Log token manager status
    token_info = get_token_manager_info()
    logger.info(f"[TOKEN STATUS] {token_info}")
    
    # Use auto-managed token if not provided
    if token is None:
        token = get_canva_token()
        logger.info("[VIDEO CREATION] Using auto-managed Canva token")
    else:
        logger.info("[VIDEO CREATION] Using provided token")
    
    logger.info(f'[PRODUCT] Images: {product_images}')
    
    if not product_images:
        logger.warning("[PRODUCT] No images provided, using placeholder")
        product_images = [
            "https://images.pexels.com/photos/433308/pexels-photo-433308.jpeg"
        ]

    # Step 1: Download images to media folder
    logger.info("[STEP 1] Downloading product images...")
    downloaded_image_paths = download_images_to_media(product_images)
    logger.info(f'[STEP 1] Downloaded {len(downloaded_image_paths)} images: {downloaded_image_paths}')

    # Step 2: Get brand templates (token managed automatically)
    logger.info("[STEP 2] Fetching brand templates...")
    brand_templates = get_brand_templates()  # No token parameter needed!
    logger.info(f'[STEP 2] Brand templates response: {brand_templates}')

    items = brand_templates.get('items')
    
    if not items:
        logger.error("[STEP 2] No brand templates found.")
        return {'error': "No brand templates found."}
    
    # ==================== RANDOM TEMPLATE SELECTION ====================
    logger.info("[STEP 3] Selecting random template...")
    
    # Filter templates that start with 'hammer_'
    hammer_templates = [
        item for item in items 
        if item.get('title', '').startswith('hammer_')
    ]
    
    if not hammer_templates:
        logger.error("[STEP 3] No hammer_ templates found (hammer_1, hammer_2, hammer_3)")
        return {'error': "No hammer templates found"}
    
    # Randomly select one template
    selected_template = random.choice(hammer_templates)
    template_id = selected_template.get('id')
    template_name = selected_template.get('title')
    
    logger.info(f'[STEP 3] Available hammer templates: {[t.get("title") for t in hammer_templates]}')
    logger.info(f'[STEP 3] Randomly selected: {template_name}')
    logger.info(f'[STEP 3] Template ID: {template_id}')
    # ====================================================================

    # Step 4: Get template dataset
    logger.info("[STEP 4] Getting template dataset...")
    brand_templates_dataset = get_brand_templates_dataset(brand_template_id=template_id)  # Auto-managed token

    dataset_keys = []
    if brand_templates_dataset:
        dataset_keys = list(brand_templates_dataset.get('dataset', {}).keys())
        logger.info(f'[STEP 4] Dataset keys: {dataset_keys}')

    # Step 5: Upload first image
    logger.info("[STEP 5] Uploading product image...")
    image_id = None
    if downloaded_image_paths:
        first_image_path = downloaded_image_paths[0]
        name = product_details.get('title', 'Product Image')
        image_id = upload_image_to_canva(first_image_path, name=name)  # Auto-managed token
        logger.info(f'[STEP 5] Uploaded first image: {first_image_path}')
        logger.info(f'[STEP 5] Image ID: {image_id}')
    else:
        logger.error("[STEP 5] No images were downloaded")

    # Step 6: Create design with autofill
    logger.info("[STEP 6] Creating design with autofill...")
    design = autofill_job(
        design_id=template_id,
        image_id=image_id,
        video_title=product_details.get('title', 'Product Video'),
        design_data_sets=dataset_keys, 
        product_details=product_details
    )  # Auto-managed token
    logger.info(f'[STEP 6] Created design: {design}')
    
    # Clean up downloaded images
    logger.info("[CLEANUP] Removing downloaded images...")
    for image_path in downloaded_image_paths:
        if image_path and os.path.exists(image_path):
            try:
                os.remove(image_path)
                logger.info(f'[CLEANUP] Removed: {image_path}')
            except Exception as e:
                logger.warning(f'[CLEANUP] Failed to remove {image_path}: {e}')

    canva_video_url = None
    canva_video_id = None
    if design:
        canva_video_url = design.get('url')
        canva_video_id = design.get('id')
    logger.info(f'[STEP 6] Canva video ID: {canva_video_id}')

    # Step 7: Export the design to video
    logger.info("[STEP 7] Exporting design to video...")
    export_url = None
    if canva_video_id:
        export_url = export_design_to_video(canva_video_id)  # Auto-managed token
        logger.info(f'[STEP 7] Export URL: {export_url}')
    else:
        logger.error("[STEP 7] No video ID, cannot export")

    # Step 8: Download exported video
    logger.info("[STEP 8] Downloading exported video...")
    temp_video_path = f'media/output_videos/{canva_video_id}.mp4'
    if export_url:
        download_canva_video(url=export_url, output_path=temp_video_path)
        logger.info(f'[STEP 8] Video downloaded to: {temp_video_path}')
    else:
        logger.error("[STEP 8] No export URL, cannot download")

    # Step 9: Add audio if requested
    if is_audio_dynamic and audio_path:
        logger.info("[STEP 9] Adding audio to video...")
        temp_video_with_audio_path = f'media/output_videos/ffmpeg/{canva_video_id}.mp4'
        add_audio_to_video_ffmpeg(
            video_path=temp_video_path,
            audio_path=audio_path,
            output_path=temp_video_with_audio_path
        )
        logger.info(f'[STEP 9] Added audio, final path: {temp_video_with_audio_path}')
        
        logger.info("="*80)
        logger.info(f"[SUCCESS] Video created with audio using template: {template_name}")
        logger.info("="*80)
        logger.info("")
        
        return {
            'temp_path': temp_video_with_audio_path,
            'template_used': template_name,
            'template_id': template_id
        }

    logger.info("="*80)
    logger.info(f"[SUCCESS] Video created successfully using template: {template_name}")
    logger.info("="*80)
    logger.info("")

    return {
        'temp_path': temp_video_path,
        'template_used': template_name,
        'template_id': template_id
    }
