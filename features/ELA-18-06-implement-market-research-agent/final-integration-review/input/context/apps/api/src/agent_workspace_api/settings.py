from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # A validation error must not echo the values, which include secrets.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    # The default holds the local compose credentials and is for development only.
    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://agent_workspace:agent_workspace@127.0.0.1:5432/agent_workspace"
    )
    worker_enabled: bool = True
    worker_poll_seconds: float = 1.0
    run_lease_seconds: int = 300
    run_max_attempts: int = 3
    # Research runs fail until the key is set. An empty string counts as unset.
    openrouter_api_key: SecretStr | None = None
    research_model: str = "openai/gpt-5.4-mini"
    research_timeout_seconds: float = Field(default=120, gt=0, le=240)
    research_max_output_tokens: int = Field(default=4000, ge=500, le=16000)
    research_max_search_results: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="after")
    def research_timeout_below_lease(self) -> Self:
        # There is no lease heartbeat, so a longer call would be reclaimed while still running.
        if self.research_timeout_seconds >= self.run_lease_seconds:
            raise ValueError("research_timeout_seconds must be below run_lease_seconds")
        return self
