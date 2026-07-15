from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    mongodb_uri: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    openai_api_key: str
    gemini_api_key: str = ""
    # deepseek_api_key: str = ""
    elevenlabs_api_key: str = ""
    lumineia_voice_id: str = "HrR3HzLVohs1r0HwGZxD"  

    class Config:
        env_file = ".env"

settings = Settings()


