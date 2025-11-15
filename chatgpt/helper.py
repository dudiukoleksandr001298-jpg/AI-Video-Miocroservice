# -*- coding: utf-8 -*-
# FILE: helper.py
# FIXED: Uses customer prompts from MongoDB (managed via Flutter UI)

import json
import re
from chatgpt.gpt_analysis import ask_gpt, get_customer_prompt, get_default_prompt
from gemini.gemini_analysis import ask_gemini
from logger_config import logger


def generate_product_description(
    db,
    customer_id: str,
    long_description: str = None,
    short_description: str = None,
    product_title: str = None,
    prompt: str = None,
    ai_api_key: str = None,
    ai_engine: str = None
):
    """
    Generate improved product descriptions using AI
    
    Uses customer-specific prompt from MongoDB if available,
    otherwise uses default prompt.
    
    Args:
        db: Database connection
        customer_id: Customer ID (to load settings from MongoDB)
        long_description: Existing long description to improve
        short_description: Existing short description
        product_title: Product title (if creating from scratch)
        prompt: Override prompt (optional)
        ai_api_key: Override API key (optional)
        ai_engine: "Chat-Gpt" or "Gemini"
        
    Returns:
        tuple: (success: bool, response: dict)
        
    Response dict structure:
        {
            "long_description": "HTML formatted description",
            "youtube_description": "Plain text, max 5000 chars",
            "short_description": "Concise summary, max 150 chars"
        }
    """
    logger.info(f'=== DESCRIPTION GENERATION START ===')
    logger.info(f'Customer ID: {customer_id}')
    logger.info(f'Long description length: {len(long_description) if long_description else 0}')
    logger.info(f'Short description: {short_description}')
    logger.info(f'Product title: {product_title}')
    logger.info(f'AI Engine: {ai_engine or "Chat-Gpt (default)"}')
    
    # ============================================================
    # GET CUSTOMER PROMPT FROM MONGODB
    # ============================================================
    if not prompt:
        customer_prompt_template = get_customer_prompt(db, customer_id)
        logger.info(f"[OK] Loaded prompt template (length: {len(customer_prompt_template)} chars)")
        
        # Build the final prompt by replacing placeholders
        if long_description or short_description:
            # Improve existing description
            original_text = f"""**Long Description:**
{long_description or 'N/A'}

**Short Description:**
{short_description or 'N/A'}"""
            
            prompt = customer_prompt_template.replace('{original_description}', original_text)
            
        elif product_title:
            # Generate new description from title
            prompt = customer_prompt_template.replace(
                '{original_description}',
                f"**Product Title:** {product_title}\n\nNo existing description. Please create a complete description."
            )
        else:
            logger.error("No input provided for description generation")
            return False, {"error": "No input provided (need long_description, short_description, or product_title)"}
    
    logger.info(f"Final prompt length: {len(prompt)} chars")
    logger.info(f"Prompt preview: {prompt[:200]}...")
    
    # ============================================================
    # CALL AI ENGINE
    # ============================================================
    if not ai_engine or ai_engine == "Chat-Gpt":
        logger.info("[AI] Using ChatGPT engine")
        status, response = ask_gpt(
            prompt=prompt,
            db=db,
            customer_id=customer_id,
            api_key=ai_api_key,
            max_token=2000,
            temperature=0.7
        )
        logger.info(f"[AI] ChatGPT response: {response[:200] if isinstance(response, str) else response}...")
        
    elif ai_engine == "Gemini":
        logger.info("[AI] Using Gemini engine")
        status, response = ask_gemini(
            prompt=prompt,
            max_tokens=2000,
            api_key=ai_api_key
        )
        logger.info(f"[AI] Gemini response: {response[:200] if isinstance(response, str) else response}...")
    else:
        logger.error(f"Unknown AI engine: {ai_engine}")
        return False, {"error": f"Unknown AI engine: {ai_engine}"}
    
    # ============================================================
    # PARSE AND VALIDATE RESPONSE
    # ============================================================
    if not status:
        logger.error(f"[ERROR] AI call failed: {response}")
        return False, {"error": response}
    
    try:
        # Parse JSON response
        if isinstance(response, str):
            # Clean JSON string (remove markdown code blocks if present)
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.startswith('```'):
                response = response[3:]
            if response.endswith('```'):
                response = response[:-3]
            response = response.strip()
            
            logger.info(f"[PARSE] Parsing JSON response...")
            response_dict = json.loads(response)
        else:
            response_dict = response
        
        logger.info(f"[PARSE] Successfully parsed JSON with keys: {list(response_dict.keys())}")
        
        # ============================================================
        # VALIDATE AND CLEAN RESPONSE
        # ============================================================
        
        # Ensure all required keys exist
        if "youtube_description" not in response_dict:
            youtube_desc = clean_html_to_text(response_dict.get("long_description", ""))
            response_dict["youtube_description"] = youtube_desc[:5000]
            logger.info("[GENERATE] Created youtube_description from long_description")
        
        if "short_description" not in response_dict:
            short = response_dict.get("long_description", product_title or "")
            short = clean_html_to_text(short)
            response_dict["short_description"] = short[:150]
            logger.info("[GENERATE] Created short_description")
        
        if "long_description" not in response_dict:
            logger.error("[ERROR] Missing long_description in response")
            return False, {"error": "AI response missing long_description"}
        
        # Clean any markdown artifacts (** bold markers, etc.)
        response_dict = clean_markdown_artifacts(response_dict)
        
        # Validate lengths
        if len(response_dict.get("youtube_description", "")) > 5000:
            response_dict["youtube_description"] = response_dict["youtube_description"][:5000]
            logger.warning("[TRUNCATE] youtube_description truncated to 5000 chars")
        
        if len(response_dict.get("short_description", "")) > 150:
            response_dict["short_description"] = response_dict["short_description"][:150]
            logger.warning("[TRUNCATE] short_description truncated to 150 chars")
        
        logger.info("=== DESCRIPTION GENERATION SUCCESS ===")
        logger.info(f"Long description: {len(response_dict['long_description'])} chars")
        logger.info(f"YouTube description: {len(response_dict['youtube_description'])} chars")
        logger.info(f"Short description: {len(response_dict['short_description'])} chars")
        
        return True, response_dict
        
    except json.JSONDecodeError as e:
        logger.error(f"[ERROR] Failed to parse JSON: {e}")
        logger.error(f"[ERROR] Response was: {response}")
        return False, {"error": f"Invalid JSON response from AI: {str(e)}"}
    except Exception as e:
        logger.error(f"[ERROR] Processing failed: {e}")
        return False, {"error": str(e)}


