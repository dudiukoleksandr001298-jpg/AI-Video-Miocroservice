# -*- coding: utf-8 -*-
# FILE: gpt_analysis.py
# FIXED: Reads prompt from MongoDB customer object (managed via Flutter UI)

from openai import OpenAI
from config import Config
from bson import ObjectId
from logger_config import logger


def get_customer_prompt(db, customer_id: str = None):
    """
    Get AI prompt from customer settings in MongoDB
    
    Args:
        db: Database connection
        customer_id: Customer ID to look up settings
        
    Returns:
        str: Custom prompt from customer settings or default prompt
    """
    try:
        if not customer_id:
            logger.warning("[WARNING] No customer_id provided, using default prompt")
            return get_default_prompt()
        
        customer_collection = db.get_collection('customer')
        customer = customer_collection.find_one({"_id": ObjectId(customer_id)})
        
        if customer and 'description_improvement_prompt' in customer:
            prompt = customer['description_improvement_prompt']
            logger.info(f"[OK] Loaded custom prompt for customer {customer_id}")
            return prompt
        else:
            logger.info(f"[INFO] No custom prompt found for customer {customer_id}, using default")
            return get_default_prompt()
            
    except Exception as e:
        logger.error(f"[ERROR] Failed to get customer prompt: {e}")
        return get_default_prompt()


def get_default_prompt():
    """
    Default prompt for description improvement
    Clean, simple, HTML-formatted output
    
    Returns:
        str: Default prompt template
    """
    return """You are a professional e-commerce product description writer.

Your task: Improve the product description to be more engaging, detailed, and SEO-friendly.

**Instructions:**
- Keep the SAME language as the input (if Finnish input → Finnish output, etc.)
- Add relevant details about features, benefits, and use cases
- Make it clear, concise, and informative

**Output Format:**
Return ONLY a valid JSON object with these 3 keys:

{
  "long_description": "HTML-formatted description using <p>, <strong>, <ul>, <li> tags",
  "youtube_description": "Plain text version without HTML tags, max 5000 characters",
  "short_description": "Concise summary, max 150 characters"
}

**Formatting for long_description:**
- Use HTML tags: <p> for paragraphs, <strong> for emphasis, <ul><li> for lists
- NO Markdown symbols (no **, no #, no - for lists)
- Use proper HTML list syntax with <ul> and <li> tags

**Example Input:**
{original_description}

**Important:**
- Output must be valid JSON
- Always include all 3 keys
- Match the input language exactly
"""


def get_openai_config(db, customer_id: str = None):
    """
    Get OpenAI API configuration from customer settings
    
    Args:
        db: Database connection
        customer_id: Customer ID to look up settings
        
    Returns:
        dict: Configuration with 'api_key' and 'model'
    """
    try:
        config = {
            'api_key': Config.OPENAI_API_KEY,  # Default from env
            'model': 'gpt-4o-mini'  # Default model
        }
        
        if not customer_id:
            logger.info("[INFO] No customer_id, using shared OpenAI config")
            return config
        
        customer_collection = db.get_collection('customer')
        customer = customer_collection.find_one({"_id": ObjectId(customer_id)})
        
        if customer:
            # Check for customer-specific API key
            if 'openai_api_key' in customer and customer['openai_api_key']:
                config['api_key'] = customer['openai_api_key']
                logger.info("[OK] Using customer-specific OpenAI API key")
            
            # Check for customer-specific model
            if 'openai_model' in customer and customer['openai_model']:
                config['model'] = customer['openai_model']
                logger.info(f"[OK] Using customer-specific model: {config['model']}")
        
        return config
        
    except Exception as e:
        logger.error(f"[ERROR] Failed to get OpenAI config: {e}")
        return {
            'api_key': Config.OPENAI_API_KEY,
            'model': 'gpt-4o-mini'
        }


def ask_gpt(
    prompt: str,
    db=None,
    customer_id: str = None,
    api_key: str = None,
    model: str = None,
    max_token: int = 2000,
    temperature: float = 0.7
):
    """
    Call OpenAI GPT API with customer-specific or default configuration
    
    Args:
        prompt: The user prompt/question
        db: Database connection (to read customer settings)
        customer_id: Customer ID for personalized settings
        api_key: Override API key (optional)
        model: Override model (optional)
        max_token: Max tokens in response
        temperature: Creativity level (0-1)
        
    Returns:
        tuple: (success: bool, response: str)
    """
    try:
        # Get customer-specific config if db and customer_id provided
        if db and customer_id:
            config = get_openai_config(db, customer_id)
            if not api_key:
                api_key = config['api_key']
            if not model:
                model = config['model']
        
        # Fallback to defaults
        if not api_key:
            api_key = Config.OPENAI_API_KEY
        if not model:
            model = 'gpt-4o-mini'
        
        if not api_key:
            logger.error("[ERROR] No OpenAI API key available")
            return False, "No OpenAI API key configured"
        
        logger.info(f"[API] Calling OpenAI with model: {model}")
        
        client = OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": prompt}
            ],
            temperature=temperature,
            max_tokens=max_token if max_token else None
        )

        content = response.choices[0].message.content.strip()
        
        # Log token usage
        if hasattr(response, 'usage'):
            logger.info(f"[OK] Tokens used: {response.usage.total_tokens}")
        
        return True, content
        
    except Exception as e:
        logger.error(f"[ERROR] OpenAI API call failed: {e}")
        return False, str(e)


def create_sales_pitch(text: str, db=None, customer_id: str = None):
    """
    Generate a 15-second sales pitch for video
    
    Args:
        text: Product description text
        db: Database connection
        customer_id: Customer ID
        
    Returns:
        tuple: (success: bool, pitch: str)
    """
    prompt = (
        f"Write a 15 second sales pitch for a presentation video for the given text: {text}\n\n"
        f"Instructions:\n"
        f"- Only include the speech, do not include scene transitions\n"
        f"- First 2.5 seconds should be introduction about Hammer\n"
        f"- Hammer is an e-commerce website like Amazon\n"
        f"- Keep it concise and engaging"
    )
    
    status, response = ask_gpt(
        prompt=prompt,
        db=db,
        customer_id=customer_id,
        max_token=1000,
        temperature=0.7
    )
    
    return status, response