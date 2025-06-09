from enum import StrEnum
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Class defining configuration settings using Pydantic."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True
    )

    # RabbitMQ related settings
    RABBITMQ_URL: str

    EXCHANGE_NAME: str
    PENDING_QUEUE_NAME: Optional[str] = "pending"

    MAX_RETRY_DELAY: int = 30
    RABBITMQ_PREFETCH_COUNT: int = 15
    MESSAGE_PROCESSING_TIMEOUT: int = 300

    # Circuit breaker related settings
    CIRCUIT_BREAKER_ERRORS_THRESHOLD: int = 3
    CIRCUIT_BREAKER_TIME_WINDOW: int = 10
    CIRCUIT_BREAKER_COOLDOWN_PERIOD: int = 60

    # Ollama settings
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1"

    # Spacy settings
    SPACY_MODEL: str = "xx_ent_wiki_sm"

    class ExchangeType(StrEnum):
        ROBOT_COMMAND = "robot_command"


settings = Settings()
