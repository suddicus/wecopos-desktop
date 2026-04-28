import requests
from core.config import API_BASE_URL
from core import auth


def _headers() -> dict:
    token = auth.get_token()
    return {"Authorization": f"Bearer {token}"} if token else {}


def post(endpoint: str, data: dict, authenticated: bool = True) -> dict:
    headers = _headers() if authenticated else {}
    response = requests.post(f"{API_BASE_URL}{endpoint}", json=data, headers=headers)
    response.raise_for_status()
    return response.json()


def get(endpoint: str, params: dict = None) -> dict:
    response = requests.get(f"{API_BASE_URL}{endpoint}", headers=_headers(), params=params)
    response.raise_for_status()
    return response.json()


def patch(endpoint: str, data: dict) -> dict:
    response = requests.patch(f"{API_BASE_URL}{endpoint}", json=data, headers=_headers())
    response.raise_for_status()
    return response.json()


def delete(endpoint: str) -> None:
    response = requests.delete(f"{API_BASE_URL}{endpoint}", headers=_headers())
    response.raise_for_status()