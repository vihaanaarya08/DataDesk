"""Reads settings from environment variables (.env in local dev). Secrets never leave the server."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _get(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


@dataclass(frozen=True)
class Settings:
    env: str
    luxor_api_key: str | None
    asi1_api_key: str | None
    asi1_model: str
    agent_seed: str | None
    agentverse_api_key: str | None
    agent_enabled: bool
    agent_port: int
    price_fet: str
    fet_network: str
    cf_account_id: str | None
    cf_api_token: str | None
    d1_database_id: str | None
    r2_bucket: str | None
    r2_access_key_id: str | None
    r2_secret_access_key: str | None
    supabase_url: str | None
    supabase_anon_key: str | None
    supabase_service_key: str | None
    realtime_channel: str
    public_url: str | None
    warm_sandboxes: int = 1
    llm_timeout_s: float = 12.0

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def runtime(self) -> str:
        return "luxor" if self.luxor_api_key else "local-dev"

    @property
    def use_d1(self) -> bool:
        return bool(self.cf_account_id and self.cf_api_token and self.d1_database_id)

    @property
    def use_r2(self) -> bool:
        return bool(self.cf_account_id and self.r2_bucket and self.r2_access_key_id and self.r2_secret_access_key)

    @property
    def use_supabase(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)


def load() -> Settings:
    return Settings(
        env=_get("DATADESK_ENV") or "development",
        luxor_api_key=_get("LUXOR_API_KEY"),
        asi1_api_key=_get("ASI1_API_KEY"),
        asi1_model=_get("ASI1_MODEL") or "asi1-mini",
        agent_seed=_get("AGENT_SEED") or _get("AGENT_SEED_PHRASE"),
        agentverse_api_key=_get("AGENTVERSE_API_KEY"),
        agent_enabled=(_get("DATADESK_AGENT") or "1") == "1",
        agent_port=int(_get("AGENT_PORT") or "8001"),
        price_fet=_get("PRICE_FET") or "0.5",
        fet_network=_get("FET_NETWORK") or "testnet",
        cf_account_id=_get("CLOUDFLARE_ACCOUNT_ID"),
        cf_api_token=_get("CLOUDFLARE_API_TOKEN"),
        d1_database_id=_get("D1_DATABASE_ID"),
        r2_bucket=_get("R2_BUCKET"),
        r2_access_key_id=_get("R2_ACCESS_KEY_ID"),
        r2_secret_access_key=_get("R2_SECRET_ACCESS_KEY"),
        supabase_url=_get("SUPABASE_URL"),
        supabase_anon_key=_get("SUPABASE_ANON_KEY"),
        supabase_service_key=_get("SUPABASE_SERVICE_ROLE_KEY"),
        realtime_channel=_get("REALTIME_CHANNEL") or "datadesk-jobs",
        public_url=_get("PUBLIC_URL") or _get("RENDER_EXTERNAL_URL"),
        warm_sandboxes=int(_get("WARM_SANDBOXES") or "1"),
        llm_timeout_s=float(_get("LLM_TIMEOUT_SECONDS") or "12"),
    )
