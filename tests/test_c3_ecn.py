"""C3-ecn(TokenECN) 테스트. 기대값은 docs/controllers.md 8절 표를 손으로 계산한 값이다."""

import pytest

from client.controllers import TokenAIMD, TokenConfig, TokenECN, TokenECNConfig
from client.factory import make_controller


def ok(input_left=10_000, request_left=200, output_left=20_000, inp=50, out=50):
    """200 응답. 한도는 E4 입력 병목 설정과 같다: 요청 200, 입력 10,000, 출력 20,000."""
    return {"input_tokens": inp, "output_tokens": out, "headers": {
        "X-RateLimit-Limit": "200", "X-RateLimit-Remaining": str(request_left),
        "X-InputTokenLimit-Limit": "10000", "X-InputTokenLimit-Remaining": str(input_left),
        "X-OutputTokenLimit-Limit": "20000", "X-OutputTokenLimit-Remaining": str(output_left)}}


def ca(cwnd=2000.0, **kw):
    """혼잡 회피 구간에서 시작하는 C3-ecn (ssthresh = cwnd)."""
    return TokenECN(TokenECNConfig(init_cwnd=cwnd, ssthresh=cwnd, mss=100.0, **kw))


def test_marked_success_halves_window():
    c = ca()
    c.on_success(c.on_send(100, 50), ok(input_left=1_999))      # 1,999 < 0.2 × 10,000
    assert c.cwnd == 1000.0 and c.ssthresh == 1000.0
    assert c.in_flight == 0 and not c.reserved                  # 줄일 때도 예약은 정산한다


def test_exactly_at_threshold_is_not_marked():
    c = ca()
    c.on_success(c.on_send(100, 50), ok(input_left=2_000))      # 2,000 < 2,000은 거짓
    assert c.cwnd == 2100.0                                     # C3처럼 한 바퀴 +mss


@pytest.mark.parametrize("low", [{"request_left": 39}, {"input_left": 1_999}, {"output_left": 3_999}])
def test_any_of_three_buckets_marks(low):
    c = ca()                                                    # 기준: 요청 40, 입력 2,000, 출력 4,000
    c.on_success(c.on_send(100, 50), ok(**low))
    assert c.cwnd == 1000.0


def test_same_round_marks_halve_once_then_next_round_halves_again():
    c = ca()
    nos = [c.on_send(100, 50) for _ in range(4)]
    for no in nos:
        c.on_success(no, ok(input_left=0))
    assert c.cwnd == 1000.0                                     # 4번이 아니라 한 번만 절반
    c.on_success(c.on_send(100, 50), ok(input_left=0))          # 줄인 뒤 보낸 요청 = 새 바퀴
    assert c.cwnd == 500.0


def test_mark_and_loss_in_same_round_halve_once_without_increase():
    c = ca()
    a, b, d = (c.on_send(100, 50) for _ in range(3))
    c.on_success(a, ok(input_left=0))                           # 표시 → 1,000
    c.on_rate_limited(b, 0.1)                                   # 같은 바퀴의 429는 무시
    c.on_success(d, ok())                                       # 줄인 바퀴에서는 여유가 있어도 늘리지 않는다
    assert c.cwnd == 1000.0
    c.on_success(c.on_send(100, 50), ok())                      # 다음 바퀴부터 다시 +mss
    assert c.cwnd == 1100.0


def test_mark_ends_slow_start():
    c = TokenECN(TokenECNConfig(init_cwnd=1000.0, mss=100.0))   # ssthresh 1,000,000 → 슬로 스타트
    c.on_success(c.on_send(100, 50), ok(input_left=0))
    assert c.cwnd == 500.0 and c.ssthresh == 500.0
    c.on_success(c.on_send(100, 50), ok())
    assert c.cwnd == 600.0                                      # 슬로 스타트(+100토큰)가 아니라 혼잡 회피 +mss


