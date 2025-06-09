from typing import Dict

from pydantic import BaseModel

class LanguageDetectionResult(BaseModel):
    """
    Pydantic model for language detection results
    
    Attributes:
        detected_language: The ISO code of the detected language
        confidence: Confidence score for the detection (0-1)
        all_languages: Dictionary of all detected languages with their scores
    """
    detected_language: str
    confidence: float
    all_languages: Dict[str, float]
