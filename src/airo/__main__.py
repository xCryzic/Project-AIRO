"""Application entry point for ``python -m airo``."""

from airo.config import AiroConfig
from airo.core.assistant import Alpha
from airo.logging_config import configure_logging


def main() -> int:
    """Configure and start Alpha."""
    config = AiroConfig.from_environment()
    configure_logging(config.log_level)

    alpha = Alpha(config=config)
    alpha.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
