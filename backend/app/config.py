from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    storage_dir: Path = Path("storage")
    db_path: str = "storage/app.db"
    public_base_url: str = "http://10.0.2.2:8000"
    admin_key: str = ""
    revenuecat_webhook_secret: str = ""
    credit_packs: dict[str, int] = {"credits_50": 50, "credits_200": 200}

    starter_credits: int = 0
    pro_daily_generations: int = 20
    retention_hours: int = 48

    max_upload_mb: int = 200
    max_audio_mb: int = 25
    max_video_seconds: int = 300
    bg_remove_max_seconds: int = 20
    max_concurrent_ffmpeg: int = 2

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"

    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    gen_provider: str = "mock"
    luma_api_key: str = ""
    luma_model: str = "ray-2"
    runway_api_key: str = ""
    runway_model: str = "gen4_turbo"
    kling_access_key: str = ""
    kling_secret_key: str = ""
    kling_model: str = "kling-v1-6"

    @property
    def public_dir(self) -> Path:
        return self.storage_dir / "public"

    @property
    def tmp_dir(self) -> Path:
        return self.storage_dir / "tmp"


settings = Settings()
