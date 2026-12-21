import logging
from contextvars import ContextVar
from typing import Any

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")
user_id_ctx: ContextVar[str] = ContextVar("user_id", default="-")


class ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get("-")
        record.user_id = user_id_ctx.get("-")
        return True


def set_request_id(request_id: str) -> None:
    request_id_ctx.set(request_id or "-")


def set_user_id(user_id: str | None) -> None:
    user_id_ctx.set(str(user_id) if user_id else "-")


def clear_context() -> None:
    request_id_ctx.set("-")
    user_id_ctx.set("-")


def get_logger(name: str = "travel_website.api") -> logging.Logger:
    logger = logging.getLogger(name)
    if not any(isinstance(f, ContextFilter) for f in logger.filters):
        logger.addFilter(ContextFilter())
    return logger


def _fmt_kv(data: dict[str, Any]) -> str:
    parts = []
    for k, v in data.items():
        if v is None:
            continue
        if isinstance(v, str):
            v = v.replace("\n", "\\n")
            if len(v) > 200:
                v = v[:200] + "…"
        parts.append(f"{k}={v}")
    return " ".join(parts)


def log_event(logger: logging.Logger, level: int, event: str, **fields: Any) -> None:
    payload = {"event": event, **fields}
    logger.log(level, _fmt_kv(payload))
