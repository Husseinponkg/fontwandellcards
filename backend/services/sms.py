import os
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def get_balance() -> dict:
    base_url = (os.getenv("NEXTSMS_BASE_URL") or os.getenv("NEXTSMS_API") or "https://messaging-service.co.tz").rstrip("/")
    token = os.getenv("NEXTSMS_API_TOKEN") or os.getenv("NEXTSMS_TOKEN")
    fallback = {
        "sms_balance": 0,
        "currency": "TZS",
        "source": "nextsms_unavailable",
    }

    if not token:
        print("NextSMS balance skipped: missing NEXTSMS_API_TOKEN/NEXTSMS_TOKEN")
        return fallback

    url = f"{base_url}/api/v2/balance"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            print(f"NextSMS balance unexpected payload: {type(data).__name__}")
            return fallback
        if "sms_balance" not in data:
            data["sms_balance"] = 0
        data.setdefault("source", "nextsms")
        print("SMS Balance:", data.get("sms_balance"))
        return data
    except requests.exceptions.HTTPError as e:
        print(f"NextSMS HTTP error: {e}")
    except requests.exceptions.RequestException as e:
        print(f"NextSMS request failed: {e}")
    except ValueError as e:
        print(f"NextSMS invalid JSON: {e}")

    return fallback

