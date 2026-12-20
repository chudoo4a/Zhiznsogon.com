"""Session/lifecycle helpers (Stage 3.1)."""

from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy.orm import Session, sessionmaker

from core.error_handling import ErrorCodes, TravelError

_engine = None
_session_factory: sessionmaker | None = None


def set_session_factory(engine, session_factory: sessionmaker | None) -> None:
    global _engine, _session_factory
    _engine = engine
    _session_factory = session_factory


def get_engine():
    return _engine


def get_session_factory():
    return _session_factory


def SessionLocal() -> Session:
    """Create a raw DB session (caller must close)."""
    if _session_factory is None:
        raise TravelError(code=ErrorCodes.INTERNAL_ERROR, message="Database not initialized. Call init_db() first.", status=500)
    return _session_factory()


def get_session() -> Session:
    """Compat helper for scripts/tests. Prefer get_db()/SessionLocal()."""
    return SessionLocal()


def remove_session() -> None:
    """No-op compat (scoped sessions removed)."""
    return None


def run_after_commit(db: Session, fn, *args, **kwargs) -> None:
    """Register side effect to run only after a successful DB commit."""
    db.info.setdefault("after_commit", []).append((fn, args, kwargs))


def _run_after_commit_callbacks(db: Session) -> None:
    callbacks = db.info.pop("after_commit", [])
    for fn, args, kwargs in callbacks:
        try:
            fn(*args, **kwargs)
        except Exception:
            # Best-effort side effects; DB transaction already committed.
            pass


def commit_db(db: Session) -> None:
    """Explicit commit point. Runs after_commit callbacks only on success."""
    db.commit()
    _run_after_commit_callbacks(db)


def rollback_db(db: Session) -> None:
    db.rollback()
    db.info.pop("after_commit", None)


@contextmanager
def atomic(db: Session):
    """Explicit transaction boundary for request-scoped session."""
    try:
        yield db
        commit_db(db)
    except Exception:
        rollback_db(db)
        raise


def get_db():
    """FastAPI dependency: request-scoped session (legacy auto-commit during migration).

    New write endpoints should use get_db_tx()/atomic(); read endpoints may keep get_db().
    """
    if _session_factory is None:
        raise TravelError(
            code=ErrorCodes.INTERNAL_ERROR,
            message="Database not initialized. Call init_db() first.",
            status=500,
        )
    db = _session_factory()
    try:
        yield db
        # Legacy compat: auto-commit on success (slice A/B bridge).
        if db.in_transaction():
            commit_db(db)
    except Exception:
        rollback_db(db)
        raise
    finally:
        if db.in_transaction():
            db.rollback()
            db.info.pop("after_commit", None)
        db.close()


def get_db_tx():
    """FastAPI dependency for write/mixed endpoints: explicit tx boundary."""
    if _session_factory is None:
        raise TravelError(
            code=ErrorCodes.INTERNAL_ERROR,
            message="Database not initialized. Call init_db() first.",
            status=500,
        )
    db = _session_factory()
    try:
        with atomic(db):
            yield db
    finally:
        db.close()


@contextmanager
def _managed_session(db: Session | None = None):
    """Borrow request session or create an owned session.

    Owned sessions auto-commit on success. Request-scoped sessions flush on
    success (request lifecycle owns final commit/rollback).
    """
    if db is not None:
        try:
            yield db
            db.flush()
        except Exception:
            db.rollback()
            raise
        return
    session = SessionLocal()
    session.expire_on_commit = False
    try:
        yield session
        commit_db(session)
    except Exception:
        rollback_db(session)
        raise
    finally:
        session.close()


def _commit(db: Session | None, session: Session) -> None:
    # Compat shim during migration: explicit flush for callers that still call it.
    session.flush()
