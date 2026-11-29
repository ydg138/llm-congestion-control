"""E6 원본과 고정 지연 모델 비교. 실행: python -m scripts.validate_e6_calibration 측정폴더."""
import argparse
import asyncio
import csv
import json
from dataclasses import replace
from pathlib import Path
from statistics import linear_regression, mean, median
from time import perf_counter

from aiohttp import ClientSession
from aiohttp.test_utils import TestServer
from server.config import ServerConfig
from server.model import LLMModel
from server.mock_llm import create_app


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


async def replay(config, probes, output):
    """각 원본 요청의 실제 출력 길이를 고정하여 순차 HTTP 실행. 대기열 효과는 제외."""
    results = []
    for label, coefficient in [("before", 0.0001), ("after", config.input_token_seconds)]:
        for index, row in enumerate(probes):
            count = int(row["output_tokens"])
            cfg = replace(config, input_token_seconds=coefficient,
                          output_min=count, output_max=count)
            plan = LLMModel(cfg.model()).plan(row["workload_id"], int(row["input_tokens"]), count)
            async with TestServer(create_app(config=cfg)) as server:
                async with ClientSession() as session:
                    started = perf_counter()
                    async with session.post(server.make_url("/generate"), json={
                        "request_id": f"{label}-{index}", "agent_id": "calibration",
                        "workload_id": row["workload_id"], "input_tokens": int(row["input_tokens"]),
                        "max_output_tokens": count,
                    }) as response:
                        body = await response.json()
                        assert response.status == 200, body
                    elapsed = perf_counter() - started
                    async with session.get(server.make_url("/stats")) as response:
                        stats = await response.json()
                    assert body["output_tokens"] == count
                    assert stats["completed"] == 1 and stats["output_tokens_consumed"] == count
                    assert stats["input_tokens_consumed"] == int(row["input_tokens"])
                    results.append(dict(variant=label, input_tokens=row["input_tokens"],
                        workload_id=row["workload_id"], output_tokens=count,
                        planned_seconds=plan.total_seconds, mock_http_seconds=elapsed,
                        real_http_seconds=float(row["total_seconds"]),
                        mock_ttft_seconds=body["ttft_seconds"],
                        real_ttft_seconds=float(row["ttft_seconds"])))
    write_csv(output / "http_replay.csv", results)
    return {label: {"requests": len(part),
            "http_total_mae_seconds": mean(abs(r["mock_http_seconds"]-r["real_http_seconds"]) for r in part),
            "ttft_mae_seconds": mean(abs(r["mock_ttft_seconds"]-r["real_ttft_seconds"]) for r in part)}
            for label in ("before", "after")
            for part in [[r for r in results if r["variant"] == label]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurement", type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/e6_calibration_validation"))
    parser.add_argument("--http", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    config = ServerConfig(**json.loads(Path("examples/e6_calibrated/e6_measure.json").read_text())).validate()
    relay = [r for p in (args.measurement / "server").glob("relay_requests_*.csv") for r in read_csv(p)]
    probes = [r for p in args.measurement.glob("probe_*.csv") for r in read_csv(p)]
    assert len(probes) == 20 and len(relay) == 23
    assert all(r["status"] == "200" for r in relay + probes)
    index = {(r["run_id"], r["workload_id"], r["input_tokens"]): r for r in relay}
    assert len(index) == len(relay), "중복 측정 행"
    for probe in probes:
        original = index[(probe["server_run_id"], probe["workload_id"], probe["input_tokens"])]
        assert probe["output_tokens"] == original["output_tokens"]
        assert abs(float(probe["server_prefill_seconds"])-float(original["prefill_seconds"])) < 1e-9
    groups = []
    for size in sorted({int(r["input_tokens"]) for r in relay}):
        part = [r for r in relay if int(r["input_tokens"]) == size]
        groups.append(dict(input_tokens=size, count=len(part),
            actual_tokens=median(int(r["prompt_eval_count"]) for r in part),
            prefill_seconds=median(float(r["prefill_seconds"]) for r in part)))
    slope, intercept = linear_regression([r["actual_tokens"] for r in groups],
                                         [r["prefill_seconds"] for r in groups])
    comparison = []
    for row in probes:
        n, count = int(row["input_tokens"]), int(row["output_tokens"])
        for label, coefficient in [("before", .0001), ("after", config.input_token_seconds)]:
            cfg = replace(config, input_token_seconds=coefficient, output_min=count, output_max=count)
            plan = LLMModel(cfg.model()).plan(row["workload_id"], n, count)
            comparison.append(dict(variant=label, input_tokens=n, output_tokens=count,
                predicted_ttft=plan.prefill_seconds, observed_ttft=float(row["ttft_seconds"]),
                predicted_total=plan.total_seconds, observed_total=float(row["total_seconds"])))
    write_csv(args.output / "model_comparison.csv", comparison)
    write_csv(args.output / "prefill_groups.csv", groups)
    report = {"fit_includes_warmup": True, "validation_excludes_warmup": True,
              "independent_holdout": False, "slope": slope, "intercept": intercept,
              "applied_slope": config.input_token_seconds, "metrics": {}}
    for label in ("before", "after"):
        part = [r for r in comparison if r["variant"] == label]
        report["metrics"][label] = {metric + "_mae_seconds": mean(
            abs(r["predicted_"+metric]-r["observed_"+metric]) for r in part)
            for metric in ("ttft", "total")}
    if args.http:
        report["http"] = asyncio.run(replay(config, probes, args.output))
    (args.output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
