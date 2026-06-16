from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    staging_host: str = "192.168.1.100"   # IP or hostname of your staging server
    staging_port: int = 22
    staging_user: str = "ubuntu"          # User in the staging server  
    staging_password: str = ""
    staging_key_path: str = ""

    remote_deploy_path: str = "/opt/deployment"

    docker_image_name: str = "staged-app"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

@lru_cache()
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
