"""Console logging for the backend.

Everything goes to the console only; nothing is persisted. Standard-library loggers
(uvicorn, fastapi) are routed into loguru so the console shows one uniform stream.
"""

import inspect
import logging
import sys

from loguru import logger

_CONFIGURED = False


class _InterceptHandler(logging.Handler):
    """Route std-logging records into loguru, preserving the call site."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = inspect.currentframe(), 0
        while frame and (depth == 0 or frame.f_code.co_filename == logging.__file__):
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def setup_logging() -> None:
    """Idempotent: safe to call from both the GUI and the console entry points."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True

    logger.remove()
    # A windowed exe (double-clicked, no console) has no stderr; a console run —
    # dev or --console — does. With no stderr the logger stays sink-less and quiet.
    if sys.stderr is not None:
        logger.add(sys.stderr, level="DEBUG", colorize=True, backtrace=False, diagnose=False)

    logging.basicConfig(handlers=[_InterceptHandler()], level=logging.INFO, force=True)
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        std_logger = logging.getLogger(name)
        std_logger.handlers = [_InterceptHandler()]
        std_logger.propagate = False
