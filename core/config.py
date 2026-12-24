import os


def env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.lower() in ("1", "true", "yes", "on")


def public_read_enabled() -> bool:
    # Stage 5: anonymous public read is disabled by default.
    return env_bool("TRAVEL_PUBLIC_READ_ENABLED", False)


def rate_limit_enabled() -> bool:
    return env_bool("TRAVEL_RATE_LIMIT_ENABLED", True)


def rate_limit_per_minute() -> int:
    try:
        return max(10, int(os.getenv("TRAVEL_RATE_LIMIT_PER_MINUTE", "120")))
    except Exception:
        return 120


def location_rate_limit_per_minute() -> int:
    """Per-user write rate limit for /location/batch (0 disables)."""
    try:
        return max(0, int(os.getenv("TRAVEL_LOCATION_RATE_LIMIT_PER_MINUTE", "60")))
    except Exception:
        return 60
