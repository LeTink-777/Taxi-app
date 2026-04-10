"""
Security event logger — writes to security.log (separate from the main log).

Usage:
    await log_security_event("unauthorized_access", tg_id, "tried to read order 42")
"""
import logging

_sec = logging.getLogger("taxi.security")
_sec.propagate = False
_sec.setLevel(logging.DEBUG)

_handler = logging.FileHandler("security.log", encoding="utf-8")
_handler.setFormatter(
    logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s")
)
_sec.addHandler(_handler)

_LEVELS = {
    "info":     logging.INFO,
    "warning":  logging.WARNING,
    "error":    logging.ERROR,
    "critical": logging.CRITICAL,
}


async def log_security_event(
    event_type: str,
    tg_id: int,
    details: str,
    severity: str = "warning",
) -> None:
    """
    Async-safe (runs synchronously inside an event loop — FileHandler is fast).

    event_type values:
        unauthorized_access  — attempt to access someone else's data
        rate_limit_exceeded  — too many requests
        invalid_data         — malformed / out-of-range input
        blocked_user_attempt — blocked user tried to act
    """
    level = _LEVELS.get(severity, logging.WARNING)
    _sec.log(level, "event=%-22s tg_id=%-12s | %s", event_type, tg_id, details)
