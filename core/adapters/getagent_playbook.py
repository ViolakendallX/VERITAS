"""
GetAgent Playbook Adapter.
Fetches a single playbook's performance data from GetAgent.
VERITAS only reads — no execution, no order placement.
"""
import json
import os
import ssl
import urllib.request

API_KEY     = os.environ.get("GETAGENT_API_KEY", "")
PLAYBOOK_ID = os.environ.get("GETAGENT_PLAYBOOK_ID", "")
BASE_URL    = os.environ.get("GETAGENT_BASE_URL", "https://api.bitget.com")

_SSL = ssl.create_default_context()
_SSL.check_hostname = False
_SSL.verify_mode    = ssl.CERT_NONE


def _get(path: str, auth: bool = False) -> dict | list:
    url = f"{BASE_URL}{path}"
    headers = {}
    if auth and API_KEY:
        headers["ACCESS-KEY"] = API_KEY
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15, context=_SSL) as resp:
        body = json.loads(resp.read())
    # Unwrap GetAgent envelope: {"code":"200","data":{"items":[...]}}
    if isinstance(body, dict):
        if "data" in body:
            data = body["data"]
            if isinstance(data, dict) and "items" in data:
                return data["items"]
            return data
    return body


def fetch_playbook_data() -> dict:
    """
    Fetch performance data for the configured playbook.
    Falls back to list-and-filter if a direct detail endpoint isn't available.
    Returns raw API response — call normalize() before using in trust engine.
    """
    if not PLAYBOOK_ID:
        raise RuntimeError("GETAGENT_PLAYBOOK_ID environment variable not set")

    # Try direct detail endpoint first
    try:
        return _get(f"/api/v1/playbook/{PLAYBOOK_ID}", auth=bool(API_KEY))
    except Exception:
        pass

    # Fall back to list + filter by id or name
    playbooks = _get("/api/v1/playbook/list")
    if isinstance(playbooks, list):
        match = next(
            (p for p in playbooks
             if p.get("strategy_id") == PLAYBOOK_ID
             or p.get("name") == PLAYBOOK_ID
             or p.get("version_id") == PLAYBOOK_ID),
            None,
        )
        if match:
            return match

    raise RuntimeError(f"Playbook '{PLAYBOOK_ID}' not found in GetAgent")


def is_configured() -> bool:
    """Check if credentials are set — used to gate the monitor endpoint."""
    return bool(PLAYBOOK_ID)
