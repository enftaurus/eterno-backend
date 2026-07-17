import time
import base64
import hashlib
import hmac
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# 1. Configuration & Secrets
URL = "https://backend-2.tle-eliminators.com/public/contest-calendar/calendar-data"
METHOD = "POST"
TZ = ZoneInfo("Asia/Kolkata")
ENCODED_SECRET = "NDU5NjE5MTQ0Yzg3YTgwOGFlOGVlYTRmMDNkZDM1ZTRjZTVmZjEyNzUzYWQ4ZTQ0NzRiNjlmYTAyN2JkMmFjMA=="

# 2. Time Setup
today = datetime.now(TZ)
timestamp = str(int(time.time()))

# Calculate dates and format them directly using the TZ info
start_date = (today - timedelta(days=20)).isoformat(timespec="milliseconds")
end_date = (today + timedelta(days=45)).isoformat(timespec="milliseconds")

# 3. Payload Construction
payload = {
    "startDate": start_date,
    "endDate": end_date,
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

# 4. Signature Generation (HMAC-SHA256)
path = URL.replace("https://backend-2.tle-eliminators.com", "").split("?")[0].rstrip("/").lower()
message = f"{METHOD}:{path}:{timestamp}"

# Decode base64, convert to string, and reverse it to get the actual secret
secret = base64.b64decode(ENCODED_SECRET).decode("utf-8")[::-1]

signature = hmac.new(
    secret.encode("utf-8"),
    message.encode("utf-8"),
    hashlib.sha256,
).hexdigest()

# 5. Request Execution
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
    response = requests.post(URL, json=payload, headers=headers,timeout=20)
    response.raise_for_status()  # Fails immediately on 4xx or 5xx errors
    
    data = response.json()
    contests = data.get("calendarData", [])
    
    print(f"Status: {response.status_code}")
    print(f"Keys Found: {list(data.keys())}")
    print(f"Contest Count: {len(contests)}\n")
    
    if contests:
        print("First Contest Details:")
        print(contests[0])
        import json
        print(json.dumps(contests,indent=2))
        
except requests.exceptions.RequestException as e:
    print(f"Request failed: {e}")
    if e.response is not None:
        print(f"Response Body: {e.response.text}")