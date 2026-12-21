"""E4·E6 요청 로그에서 공통 실행 구간의 공정성을 계산한다."""

import csv
from runner.e4_check import overlap_window


def read_csv(path):
    """CSV를 열 이름 기준으로 읽는다."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def jain(values):
    """Jain 공정성 지수: (합계)^2 / (개수 × 제곱합)."""
    values = list(values)
    if not values or any(v < 0 for v in values):
        raise ValueError("공정성 계산 대상이 올바르지 않음")

    denominator = len(values) * sum(v ** 2 for v in values)
    if denominator == 0:
        raise ValueError("모든 사용량이 0이면 Jain 지수는 정의되지 않음")

    return sum(values) ** 2 / denominator


def iter_runs(folder):
    """완료 및 로그 대조에 성공한 E4·E6 실행만 분석한다."""
    seen = set()

    for run in read_csv(folder / "runs.csv"):
        if run["exp"] not in (
            "E4-input", "E4-requests", "E6-input", "E6-requests"
        ):
            continue

        if run["status"] != "completed" or run["check"] != "OK":
            continue

        key = (run["exp"], run["controller"], run["seed"])
        if key in seen:
            raise ValueError(f"중복 실행: {key}")

        seen.add(key)
        yield run, read_csv(folder / run["csv"])

    if not seen:
        raise ValueError("분석 가능한 E4·E6 실행이 없음")


def total_tokens(row):
    """예약량이 아닌 실제 성공 요청의 입력·출력 토큰 합."""
    return int(row["input_tokens"]) + int(row["output_tokens"])


def windowed_successes(rows):
    """두 에이전트의 공통 실행 구간에 완료된 성공 요청."""
    if {r["agent_id"] for r in rows} != {"a1", "a2"}:
        raise ValueError("E4·E6에는 a1과 a2가 필요함")

    start, end = overlap_window(rows)
    if end <= start:
        raise ValueError("공통 실행 구간이 없음")

    events = [
        r for r in rows
        if r["status"] == "200"
        and start <= float(r["t_done"]) <= end
    ]

    return start, end, events


def calculate(rows):
    """실행 한 번의 요청·토큰 공정성과 무거운 쪽 몫."""
    start, end, events = windowed_successes(rows)
    requests = {"a1": 0, "a2": 0}
    tokens = {"a1": 0, "a2": 0}

    for row in events:
        agent = row["agent_id"]
        requests[agent] += 1
        tokens[agent] += total_tokens(row)

    return {
        "overlap_seconds": end - start,
        "request_jain": jain(requests.values()),
        "token_jain": jain(tokens.values()),
        "a1_tokens": tokens["a1"],
        "a2_tokens": tokens["a2"],
        "heavy_share": tokens["a2"] / sum(tokens.values()),
    }
