import json
import time
import statistics

from concurrent.futures import ThreadPoolExecutor
from test_dashboard_api import signed_get


ITERATIONS = 5
PERIODS = ["24h", "7d", "30d"]


def request(path):
    code, data = signed_get(path)

    if code != 200:
        raise RuntimeError(
            f"{path}: HTTP {code}: {data}"
        )

    return data


def benchmark_original(period):
    paths = [
        "/api/status",
        f"/api/summary?period={period}",
        f"/api/history?period={period}&limit=15",
        f"/api/chart?period={period}",
    ]

    start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(request, paths))

    elapsed = (time.perf_counter() - start) * 1000

    size = sum(
        len(json.dumps(data).encode("utf-8"))
        for data in results
    )

    return elapsed, size


def benchmark_consolidated(period):
    start = time.perf_counter()

    data = request(
        f"/api/dashboard?period={period}"
    )

    elapsed = (time.perf_counter() - start) * 1000
    size = len(json.dumps(data).encode("utf-8"))

    return elapsed, size


def main():
    report = []

    for period in PERIODS:
        print(f"\nBenchmarking {period}...")

        # Warm up both implementations.
        benchmark_original(period)
        benchmark_consolidated(period)

        original = []
        consolidated = []

        for i in range(ITERATIONS):
            if i % 2 == 0:
                original.append(
                    benchmark_original(period)
                )
                consolidated.append(
                    benchmark_consolidated(period)
                )
            else:
                consolidated.append(
                    benchmark_consolidated(period)
                )
                original.append(
                    benchmark_original(period)
                )

            print(f"  Iteration {i + 1}: complete")
            time.sleep(1)

        old_ms = statistics.median(
            result[0] for result in original
        )

        new_ms = statistics.median(
            result[0] for result in consolidated
        )

        improvement = (
            (old_ms - new_ms) / old_ms * 100
        )

        result = {
            "period": period,
            "iterations": ITERATIONS,
            "original_median_ms": round(old_ms, 2),
            "consolidated_median_ms": round(new_ms, 2),
            "latency_improvement_pct": round(
                improvement, 2
            ),
            "original_payload_bytes": round(
                statistics.mean(r[1] for r in original)
            ),
            "consolidated_payload_bytes": round(
                statistics.mean(
                    r[1] for r in consolidated
                )
            ),
            "original_api_requests": 4,
            "consolidated_api_requests": 1,
            "api_request_reduction_pct": 75,
        }

        report.append(result)

    print("\nBENCHMARK RESULTS")
    print(json.dumps(report, indent=2))

    print("\nDASHBOARD_BENCHMARK_COMPLETED")


if __name__ == "__main__":
    main()
