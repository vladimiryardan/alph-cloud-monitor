import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone


def check_website(url, timeout=10):
    start = time.perf_counter()

    result = {
        "url": url,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "DOWN",
        "status_code": None,
        "response_time_ms": None,
        "error": None,
    }

    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "ALPH-Cloud-Monitor/1.0"
            },
        )

        with urllib.request.urlopen(
            request, timeout=timeout
        ) as response:
            result["status_code"] = response.status
            result["status"] = (
                "UP" if 200 <= response.status < 300
                else "DOWN"
            )

    except urllib.error.HTTPError as error:
        result["status_code"] = error.code
        result["error"] = str(error)

    except (urllib.error.URLError, TimeoutError) as error:
        result["error"] = str(error)

    finally:
        result["response_time_ms"] = round(
            (time.perf_counter() - start) * 1000, 2
        )

    return result


def lambda_handler(event, context):
    url = os.environ.get(
        "MONITOR_URL",
        "https://atticladderph.com",
    )

    result = check_website(url)

    print(json.dumps(result))

    return result


if __name__ == "__main__":
    lambda_handler({}, None)
