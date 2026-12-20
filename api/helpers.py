from core.database import UserModel


def resolve_user_names(user_ids: set[str], db) -> dict[str, str]:
    if not user_ids:
        return {}
    users = db.query(UserModel).filter(UserModel.id.in_(list(user_ids))).all()
    return {u.id: (u.display_name or u.username) for u in users}
