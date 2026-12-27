# CLAUDE.md

이 파일은 Claude Code가 세션마다 자동으로 읽는 프로젝트 규칙이다. 짧게 유지한다(200줄 이하). 상세 설계는 `docs/plan.md`, 팀 간 약속은 `docs/interface.md`, 이번 주 할 일은 `docs/week12.md`, 사람별 학기 전체 할 일은 `docs/roles/`에 있다. 필요할 때 그 파일을 읽어라. 사용자가 자기 역할을 말하면 해당 역할 파일을 먼저 읽고, 그 역할이 맡은 폴더 밖의 파일은 고치기 전에 물어본다.

## 프로젝트

**Token-Fair Congestion Control for LLM Agents: Decentralized AIMD under Unknown Output Length**
2026-2 컴퓨터네트워크 팀 프로젝트 (팀 NetDoctors, 최종 발표 12/8).

여러 LLM 에이전트가 API 요청·토큰 한도를 나눠 쓸 때 생기는 429 폭주와 한도 독점을 TCP 혼잡 제어(슬로 스타트, AIMD, 지연 기반 제어, ECN 같은 명시적 신호)로 푼다. **연구 질문(11/17)**: 서버를 고치지 않고 중앙 조정자 없이, 요청 크기가 다른 에이전트들이 토큰 한도를 공정하게 나눠 쓸 수 있는가. 요청 수 AIMD(C2)는 토큰으로는 불공정하므로, 출력 길이를 모르는 상태에서 동작하는 토큰 가중 AIMD(C3)를 제안하고 E4에서 비교한다. 실험은 대부분 가짜 LLM 서버에서 하고, 마지막에 로컬 LLM 서버와 실제 API로 짧게 검증한다.

| TCP | 이 프로젝트 |
| --- | --- |
| cwnd (혼잡 윈도) | 동시에 보낼 수 있는 요청 수 또는 토큰 수 |
| ACK | 성공 응답 (200) |
| 손실 | 429 (내 한도 초과), 529 (서버 전체 과부하) |
| RTT | 응답 시간. 지연 신호로는 첫 토큰까지 시간(TTFT)을 쓴다 |
| ECN | retry-after, 남은 한도 헤더 |

## 가장 중요한 조건: 설명할 수 있어야 한다

과목 규칙상 코딩 에이전트는 마음껏 써도 되지만, 팀원 모두가 결과와 코드를 설명할 수 있어야 한다. 그래서:

- 단순하게 쓴다. 프레임워크, 깊은 클래스 계층, 메타프로그래밍, 불필요한 추상화 금지.
- 파일 하나는 한 가지 일만 한다. 함수는 짧게.
- 핵심 로직(토큰 버킷, 지연 모델, 컨트롤러 규칙)은 asyncio·네트워크 코드와 분리된 작은 클래스나 순수 함수로 둔다. 그래야 따로 테스트하고 줄 단위로 설명할 수 있다.
- TCP 개념과 이어지는 줄에는 어떤 개념인지 한글 주석 한 줄을 단다. 예: `# 혼잡 회피: 한 바퀴에 +1 (덧셈 증가)`
- 한 번에 200줄 넘게 만들지 않는다. 큰 변경은 먼저 계획을 보여 주고 확인을 받는다.
- 네트워크·HTTP 동작을 확신하지 못하면 추측해서 코드로 만들지 말고 그렇다고 말한다.

## 코드 규칙

- Python 3.11 이상, `asyncio`.
- 의존성은 `requirements.txt`에 있는 것만 쓴다: `aiohttp`(가짜 서버와 클라이언트), `pytest`, `matplotlib`. 추가하려면 먼저 물어본다.
- 주석과 docstring은 한글. 변수명은 TCP 용어를 그대로 쓴다: `cwnd`, `ssthresh`, `in_flight`, `rtt`, `retry_after`.
- 숫자 매개변수는 코드에 박지 말고 `dataclass` 설정 객체로 받는다.
- 무작위가 들어가는 곳은 모두 `seed` 인자를 받는다. 같은 시드면 모든 컨트롤러가 같은 작업을 받아야 한다.
- 출력은 `print` 대신 CSV 로그(`docs/interface.md`의 로그 형식)로 남긴다.

## 디렉터리

