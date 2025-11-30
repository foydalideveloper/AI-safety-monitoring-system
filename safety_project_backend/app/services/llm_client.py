# safety_project_backend/app/services/llm_client.py

import logging
import time
from typing import Optional
from groq import Groq, APIConnectionError, RateLimitError, APIStatusError
from app.config import settings

class RobustLLMClient:
    """
    Wrapper around the Groq client with built-in retry logic
    and graceful degradation.
    """
    
    def __init__(self, max_retries: int = 3, initial_delay: float = 1.0):
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.client = None
        
        if settings.GROQ_API_KEY:
            try:
                self.client = Groq(api_key=settings.GROQ_API_KEY)
                logging.info("RobustLLMClient: Groq Client initialized successfully.")
            except Exception as e:
                logging.error(f"RobustLLMClient: Initialization failed: {e}")
        else:
            logging.warning("RobustLLMClient: No API key provided.")
    
    def generate_with_retry(
        self, 
        prompt: str, 
        model: str = None, # We will load the default from settings if None
        fallback_response: Optional[str] = None,
        system_role: str = "You are a helpful AI assistant."
    ) -> str:
        """
        Attempts to generate content with exponential backoff retry using Groq.
        """
        if not self.client:
            logging.warning("LLM client not initialized. Returning fallback.")
            return fallback_response or "LLM service unavailable."

        # Use the model from settings if not provided
        target_model = model or settings.MODEL_ENGINE or "llama-3.3-70b-versatile"
        
        delay = self.initial_delay
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                chat_completion = self.client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_role},
                        {"role": "user", "content": prompt}
                    ],
                    model=target_model,
                    temperature=0.1, # Keep it low for consistent SQL/Safety reports
                )
                
                response_text = chat_completion.choices[0].message.content
                
                if not response_text:
                    raise ValueError("Empty response from LLM")
                
                return response_text.strip()
                
            except (RateLimitError, APIConnectionError, APIStatusError) as e:
                last_error = e
                logging.warning(
                    f"Attempt {attempt + 1} failed ({type(e).__name__}). "
                    f"Retrying in {delay:.1f}s..."
                )
                # Check if it is a 503 or 429 (Rate Limit)
                if attempt < self.max_retries - 1:
                    time.sleep(delay)
                    delay *= 2
                else:
                    logging.error(f"All {self.max_retries} attempts failed.")
            except Exception as e:
                # Non-recoverable errors
                logging.error(f"Groq Request failed: {e}")
                last_error = e
                break
        
        return fallback_response or f"Unable to generate response. Error: {last_error}"
    
    def is_available(self) -> bool:
        return self.client is not None