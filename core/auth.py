# stores token in memory — no disk persistence for security
_token: str | None = None
_user: dict | None = None


def set_auth(token: str, user: dict):
    global _token, _user
    _token = token
    _user = user


def get_token() -> str | None:
    return _token


def get_user() -> dict | None:
    return _user


def clear_auth():
    global _token, _user
    _token = None
    _user = None


def is_authenticated() -> bool:
    return _token is not None