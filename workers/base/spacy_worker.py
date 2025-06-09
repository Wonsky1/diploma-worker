import spacy
import asyncio
from spacy.language import Language
from spacy_langdetect import LanguageDetector
from concurrent.futures import ThreadPoolExecutor

from core.config import settings
from workers.base.worker import Worker
from logger.logger_config import logger
from models import LanguageDetectionResult


@Language.factory("language_detector")
def create_language_detector(nlp, name):
    return LanguageDetector()


class SpacyWorker(Worker):
    """
    Base worker that provides spaCy NLP capabilities
    
    This class extends the base Worker class with spaCy functionality,
    particularly language detection. It can be inherited by specific
    NLP worker implementations.
    """
    
    def __init__(
        self,
        exchange_name: str,
        pending_queue_name: str,
    ):
        super().__init__(
            exchange_name=exchange_name,
            pending_queue_name=pending_queue_name,
        )
        self.nlp = spacy.load(settings.SPACY_MODEL)
        
        if "sentencizer" not in self.nlp.pipe_names:
            self.nlp.add_pipe("sentencizer", before="language_detector" if "language_detector" in self.nlp.pipe_names else None)
        
        if "language_detector" not in self.nlp.pipe_names:
            self.nlp.add_pipe("language_detector", last=True)
        
        self.executor = ThreadPoolExecutor(max_workers=4)
            
        logger.info(f"SpacyWorker initialized with {settings.SPACY_MODEL} model and language detection")

    async def _process_text(self, text: str):
        """Run spaCy processing in a thread pool to avoid blocking the event loop"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self.executor, self.nlp, text)

    async def detect_language(self, text: str) -> LanguageDetectionResult:
        """
        Detect the language of a given text
        
        Args:
            text: Text to analyze
            
        Returns:
            LanguageDetectionResult object with detected language and confidence scores
        """
        if not text:
            raise ValueError("No text provided for language detection")
        
        logger.debug(f"Detecting language for text of length {len(text)}")
        
        doc = await self._process_text(text)
        
        language_scores = doc._.language
        
        best_language = language_scores['language']
        confidence = language_scores['score']
        
        all_languages = {}
        if 'language_details' in language_scores:
            all_languages = {lang: score for lang, score in 
                           zip(language_scores['language_details'].keys(), 
                               language_scores['language_details'].values())}
        
        result = LanguageDetectionResult(
            detected_language=best_language,
            confidence=confidence,
            all_languages=all_languages
        )
        
        logger.debug(f"Detected language: {best_language} with confidence {confidence:.4f}")
        
        return result
