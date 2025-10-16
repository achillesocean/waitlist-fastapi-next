from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
  SUPABASE_URI: str
  GOOGLE_CLIENT_ID: str = ""
  GOOGLE_CLIENT_SECRET: str = ""
  GOOGLE_REDIRECT_URI: str = ""

  JWT_SECRET_KEY: str
  ALGORITHM: str = "HS256"
  ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080 # 7 days

  model_config = SettingsConfigDict(env_file=".env")

settings = Settings()