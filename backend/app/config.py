import os
from functools import lru_cache

from dotenv import load_dotenv


load_dotenv()


class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    db_host: str = os.getenv("DB_HOST", "localhost")
    db_port: int = int(os.getenv("DB_PORT", "5432"))
    db_name: str = os.getenv("DB_NAME", "auction")
    db_user: str = os.getenv("DB_USER", "auction")
    db_password: str = os.getenv("DB_PASSWORD", "auctionpassword")
    jwt_secret: str = os.getenv("JWT_SECRET", "change_me")
    jwt_algo: str = os.getenv("JWT_ALGO", "HS256")
    admin_name: str = os.getenv("ADMIN_NAME", "admin")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "admin123")
    team_count: int = int(os.getenv("TEAM_COUNT", "8"))
    team_password_prefix: str = os.getenv("TEAM_PASSWORD_PREFIX", "team")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
