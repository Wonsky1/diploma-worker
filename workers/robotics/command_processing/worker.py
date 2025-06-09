from logger.logger_config import logger
from workers.base.llm_worker import LLMWorker
from workers.base.spacy_worker import SpacyWorker
from workers.robotics.command_processing.models import RobotCommandResult, RobotCommandResultFormatted
from workers.robotics.command_processing.prompts import get_robot_command_prompt
from workers.robotics.command_processing.exceptions import NonEnglishInputError


class RobotCommandProcessingWorker(LLMWorker, SpacyWorker):
    """
    Worker that processes natural language commands into structured robot commands.
    This worker is designed for robots that handle moving objects in a warehouse/hangar environment.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
    async def _check_language(self, text: str) -> None:
        """
        Check if the input text is in English.
        
        Args:
            text: The text to check
            
        Raises:
            NonEnglishInputError: If the text is not in English
        """
        language_result = await self.detect_language(text)
        
        if language_result.detected_language != "en":
            logger.warning(f"Non-English input detected: {language_result.detected_language} with confidence {language_result.confidence:.4f}")
            raise NonEnglishInputError(
                detected_language=language_result.detected_language,
                confidence=language_result.confidence
            )

        logger.debug(f"Input confirmed as English with confidence {language_result.confidence:.4f}")

    async def _process_command(self, text: str) -> RobotCommandResultFormatted:
        """
        Process a natural language command into structured robot actions.

        Args:
            text: The natural language command text
        """
        prompt = get_robot_command_prompt(text)
        
        result = await self._generate_text_with_output_schema(
            prompt, RobotCommandResult
        )
        
        return RobotCommandResultFormatted(
            command_result=result["result"],
            token_usage=result["token_usage"],
            cost=result["cost"],
        )

    async def process_data(self, data: dict, reply_to: str) -> dict:
        """
        Process the incoming data containing natural language text.
        
        Args:
            data: Dictionary containing the command text
            reply_to: Reply queue identifier
        """
        logger.info(f"{reply_to} - Starting robot command processing")
        
        if "text" not in data:
            logger.error(f"{reply_to} - Missing 'text' field in request data")
            raise ValueError("Missing 'text' field in request data")
            
        text = data["text"]
        
        try:
            await self._check_language(text)
            
            command_result = await self._process_command(text=text)
            
            result = command_result.model_dump()
            
            logger.info(f"{reply_to} - Robot command processing completed")
            return result
            
        except NonEnglishInputError as e:
            logger.error(f"{reply_to} - {e.message}")
            raise
        except Exception as e:
            logger.error(f"{reply_to} - Error processing robot command: {str(e)}")
            raise
