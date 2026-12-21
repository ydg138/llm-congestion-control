"""Jain 지수와 공통 실행 구간의 토큰 집계를 검증한다."""

import pytest

from analysis.metrics import calculate, jain


def test_jain_equal():
    """두 에이전트의 사용량이 같으면 공정성은 1."""
    assert jain([100, 100]) == pytest.approx(1.0)


def test_jain_monopoly():
    """두 에이전트 중 한쪽이 독점하면 공정성은 0.5."""
    assert jain([100, 0]) == pytest.approx(0.5)


def test_jain_zero():
    """모두 0이면 정의되지 않으므로 오류를 낸다."""
    with pytest.raises(ValueError):
        jain([0, 0])


def test_overlap_metrics():
    """공통 구간 밖의 성공과 429 요청은 집계에서 제외한다."""
    def row(agent, start, end, status, tokens):
        return {
            "agent_id": agent,
            "t_send": str(start),
            "t_done": str(end),
            "status": status,
            "input_tokens": str(tokens),
            "output_tokens": "0" if status == "200" else "",
        }

    rows = [
        row("a1", 0, 0.5, "200", 999),
        row("a1", 1, 3, "200", 100),
        row("a2", 1, 2, "200", 300),
        row("a2", 1.5, 2, "429", 999),
        row("a2", 3, 4, "200", 999),
    ]

    result = calculate(rows)

    assert result["overlap_seconds"] == pytest.approx(2.0)
    assert result["request_jain"] == pytest.approx(1.0)
    assert result["token_jain"] == pytest.approx(0.8)
    assert result["a1_tokens"] == 100
    assert result["a2_tokens"] == 300
    assert result["heavy_share"] == pytest.approx(0.75)
