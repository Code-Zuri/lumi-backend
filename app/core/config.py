from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    mongodb_uri: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    openai_api_key: str
    # Futuras claves
    gemini_api_key: str = ""
    # deepseek_api_key: str = ""

    class Config:
        env_file = ".env"

settings = Settings()