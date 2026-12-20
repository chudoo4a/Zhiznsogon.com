"""Session/lifecycle entrypoints (transitional re-exports)."""
from core.database import (  # noqa: F401
    SessionLocal,
    get_db,
    get_session,
    init_db,
    remove_session,
    _managed_session,
    _commit,
)