def test_min_window_and_custom_ratio():
    c = ca(cwnd=600.0)
    c.on_success(c.on_send(100, 50), ok(input_left=0))
    assert c.cwnd == 500.0                                      # 300이 아니라 하한 500
    c = ca(mark_ratio=0.4)
    c.on_success(c.on_send(100, 50), ok(input_left=3_999))      # 3,999 < 0.4 × 10,000
    assert c.cwnd == 1000.0


def test_header_names_are_case_insensitive():
    c = ca()
    c.on_success(c.on_send(100, 50), {"headers": {"x-inputtokenlimit-limit": "10000",
                                                  "x-inputtokenlimit-remaining": "0"}})
    assert c.cwnd == 1000.0


@pytest.mark.parametrize("headers", [
    None,                                                       # 헤더 없음
    {"X-InputTokenLimit-Remaining": "0"},                       # Limit이 없으면 비율을 모른다
    {"X-InputTokenLimit-Limit": "10000"},                       # Remaining이 없음
])
def test_without_usable_headers_same_as_c3(headers):
    cfg = dict(init_cwnd=1000.0, ssthresh=1500.0, mss=100.0)
    ecn, c3 = TokenECN(TokenECNConfig(**cfg)), TokenAIMD(TokenConfig(**cfg))
    for c in (ecn, c3):
        for _ in range(8):                                      # 슬로 스타트에서 혼잡 회피까지
            c.on_success(c.on_send(200, 100), {"input_tokens": 100, "output_tokens": 50, "headers": headers})
        c.on_rate_limited(c.on_send(200, 100), 0.1)
        c.on_error(c.on_send(200, 100))
    assert ecn.state() == c3.state()


def test_non_numeric_header_is_skipped_and_still_settles():
    c = ca()                                                    # 요청 헤더가 깨져도 정산하고, 입력 버킷은 계속 본다
    c.on_success(c.on_send(100, 50), ok(request_left="bad"))
    assert c.cwnd == 2100.0 and c.in_flight == 0 and not c.reserved
    c.on_success(c.on_send(100, 50), ok(request_left="bad", input_left=0))
    assert c.cwnd == 1050.0 and c.in_flight == 0                # 2,100의 절반


def test_small_bucket_marks_only_when_header_is_zero():
    c = ca()                                                    # E6 요청 병목: 한도 3 → 기준 0.6. 헤더는 내림한 정수
    c.on_success(c.on_send(100, 50), {"headers": {"X-RateLimit-Limit": "3", "X-RateLimit-Remaining": "1"}})
    assert c.cwnd == 2100.0
    c.on_success(c.on_send(100, 50), {"headers": {"X-RateLimit-Limit": "3", "X-RateLimit-Remaining": "0"}})
    assert c.cwnd == 1050.0


def test_factory_makes_ecn_and_leaves_c3_alone():
    c = make_controller("C3-ecn")
    assert type(c) is TokenECN and c.cfg.mark_ratio == 0.2 and c.cfg.estimate == "max"
    assert make_controller("C3-ecn", mark_ratio=0.4, mss=200.0).cfg == TokenECNConfig(mark_ratio=0.4, mss=200.0)
    assert type(make_controller("C3")) is TokenAIMD             # C3는 그대로


def test_two_agents_seeing_same_mark_converge():
    # Chiu & Jain: 덧셈 증가는 차이를 그대로 두고, 같이 절반으로 줄이면 차이도 절반이 된다
    big, small = ca(cwnd=9000.0), ca(cwnd=3000.0)
    for _ in range(2):                                          # 여유 1바퀴(+100) → 표시 1바퀴(절반)
        for c in (big, small):
            c.on_success(c.on_send(100, 50), ok())
            c.on_success(c.on_send(100, 50), ok(input_left=0))
    assert big.cwnd == 2325.0                                   # 9,000 → 9,100 → 4,550 → 4,650 → 2,325
    assert small.cwnd == 825.0                                  # 3,000 → 3,100 → 1,550 → 1,650 → 825 (차이 6,000 → 1,500)
