"""E4·E6 공정성과 누적 토큰 그래프를 생성한다."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analysis.metrics import (
    iter_runs,
    total_tokens,
    windowed_successes,
)
from analysis.report_tables import analyze, summarize


def comparison(summary, output):
    """평균 막대와 시드별 최솟값~최댓값을 그린다."""
    labels = [
        f"{r['exp']}\n{r['controller']} (n={r['n']})"
        for r in summary
    ]
    colors = [
        "#64748b" if r["controller"] == "C2" else "#2563eb"
        for r in summary
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    for ax, metric, title in zip(
        axes,
        ("token_jain", "heavy_share"),
        ("Token Jain Fairness", "Heavy Agent Token Share"),
    ):
        values = [r[f"{metric}_mean"] for r in summary]
        ax.bar(range(len(values)), values, color=colors)

        for i, (value, row) in enumerate(zip(values, summary)):
            low = row[f"{metric}_min"]
            high = row[f"{metric}_max"]
            ax.vlines(i, low, high, color="black", linewidth=2)
            ax.text(
                i, high + 0.025, f"{value:.3f}", ha="center"
            )

        ax.set_xticks(range(len(labels)), labels, rotation=20)
        ax.set_ylim(0, 1.12)
        ax.set_title(title)

        # 두 에이전트가 공평하면 Jain=1, 무거운 쪽 몫=0.5
        ax.axhline(
            1.0 if metric == "token_jain" else 0.5,
            color="black",
            linestyle="--",
            alpha=0.5,
        )
        ax.grid(axis="y", alpha=0.2)

    fig.suptitle("Bars: mean | Black lines: min-max across seeds")
    fig.tight_layout()
    fig.savefig(output / "fairness_comparison.png", dpi=180)
    plt.close(fig)


def cumulative(run, rows, output):
    """공통 실행 구간에서 에이전트별 누적 토큰을 그린다."""
    start, end, events = windowed_successes(rows)
    fig, ax = plt.subplots(figsize=(8, 4))
    events = sorted(events, key=lambda r: float(r["t_done"]))

    for agent, label in (("a1", "Light"), ("a2", "Heavy")):
        x, y = [0.0], [0]

        for row in events:
            if row["agent_id"] == agent:
                x.append(float(row["t_done"]) - start)
                y.append(y[-1] + total_tokens(row))

        ax.step(
            x + [end - start],
            y + [y[-1]],
            where="post",
            label=label,
        )

    name = f"{run['exp']}_{run['controller']}_seed{run['seed']}"
    ax.set(
        title=name,
        xlabel="Overlap time (s)",
        ylabel="Cumulative tokens",
    )
    ax.legend()
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output / f"{name}_tokens.png", dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(
        description="E4·E6 공정성과 누적 토큰 그래프 생성"
    )
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()

    output = args.folder / "analysis"
    output.mkdir(exist_ok=True)

    comparison(summarize(analyze(args.folder)), output)

    for run, rows in iter_runs(args.folder):
        cumulative(run, rows, output)


if __name__ == "__main__":
    main()
