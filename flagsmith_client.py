import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_TOKEN = os.getenv("FLAGSMITH_API_TOKEN")
PROJECT_ID = os.getenv("FLAGSMITH_PROJECT_ID", "56552")
HOST = "api." + "flagsmith.com"
BASE_URL = f"https://{HOST}/api/v1"

HEADERS = {
    "Authorization": f"Token {API_TOKEN}",
    "Content-Type": "application/json",
}

def get_environments():
    url = f"{BASE_URL}/environments/?project={PROJECT_ID}"
    res = requests.get(url, headers=HEADERS, timeout=10)
    res.raise_for_status()
    return res.json().get("results", [])

def get_environment_by_name(env_name: str):
    for env in get_environments():
        if env["name"].lower() == env_name.lower():
            return env
    return None

def get_features():
    url = f"{BASE_URL}/projects/{PROJECT_ID}/features/"
    res = requests.get(url, headers=HEADERS, timeout=10)
    res.raise_for_status()
    return res.json().get("results", [])

def get_feature_by_name(feature_name: str):
    for f in get_features():
        if f["name"].lower() == feature_name.lower():
            return f
    return None

def get_environment_feature_state(env_api_key: str, feature_id: int):
    url = f"{BASE_URL}/environments/{env_api_key}/featurestates/?feature={feature_id}"
    res = requests.get(url, headers=HEADERS, timeout=10)
    res.raise_for_status()
    results = res.json().get("results", [])
    return results[0] if results else None

def create_feature(feature_name: str, description: str = "Created via FlagGate AI"):
    url = f"{BASE_URL}/projects/{PROJECT_ID}/features/"
    payload = {
        "name": feature_name,
        "description": description,
        "default_enabled": False,
        "type": "STANDARD",
    }
    res = requests.post(url, json=payload, headers=HEADERS, timeout=10)
    res.raise_for_status()
    return res.json()

def update_feature_state(env_api_key: str, feature_id: int, feature_state_id: int, enabled: bool, feature_state_value=None):
    env = next((e for e in get_environments() if e["api_key"] == env_api_key), None)
    env_id = env["id"] if env else 120974

    # Flagsmith Feature Versioning v2 workflow
    ver_url = f"{BASE_URL}/environments/{env_id}/features/{feature_id}/versions/"
    ver_res = requests.post(ver_url, json={}, headers=HEADERS, timeout=10)
    if ver_res.ok:
        version_uuid = ver_res.json()["uuid"]
        fs_list_url = f"{BASE_URL}/environments/{env_id}/features/{feature_id}/versions/{version_uuid}/featurestates/"
        fs_data = requests.get(fs_list_url, headers=HEADERS, timeout=10).json()
        states = fs_data if isinstance(fs_data, list) else fs_data.get("results", [])
        target_fs = next((s for s in states if not s.get("feature_segment")), states[0])
        patch_url = f"{fs_list_url}{target_fs['id']}/"
        patch_payload = {"enabled": enabled}
        if feature_state_value is not None:
            patch_payload["feature_state_value"] = {
                "type": "unicode",
                "string_value": str(feature_state_value),
            }
        requests.patch(patch_url, json=patch_payload, headers=HEADERS, timeout=10).raise_for_status()
        pub_url = f"{BASE_URL}/environments/{env_id}/features/{feature_id}/versions/{version_uuid}/publish/"
        requests.post(pub_url, json={}, headers=HEADERS, timeout=10).raise_for_status()
        return get_environment_feature_state(env_api_key, feature_id)

    # Fallback for v1 environments
    url = f"{BASE_URL}/environments/{env_api_key}/featurestates/{feature_state_id}/"
    payload = {"enabled": enabled}
    if feature_state_value is not None:
        payload["feature_state_value"] = str(feature_state_value)
    res = requests.patch(url, json=payload, headers=HEADERS, timeout=10)
    res.raise_for_status()
    return res.json()