def clean_html_to_text(html: str) -> str:
    """
    Convert HTML to clean plain text for YouTube descriptions
    
    Args:
        html: HTML-formatted text
        
    Returns:
        Clean plain text with line breaks preserved
    """
    if not html:
        return ""
    
    text = html
    
    # Convert HTML tags to text equivalents
    text = re.sub(r'<br\s*/?>', '\n', text)  # <br> to newline
    text = re.sub(r'</p>', '\n\n', text)  # </p> to double newline
    text = re.sub(r'<p>', '', text)  # Remove <p>
    text = re.sub(r'<strong>(.*?)</strong>', r'\1', text)  # Remove <strong> but keep text
    text = re.sub(r'<b>(.*?)</b>', r'\1', text)  # Remove <b>
    text = re.sub(r'<li>', '- ', text)  # <li> to bullet
    text = re.sub(r'</li>', '\n', text)  # </li> to newline
    text = re.sub(r'<ul>', '\n', text)  # <ul> to newline
    text = re.sub(r'</ul>', '\n', text)  # </ul> to newline
    text = re.sub(r'<ol>', '\n', text)  # <ol> to newline
    text = re.sub(r'</ol>', '\n', text)  # </ol> to newline
    
    # Remove any remaining HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    
    # Clean up whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)  # Max 2 consecutive newlines
    text = text.strip()
    
    return text[:5000]  # YouTube limit


def clean_markdown_artifacts(data: dict) -> dict:
    """
    Remove Markdown artifacts like ** from descriptions
    
    This happens when AI returns mixed Markdown/HTML format.
    We want clean HTML in long_description, clean text in others.
    
    Args:
        data: Dictionary with description fields
        
    Returns:
        Cleaned dictionary
    """
    cleaned = {}
    
    for key, value in data.items():
        if isinstance(value, str):
            # ========================================
            # CLEAN ** ASTERISKS (MAIN FIX)
            # ========================================
            if key == "long_description":
                # In HTML context: Convert **text** to <strong>text</strong>
                value = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', value)
                
                # Also convert markdown lists to HTML lists if present
                lines = value.split('\n')
                in_list = False
                new_lines = []
                
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith('- '):
                        if not in_list:
                            new_lines.append('<ul>')
                            in_list = True
                        new_lines.append(f'<li>{stripped[2:]}</li>')
                    else:
                        if in_list:
                            new_lines.append('</ul>')
                            in_list = False
                        new_lines.append(line)
                
                if in_list:
                    new_lines.append('</ul>')
                
                value = '\n'.join(new_lines)
            else:
                # In plain text context: Just remove **
                value = value.replace('**', '')
            
            # Remove markdown headers (##, ###)
            value = re.sub(r'^#{1,6}\s+', '', value, flags=re.MULTILINE)
            
            cleaned[key] = value
        else:
            cleaned[key] = value
    
    return cleaned


def create_sales_pitch(text: str, db=None, customer_id: str = None):
    """
    Create a 15-second sales pitch for video
    
    Args:
        text: Product description text
        db: Database connection
        customer_id: Customer ID
        
    Returns:
        tuple: (success: bool, pitch: str)
    """
    from chatgpt.gpt_analysis import create_sales_pitch as gpt_create_sales_pitch
    return gpt_create_sales_pitch(text, db, customer_id)