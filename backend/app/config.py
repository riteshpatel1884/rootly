from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Rootly"
    xai_api_key: str = ""
    xai_model: str = "grok-4"
    github_personal_access_token: str = ""
    github_read_only: bool = True
    github_mcp_image: str = "ghcr.io/github/github-mcp-server"

 
settings = Settings() 