from core.database import UserModel, get_session


def resolve_user_names(user_ids: set[str]) -> dict[str, str]:
    if not user_ids:
        return {}
    users = get_session().query(UserModel).filter(UserModel.id.in_(list(user_ids))).all()
    return {u.id: (u.display_name or u.username) for u in users}