```
server/     가짜 LLM 서버 (P1)
client/     컨트롤러 C0~C5와 C3-ecn (P2)
runner/     작업량 생성, 실험 실행, CSV 기록 (P3)
analysis/   그래프와 통계 (P4)
tests/      손으로 계산한 값으로 확인하는 테스트
results/    실험 결과 CSV와 그래프 (git에 올리지 않음)
reports/    주간 진행 보고서
docs/       설계 문서
```

## 테스트

- `pytest -q`로 돌린다.
- 핵심 로직을 새로 만들거나 고치면 손으로 계산한 값으로 테스트를 같이 만든다.
  예: 초당 1개씩 채워지는 토큰 버킷은 비운 뒤 0.5초 지나면 0.5개. cwnd=4에서 성공 4번이면 혼잡 회피 구간에서 cwnd≈5.
- 시간에 의존하는 로직은 현재 시각을 인자로 받게 만들어 테스트에서 시간을 직접 넣는다.

## 명령 (만들어지면 갱신)

- 테스트: `pytest -q`
- 가짜 서버 실행: `.\.venv\Scripts\python.exe -m server.mock_llm` (기본 주소 `http://127.0.0.1:8000`, 설정은 `--config <파일>`. 자세한 건 `docs/SERVER_README.md`)
- 실험 실행: `python -m runner.run --exp minimum` (E1·E3 × 시드 5회, 결과는 `results/<exp>_<시각>/`. 서버는 이 저장소의 `server/`를 `.venv`로 띄운다. 다른 서버 폴더를 쓸 때만 `--server-dir <폴더>`)
- 그래프: `python -m analysis.plot results/<exp>_<시각>` (표는 `python -m analysis.report_tables results/<exp>_<시각>`, 결과는 그 폴더의 `analysis/`)

## 실제 API와 비용

- 기본은 가짜 서버다. 실제 API는 `--real` 플래그를 줬고 환경변수에 키가 있을 때만 호출한다.
- API 키는 `.env`에 두고 절대 커밋하지 않는다. 코드나 로그에 키를 출력하지 않는다.
- 실제 API 실험은 팀이 정한 비용 상한과 요청 수 상한을 넘지 않게 코드에서 막는다.

## Git

- `main`에 직접 push하지 않는다. `feat/<이름>-<내용>` 브랜치에서 작업하고 Pull Request로 합친다.
- PR은 다른 팀원 1명이 리뷰한다. PR 설명에 무엇을, 왜, 어떻게 확인했는지 적는다.
- 에이전트가 네트워크 개념을 틀리게 구현해서 고친 경우 PR 설명에 기록한다. 최종 보고서의 "LLM 에이전트 활용" 절에 쓴다.
- 커밋은 한 커밋에 한 가지 변경. 메시지는 한글로 써도 된다.

## 역할

| 역할 | 담당 | GitHub | 맡는 일 | 역할 파일 |
| --- | --- | --- | --- | --- |
| P1 서버 | 김준수 | `junsukim0615-collab` | `server/` 가짜 LLM 서버 | `docs/roles/P1_server.md` |
| P2 컨트롤러 | 양동규 (팀장) | `ydg138` | `client/` 컨트롤러 C0~C5 | `docs/roles/P2_controller.md` |
| P3 실험 | 박준영 | `ParkJunYeong117` (이전 `0117steve`) | `runner/` 작업량, 실험 실행기, 실제 서버 실험 | `docs/roles/P3_experiments.md` |
| P4 분석·보고서 | 김경일 | `kki912` | `analysis/`, `reports/`, 주간 보고서, 발표 | `docs/roles/P4_analysis.md` |

기여를 집계할 때는 전체 클론(`--depth` 없이)으로 받고, 커밋 작성자와 PR 작성자를 같이 본다. 병합 커밋은 병합한 사람 이름으로 남는다.

## 현재 단계

2차 제출 준비 (선택, 12/30 23:59 마감): 입력 토큰 병목의 한계를 줄이는 `C3-ecn`을 추가했다 (`docs/controllers.md` 8절). E4·E6를 C2·C3·C3-ecn × 시드 5로 다시 돌렸고 (12/26, 결과는 README "2차" 절과 릴리스 v2.0-second-submission) 제출 자료를 정리하는 중이다. 기준 20%와 다른 매개변수는 결과를 보고 바꾸지 않는다. 연구 질문은 그대로다. 지난 기록은 `docs/week13.md`·`docs/week12.md`·`docs/week10.md`.
