"""Application-wide logging configuration."""

import logging

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


def configure_logging(level: int = logging.INFO) -> None:
    """Configure the root logger for the whole application.

    Uses a consistent timestamped format at INFO level for all app loggers.
    Safe to call more than once (for example once per ``create_app()``
    call): existing root handlers are replaced so log lines are not
    duplicated.

    Args:
        level: Root log level. Defaults to INFO.
    """
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
        datefmt=DATE_FORMAT,
        force=True,
    )
