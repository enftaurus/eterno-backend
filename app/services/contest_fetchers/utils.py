import time
import base64
import hashlib
import hmac
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import List, Dict, Any
from loguru import logger

URL = "https://backend-2.tle-eliminators.com/public/contest-calendar/calendar-data"
METHOD = "POST"
TZ = ZoneInfo("Asia/Kolkata")
ENCODED_SECRET = "NDU5NjE5MTQ0Yzg3YTgwOGFlOGVlYTRmMDNkZDM1ZTRjZTVmZjEyNzUzYWQ4ZTQ0NzRiNjlmYTAyN2JkMmFjMA=="

def fetch_tle_contests(start_dt: datetime, end_dt: datetime) -> List[Dict[str, Any]]:
    """
    Fetches raw calendar contest data from the TLE Eliminators API.
    """
    # Ensure datetimes are localized to Asia/Kolkata
    start_dt_tz = start_dt.astimezone(TZ)
    end_dt_tz = end_dt.astimezone(TZ)
    today = datetime.now(TZ)
    timestamp = str(int(time.time()))

    start_date_str = start_dt_tz.isoformat(timespec="milliseconds")
    end_date_str = end_dt_tz.isoformat(timespec="milliseconds")

    payload = {
        "startDate": start_date_str,
        "endDate": end_date_str,
        "filters": {
            "contestDivisionTypes": [],
            "eventTypesToDisplay": {
                "courseModulesAndInternalContests": False,
                "globalContests": True
            }
        },
        "userCalendarConfigurationStatus": {
            "isCalendarAccessibleToUser": True,
            "isCalendarConfigured": True,
            "calendarFilters": {
                "contestDivisionTypes": [],
                "eventTypesToDisplay": {
                    "courseModulesAndInternalContests": False,
                    "globalContests": True
                }
            }
        },
        "courseUrlIdentifier": None
    }

    # Generate Signature
    path = URL.replace("https://backend-2.tle-eliminators.com", "").split("?")[0].rstrip("/").lower()
    message = f"{METHOD}:{path}:{timestamp}"

    # Decode and reverse secret
    secret = base64.b64decode(ENCODED_SECRET).decode("utf-8")[::-1]

    signature = hmac.new(
        secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    headers = {
        "Content-Type": "application/json",
        "Origin": "https://www.tle-eliminators.com",
        "Referer": "https://www.tle-eliminators.com/",
        "Accept": "application/json",
        "x-timezone": "Asia/Kolkata",
        "x-local-date": today.strftime("%Y-%m-%d"),
        "x-timestamp": timestamp,
        "x-signature": signature,
    }

    try:
        logger.info(f"Sending POST request to TLE API for period {start_date_str} to {end_date_str}...")
        response = requests.post(URL, json=payload, headers=headers, timeout=20)
        response.raise_for_status()
        data = response.json()
        contests = data.get("calendarData", [])
        logger.info(f"Successfully fetched {len(contests)} raw contests from TLE API.")
        return contests
    except Exception as e:
        logger.error(f"Error fetching from TLE API: {e}")
        raise e
