"""E4·E6의 실행별 지표와 조건별 통계표를 생성한다."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

from analysis.metrics import calculate, iter_runs


def analyze(folder):
    """실행별 공정성 지표를 계산한다."""
    return [
        {
            "exp": run["exp"],
            "controller": run["controller"],
            "seed": run["seed"],
            **calculate(rows),
        }
        for run, rows in iter_runs(folder)
    ]


def summarize(records):
    """조건별 평균·표본 표준편차·최솟값·최댓값을 계산한다."""
    groups = defaultdict(list)

    for row in records:
        groups[(row["exp"], row["controller"])].append(row)

    result = []

    for (exp, controller), rows in sorted(groups.items()):
        summary = {
            "exp": exp,
            "controller": controller,
            "n": len(rows),
        }

        for metric in ("request_jain", "token_jain", "heavy_share"):
            values = [r[metric] for r in rows]
            summary[f"{metric}_mean"] = mean(values)
            summary[f"{metric}_std"] = (
                stdev(values) if len(values) > 1 else 0.0
            )
            summary[f"{metric}_min"] = min(values)
            summary[f"{metric}_max"] = max(values)

        result.append(summary)

    return result


def write_csv(path, rows):
    """열 이름을 포함해 결과를 CSV로 저장한다."""
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(
        description="E4·E6 공정성 통계표 생성"
    )
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()

    output = args.folder / "analysis"
    output.mkdir(exist_ok=True)

    records = analyze(args.folder)
    write_csv(output / "metrics_per_run.csv", records)
    write_csv(output / "summary.csv", summarize(records))


if __name__ == "__main__":
    main()
