"""
GetAgent Playbook Adapter.
VERITAS observes only — no execution, no order placement.
"""
import json
import os
import ssl
import urllib.request
import urllib.error

API_KEY     = os.environ.get("GETAGENT_API_KEY", "")
PLAYBOOK_ID = os.environ.get("GETAGENT_PLAYBOOK_ID", "")
BASE_URL    = os.environ.get("GETAGENT_BASE_URL", "https://api.bitget.com")

_SSL = ssl.create_default_context()
_SSL.check_hostname = False
_SSL.verify_mode    = ssl.CERT_NONE


def _fetch(path: str) -> dict | list:
    """Always sends ACCESS-KEY — the list endpoint requires auth."""
    url     = f"{BASE_URL}{path}"
    headers = {}
    if API_KEY:
        headers["ACCESS-KEY"] = API_KEY
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15, context=_SSL) as resp:
        body = json.loads(resp.read())

    # Unwrap GetAgent envelope: {"code":"200","data":{"items":[...]}}
    if isinstance(body, dict) and "data" in body:
        data = body["data"]
        if isinstance(data, dict) and "items" in data:
            return data["items"]
        return data
    return body


def fetch_playbook_data() -> dict:
    """
    Fetch this user's GetAgent playbook.
    Always uses AUTH — the API requires it even for listing.
    Searches by strategy_id from GETAGENT_PLAYBOOK_ID env var.
    """
    if not PLAYBOOK_ID:
        raise RuntimeError("GETAGENT_PLAYBOOK_ID not configured")

    # Fetch list (auth required) and find the matching playbook
    items = _fetch("/api/v1/playbook/list")

    if isinstance(items, list):
        for p in items:
            if (p.get("strategy_id") == PLAYBOOK_ID
                    or p.get("version_id") == PLAYBOOK_ID
                    or p.get("name") == PLAYBOOK_ID):
                return p

    raise RuntimeError(f"Playbook {PLAYBOOK_ID!r} not found in GetAgent list")


def is_configured() -> bool:
    return bool(PLAYBOOK_ID and API_KEY)
