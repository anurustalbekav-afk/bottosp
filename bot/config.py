from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Telegram
    bot_token: str = Field(..., alias="BOT_TOKEN")
    admin_ids: List[int] = Field(default_factory=list, alias="ADMIN_IDS")

    # Platega
    platega_shop_id: str = Field("", alias="PLATEGA_SHOP_ID")
    platega_api_key: str = Field("", alias="PLATEGA_API_KEY")
    platega_api_url: str = Field(
        "https://app.platega.io/transaction/process", alias="PLATEGA_API_URL"
    )
    platega_webhook_url: str = Field("", alias="PLATEGA_WEBHOOK_URL")
    platega_success_url: str = Field("", alias="PLATEGA_SUCCESS_URL")
    platega_fail_url: str = Field("", alias="PLATEGA_FAIL_URL")
    platega_payment_method: str = Field("CARD", alias="PLATEGA_PAYMENT_METHOD")

    # Web server
    web_host: str = Field("0.0.0.0", alias="WEB_HOST")
    web_port: int = Field(8080, alias="WEB_PORT")

    # Pawn compiler
    pawncc_path: str = Field("pawncc", alias="PAWNCC_PATH")
    pawn_includes: str = Field("", alias="PAWN_INCLUDES")

    # Storage
    db_path: Path = Field(Path("data/bot.db"), alias="DB_PATH")
    mods_dir: Path = Field(Path("data/mods"), alias="MODS_DIR")
    builds_dir: Path = Field(Path("data/builds"), alias="BUILDS_DIR")

    # Branding
    shop_title: str = Field("SA-MP Mods Shop", alias="SHOP_TITLE")
    support_username: str = Field("", alias="SUPPORT_USERNAME")

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, v):
        if v is None or v == "":
            return []
        if isinstance(v, list):
            return [int(x) for x in v]
        return [int(x.strip()) for x in str(v).split(",") if x.strip()]

    @property
    def pawn_include_dirs(self) -> List[Path]:
        if not self.pawn_includes:
            return []
        sep = ";" if ";" in self.pawn_includes else ":"
        return [Path(p) for p in self.pawn_includes.split(sep) if p.strip()]

    def ensure_dirs(self) -> None:
        for p in (self.mods_dir, self.builds_dir, self.db_path.parent):
            p.mkdir(parents=True, exist_ok=True)


settings = Settings()  # type: ignore[call-arg]
