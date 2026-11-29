import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key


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


def save_monitoring_result(result, table_name):
    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(table_name)

    item = result.copy()

    retention_days = int(
        os.environ.get("RETENTION_DAYS", "90")
    )

    recorded_at = datetime.fromisoformat(
        item["timestamp"]
    )

    item["expires_at"] = int(
        (recorded_at + timedelta(days=retention_days))
        .timestamp()
    )

    if item["response_time_ms"] is not None:
        item["response_time_ms"] = Decimal(
            str(item["response_time_ms"])
        )

    table.put_item(Item=item)



def get_previous_status(url, table_name):
    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(table_name)

    response = table.query(
        KeyConditionExpression=Key("url").eq(url),
        ScanIndexForward=False,
        Limit=1,
        ConsistentRead=True,
    )

    items = response.get("Items", [])

    if not items:
        return None

    return items[0].get("status")



def send_notification(result, topic_arn):
    sns = boto3.client("sns")

    status = result["status"]

    if status == "DOWN":
        subject = "[ALPH ALERT] Website DOWN"
    else:
        subject = "[ALPH RECOVERY] Website UP"

    message = "\n".join([
        "ALPH Cloud Monitor",
        "",
        f"Website: {result['url']}",
        f"Status: {status}",
        f"HTTP Status: {result['status_code']}",
        f"Response Time: {result['response_time_ms']} ms",
        f"Timestamp: {result['timestamp']}",
        f"Error: {result['error'] or 'None'}",
        "",
        "Automated notification from ALPH Cloud Monitor",
    ])

    response = sns.publish(
        TopicArn=topic_arn,
        Subject=subject,
        Message=message,
    )

    return response["MessageId"]



def should_send_notification(previous_status, current_status):
    if current_status == "DOWN":
        return previous_status in (None, "UP")

    if current_status == "UP":
        return previous_status == "DOWN"

    return False


def lambda_handler(event, context):
    url = os.environ.get(
        "MONITOR_URL",
        "https://atticladderph.com",
    )

    table_name = os.environ.get("DYNAMODB_TABLE")
    topic_arn = os.environ.get("SNS_TOPIC_ARN")

    result = check_website(url)

    print(json.dumps(result))

    if topic_arn and not table_name:
        raise RuntimeError(
            "SNS alerting requires DYNAMODB_TABLE"
        )

    if table_name:
        if topic_arn:
            previous_status = get_previous_status(
                url, table_name
            )

            current_status = result["status"]

            notify = should_send_notification(
                previous_status,
                current_status,
            )

            print(json.dumps({
                "event": "status_evaluation",
                "previous_status": previous_status,
                "current_status": current_status,
                "notification_required": notify,
            }))

            if notify:
                message_id = send_notification(
                    result, topic_arn
                )

                print(json.dumps({
                    "event": "notification_published",
                    "message_id": message_id,
                    "status": current_status,
                }))

        save_monitoring_result(result, table_name)

    return result


if __name__ == "__main__":
    lambda_handler({}, None)
