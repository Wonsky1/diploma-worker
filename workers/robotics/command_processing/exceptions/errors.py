class CommandProcessingError(Exception):
    """Base exception for command processing errors"""
    pass


class NonEnglishInputError(CommandProcessingError):
    """
    Exception raised when input text is not in English
    
    Attributes:
        detected_language: The language that was detected
        confidence: The confidence score of the language detection
        message: Explanation of the error
    """
    
    def __init__(
        self, 
        detected_language: str, 
        confidence: float, 
        message: str = "Input text is not in English"
    ):
        self.detected_language = detected_language
        self.confidence = confidence
        self.message = f"{message}. Detected language: {detected_language} (confidence: {confidence:.4f})"
        super().__init__(self.message) 