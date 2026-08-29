"""Application configuration loaded from environment variables."""

from __future__ import annotations

from dataclasses import dataclass
import os


DEFAULT_ASSISTANT_NAME = "Alpha"
DEFAULT_LOG_LEVEL = "INFO"


@dataclass(frozen=True, slots=True)
class AiroConfig:
    """Runtime settings for AIRO.

    Environment variables use the ``AIRO_`` prefix. For example,
    ``AIRO_ASSISTANT_NAME=Alpha`` overrides the assistant name.
    """

    assistant_name: str = DEFAULT_ASSISTANT_NAME
    log_level: str = DEFAULT_LOG_LEVEL

    @classmethod
    def from_environment(cls) -> AiroConfig:
        """Create configuration using environment values when present."""
        return cls(
            assistant_name=os.getenv("AIRO_ASSISTANT_NAME", DEFAULT_ASSISTANT_NAME),
            log_level=os.getenv("AIRO_LOG_LEVEL", DEFAULT_LOG_LEVEL).upper(),
        )
