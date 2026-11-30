import json
import os
from datetime import datetime, timezone, timedelta
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError


MONITOR_URL = os.environ.get(
    "MONITOR_URL",
    "https://atticladderph.com"
)

MONITORING_INTERVAL_MINUTES = 5

DYNAMODB_TABLE = os.environ.get(
    "DYNAMODB_TABLE",
    "alph-cloud-monitor-dev-history"
)


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def json_response(status_code, data):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
        "body": json.dumps(data, cls=DecimalEncoder),
    }


def health_check():
    return json_response(200, {
        "service": "ALPH Cloud Monitor Dashboard",
        "status": "healthy",
        "website": MONITOR_URL,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


def get_latest_status():
    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(DYNAMODB_TABLE)

    response = table.query(
        KeyConditionExpression=Key("url").eq(MONITOR_URL),
        ScanIndexForward=False,
        Limit=1,
        ConsistentRead=True,
    )

    items = response.get("Items", [])
    return items[0] if items else None


def status_endpoint():
    try:
        result = get_latest_status()
    except (BotoCoreError, ClientError) as exc:
        print(json.dumps({
            "event": "dashboard_database_error",
            "error_type": type(exc).__name__,
        }))
        return json_response(503, {
            "error": "Monitoring data unavailable"
        })

    if result is None:
        return json_response(200, {
            "website": MONITOR_URL,
            "status": "UNKNOWN",
            "message": "No monitoring records available"
        })

    recorded_at = datetime.fromisoformat(result["timestamp"])
    age_seconds = max(
        0,
        (datetime.now(timezone.utc) - recorded_at).total_seconds()
    )

    stale = age_seconds > MONITORING_INTERVAL_MINUTES * 60 * 2

    return json_response(200, {
        "website": MONITOR_URL,
        "status": "UNKNOWN" if stale else result["status"],
        "last_recorded_status": result["status"],
        "status_code": result.get("status_code"),
        "response_time_ms": result.get("response_time_ms"),
        "timestamp": result["timestamp"],
        "data_age_seconds": round(age_seconds),
        "stale": stale,
        "monitoring_interval_minutes": MONITORING_INTERVAL_MINUTES,
    })


PERIODS = {
    "24h": 1,
    "7d": 7,
    "30d": 30,
}


def get_monitoring_history(period):
    if period not in PERIODS:
        raise ValueError("Invalid monitoring period")

    now = datetime.now(timezone.utc)
    start = now - timedelta(days=PERIODS[period])

    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(DYNAMODB_TABLE)

    params = {
        "KeyConditionExpression": (
            Key("url").eq(MONITOR_URL)
            & Key("timestamp").between(
                start.isoformat(),
                now.isoformat()
            )
        ),
        "ScanIndexForward": True,
    }

    records = []

    while True:
        response = table.query(**params)
        records.extend(response.get("Items", []))

        last_key = response.get("LastEvaluatedKey")

        if not last_key:
            break

        params["ExclusiveStartKey"] = last_key

    return records


def calculate_statistics(records, period):
    if period not in PERIODS:
        raise ValueError("Invalid monitoring period")

    expected_checks = (
        PERIODS[period] * 24 * 60
        // MONITORING_INTERVAL_MINUTES
    )

    successful = [
        record for record in records
        if record.get("status") == "UP"
    ]

    failed = [
        record for record in records
        if record.get("status") == "DOWN"
    ]

    total_checks = len(successful) + len(failed)

    response_times = [
        float(record["response_time_ms"])
        for record in successful
        if record.get("response_time_ms") is not None
    ]

    interval_seconds = MONITORING_INTERVAL_MINUTES * 60

    occupied_windows = {
        int(datetime.fromisoformat(record["timestamp"]).timestamp())
        // interval_seconds
        for record in successful + failed
    }

    availability = (
        round(len(successful) / total_checks * 100, 2)
        if total_checks else None
    )

    coverage = round(
        min(len(occupied_windows) / expected_checks, 1) * 100,
        2
    )

    return {
        "website": MONITOR_URL,
        "period": period,
        "uptime_percentage": availability,
        "average_response_ms": (
            round(sum(response_times) / len(response_times), 2)
            if response_times else None
        ),
        "minimum_response_ms": (
            round(min(response_times), 2)
            if response_times else None
        ),
        "maximum_response_ms": (
            round(max(response_times), 2)
            if response_times else None
        ),
        "expected_checks": expected_checks,
        "total_checks": total_checks,
        "successful_checks": len(successful),
        "failed_checks": len(failed),
        "occupied_monitoring_windows": len(occupied_windows),
        "monitoring_coverage_percentage": coverage,
        "monitoring_interval_minutes": MONITORING_INTERVAL_MINUTES,
    }


def summary_endpoint(event):
    params = event.get("queryStringParameters") or {}
    period = params.get("period", "24h")

    if period not in PERIODS:
        return json_response(400, {
            "error": "Invalid monitoring period",
            "allowed_periods": list(PERIODS),
        })

    try:
        records = get_monitoring_history(period)
        statistics = calculate_statistics(records, period)

    except (BotoCoreError, ClientError) as exc:
        print(json.dumps({
            "event": "dashboard_summary_error",
            "error_type": type(exc).__name__,
        }))

        return json_response(503, {
            "error": "Monitoring data unavailable"
        })

    return json_response(200, statistics)


def history_endpoint(event):
    params = event.get("queryStringParameters") or {}
    period = params.get("period", "24h")

    if period not in PERIODS:
        return json_response(400, {
            "error": "Invalid monitoring period",
            "allowed_periods": list(PERIODS),
        })

    try:
        limit = int(params.get("limit", "288"))

        if not 1 <= limit <= 500:
            raise ValueError

    except (ValueError, TypeError):
        return json_response(400, {
            "error": "Limit must be an integer between 1 and 500"
        })

    try:
        records = get_monitoring_history(period)

    except (BotoCoreError, ClientError) as exc:
        print(json.dumps({
            "event": "dashboard_history_error",
            "error_type": type(exc).__name__,
        }))

        return json_response(503, {
            "error": "Monitoring data unavailable"
        })

    selected = records[-limit:]

    history = [
        {
            "timestamp": record["timestamp"],
            "status": record["status"],
            "status_code": record.get("status_code"),
            "response_time_ms": record.get("response_time_ms"),
        }
        for record in selected
    ]

    return json_response(200, {
        "website": MONITOR_URL,
        "period": period,
        "total_records": len(records),
        "returned_records": len(history),
        "truncated": len(records) > limit,
        "history": history,
    })



CHART_INTERVALS = {
    "24h": 5,
    "7d": 30,
    "30d": 120,
}


def aggregate_history(records, period):
    if period not in CHART_INTERVALS:
        raise ValueError("Invalid monitoring period")

    interval_minutes = CHART_INTERVALS[period]
    interval_seconds = interval_minutes * 60

    buckets = {}

    for record in records:
        timestamp = datetime.fromisoformat(
            record["timestamp"]
        )

        bucket_id = (
            int(timestamp.timestamp()) // interval_seconds
        ) * interval_seconds

        if bucket_id not in buckets:
            buckets[bucket_id] = {
                "successful_checks": 0,
                "failed_checks": 0,
                "response_times": [],
            }

        bucket = buckets[bucket_id]

        if record["status"] == "UP":
            bucket["successful_checks"] += 1

            if record.get("response_time_ms") is not None:
                bucket["response_times"].append(
                    float(record["response_time_ms"])
                )

        elif record["status"] == "DOWN":
            bucket["failed_checks"] += 1

    results = []

    for bucket_id in sorted(buckets):
        bucket = buckets[bucket_id]
        values = bucket["response_times"]

        results.append({
            "timestamp": datetime.fromtimestamp(
                bucket_id, timezone.utc
            ).isoformat(),
            "successful_checks": bucket["successful_checks"],
            "failed_checks": bucket["failed_checks"],
            "average_response_ms": (
                round(sum(values) / len(values), 2)
                if values else None
            ),
            "minimum_response_ms": (
                round(min(values), 2)
                if values else None
            ),
            "maximum_response_ms": (
                round(max(values), 2)
                if values else None
            ),
        })

    return {
        "period": period,
        "interval_minutes": interval_minutes,
        "total_buckets": len(results),
        "buckets": results,
    }



def chart_endpoint(event):
    params = event.get("queryStringParameters") or {}
    period = params.get("period", "24h")

    if period not in CHART_INTERVALS:
        return json_response(400, {
            "error": "Invalid monitoring period",
            "allowed_periods": list(CHART_INTERVALS),
        })

    try:
        records = get_monitoring_history(period)
        result = aggregate_history(records, period)

    except (BotoCoreError, ClientError) as exc:
        print(json.dumps({
            "event": "dashboard_chart_error",
            "error_type": type(exc).__name__,
        }))

        return json_response(503, {
            "error": "Monitoring data unavailable"
        })

    result["website"] = MONITOR_URL
    result["total_records"] = len(records)

    return json_response(200, result)



def dashboard_endpoint(event):
    params = event.get("queryStringParameters") or {}
    period = params.get("period", "24h")

    if period not in PERIODS:
        return json_response(400, {
            "error": "Invalid monitoring period",
            "allowed_periods": list(PERIODS),
        })

    try:
        records = get_monitoring_history(period)

        status_response = status_endpoint()

        if status_response["statusCode"] != 200:
            return status_response

        status = json.loads(status_response["body"])

        summary = calculate_statistics(records, period)

        chart = aggregate_history(records, period)
        chart["website"] = MONITOR_URL
        chart["total_records"] = len(records)

        recent_records = records[-15:]

        history = {
            "website": MONITOR_URL,
            "period": period,
            "total_records": len(records),
            "returned_records": len(recent_records),
            "truncated": len(records) > 15,
            "history": [
                {
                    "timestamp": record["timestamp"],
                    "status": record["status"],
                    "status_code": record.get("status_code"),
                    "response_time_ms": record.get(
                        "response_time_ms"
                    ),
                }
                for record in recent_records
            ],
        }

    except (BotoCoreError, ClientError) as exc:
        print(json.dumps({
            "event": "dashboard_consolidated_error",
            "error_type": type(exc).__name__,
        }))

        return json_response(503, {
            "error": "Monitoring data unavailable"
        })

    return json_response(200, {
        "website": MONITOR_URL,
        "period": period,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": status,
        "summary": summary,
        "history": history,
        "chart": chart,
    })


def lambda_handler(event, context):
    path = event.get("rawPath", "/")
    method = (
        event.get("requestContext", {})
        .get("http", {})
        .get("method", "GET")
    )

    if method != "GET":
        return json_response(405, {
            "error": "Method not allowed"
        })

    if path == "/health":
        return health_check()

    if path == "/api/status":
        return status_endpoint()

    if path == "/api/summary":
        return summary_endpoint(event)

    if path == "/api/history":
        return history_endpoint(event)

    if path == "/api/chart":
        return chart_endpoint(event)

    if path == "/api/dashboard":
        return dashboard_endpoint(event)

    if path == "/browser/api/dashboard":
        jwt = (
            event.get("requestContext", {})
            .get("authorizer", {})
            .get("jwt", {})
        )

        claims = jwt.get("claims", {})
        scopes = claims.get("scope", "").split()

        if claims.get("token_use") != "access":
            return json_response(401, {
                "error": "Access token required"
            })

        if "alph-monitor/read" not in scopes:
            return json_response(403, {
                "error": "Insufficient authorization scope"
            })

        return dashboard_endpoint(event)

    return json_response(404, {
        "error": "Endpoint not found"
    })
