import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    listen_host: str = "127.0.0.1"
    listen_port: int = 8125
    flush_interval: float = 10.0
    backend_url: str = "http://127.0.0.1:8080/api/v1/series"
    api_key: str = ""
    hostname: str = "local"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            listen_port=int(os.environ.get("AGENT_PORT", cls.listen_port)),
            flush_interval=float(os.environ.get("AGENT_FLUSH_INTERVAL", cls.flush_interval)),
            backend_url=os.environ.get("AGENT_BACKEND_URL", cls.backend_url),
            api_key=os.environ.get("AGENT_API_KEY", cls.api_key),
            hostname=os.environ.get("AGENT_HOSTNAME", cls.hostname),
        )
