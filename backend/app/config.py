from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://taskpipeline:taskpipeline@localhost:5432/taskpipeline"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    litellm_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    propagation_max_depth: int = 5
    propagation_max_iter: int = 3
    ai_confidence_threshold: float = 0.5
    use_celery: bool = False

    @property
    def use_celery_enabled(self) -> bool:
        import os

        return os.getenv("USE_CELERY", "false").lower() == "true" or self.use_celery


settings = Settings()
