import json

import google.generativeai as genai

from logger_config import logger


def ask_gemini(api_key: str = None, model: str = "gemini-2.0-flash", prompt: str = None, max_tokens: int = 200,
               temperature: float = 0.0):
    try:
        if not api_key:
            api_key = "AIzaSyBBc9VBBiz-6XuNlDoWEIkRIo4oTgXX3po"
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(model)

        full_prompt = f"""
        {prompt}

        Always return the output as a JSON object with the following keys:
        - `long_description`: A detailed, enhanced description in the same input language.
        - `youtube_description`: A YouTube-compatible version (plain text, no HTML, max 5000 chars).
        - `short_description`: A concise summary (max 150 chars) for video intros.

        Ensure the response is in **JSON format** with all three keys.
        """

        response = model.generate_content(
            full_prompt,
            generation_config={"temperature": temperature, "max_output_tokens": max_tokens}
        )
        content = response.text.strip() if response and response.text else "{}"
        logger.info(f'content::{content}')

        try:
            json.loads(content)  # Ensures it's valid JSON
            return True, content
        except json.JSONDecodeError:
            return False, "Response is not in JSON format."

    except Exception as e:
        return False, str(e)
