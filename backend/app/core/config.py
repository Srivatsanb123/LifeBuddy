from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        extra="ignore"
    )

    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_HOST: str
    POSTGRES_PORT: str
    POSTGRES_DB: str

    @property
    def SQLALCHEMY_DATABASE_URL(self) -> str:
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:"
            f"{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:"
            f"{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    PROJECT_NAME: str
    API_STR: str
    PROJECT_VERSION: str
    PROJECT_DESCRIPTION: str
    
    
    OPENAI_API_KEY: str
    OPENAI_API_BASE_URL: str
    OPENAI_MODEL: str
    OPENAI_TEMPERATURE: float
    OPENAI_MAX_TOKENS: int

    GROQ_API_KEY: str
    GROQ_MODEL: str
    
    EMBEDDING_MODEL: str
    EMBEDDING_DIMENSION: int
    CHUNK_SIZE: int
    CHUNK_OVERLAP: int
    
    ENABLE_SEMANTIC_CHUNKING: bool
    SECTION_MARKERS: list
    
    MIN_IMAGE_WIDTH: int
    MIN_IMAGE_HEIGHT: int
    MIN_OCR_TEXT_LENGTH: int
    REQUIRE_IMAGE_CONTENT: bool
    
    ENABLE_TABLE_NORMALIZATION: bool
    
    TOP_K_RESULTS: int
    SIMILARITY_THRESHOLD: float
    
    MAX_PDF_SIZE_MB: int
    MAX_IMAGE_SIZE_MB: int
    IMAGE_SCORE_BOOST: float

    MAX_AUDIO_SIZE_MB: int
    
    LANGSMITH_TRACING: str
    LANGSMITH_API_KEY: str
    LANGSMITH_PROJECT: str
    LANGSMITH_ENDPOINT: str
    
    STREAMING_ENABLED: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
