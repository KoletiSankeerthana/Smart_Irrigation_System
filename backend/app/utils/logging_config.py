"""Production-ready structured logging and request correlation ID helpers for KrishiJal."""
from contextvars import ContextVar
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

_REQUEST_ID_CTX: ContextVar[str] = ContextVar("krishijal_request_id", default="-")

_SENSITIVE_PATTERNS = [
    (re.compile(r"(postgres(?:ql)?://[^:\s]+:)[^@\s]+(@)", re.IGNORECASE), r"\1[REDACTED]\2"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"((?:re|sk|ghp|xoxb)_[A-Za-z0-9_\-]{8,})", re.IGNORECASE), "[REDACTED_KEY]"),
    (re.compile(r"(bot\d+:[A-Za-z0-9_\-]{12,})", re.IGNORECASE), "[REDACTED_BOT_TOKEN]"),
    (
        re.compile(
            r"((?:password|secret|token|api_key|private_key)\s*[=:]\s*)([^\s,;'\"]+)",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
]


def set_request_id(request_id: str) -> Any:
    return _REQUEST_ID_CTX.set(request_id or "-")


def reset_request_id(token: Any) -> None:
    try:
        _REQUEST_ID_CTX.reset(token)
    except Exception:
        pass


def get_request_id() -> str:
    return _REQUEST_ID_CTX.get("-")


def redact_sensitive_text(message: str) -> str:
    cleaned = str(message or "")
    for pattern, repl in _SENSITIVE_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


class _SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        try:
            rendered = record.getMessage()
            redacted = redact_sensitive_text(rendered)
            if redacted != rendered:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True


class _JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", get_request_id()),
            "message": redact_sensitive_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


class _TextLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        rid = getattr(record, "request_id", get_request_id())
        msg = redact_sensitive_text(record.getMessage())
        base = f"{ts} [{record.levelname}] [{record.name}] [req={rid}] {msg}"
        if record.exc_info:
            base += "\n" + redact_sensitive_text(self.formatException(record.exc_info))
        return base


class _SafeStreamHandler(logging.StreamHandler):
    def emit(self, record: logging.LogRecord) -> None:
        if getattr(self.stream, "closed", False):
            return
        try:
            super().emit(record)
        except ValueError:
            # Ignore closed stdio streams during interpreter shutdown / test teardown
            pass


def configure_logging(log_level: str = "INFO", log_format: str = "text") -> None:
    root = logging.getLogger()
    level = getattr(logging, (log_level or "INFO").upper(), logging.INFO)
    root.setLevel(level)

    fmt_key = (log_format or "text").strip().lower()
    formatter: logging.Formatter = _JsonLogFormatter() if fmt_key == "json" else _TextLogFormatter()
    redactor = _SecretRedactingFilter()

    if not root.handlers:
        handler = _SafeStreamHandler()
        handler.setFormatter(formatter)
        handler.addFilter(redactor)
        root.addHandler(handler)
    else:
        for handler in root.handlers:
            handler.setFormatter(formatter)
            has_filter = any(isinstance(f, _SecretRedactingFilter) for f in handler.filters)
            if not has_filter:
                handler.addFilter(redactor)
