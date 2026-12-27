# Token-Fair Congestion Control for LLM Agents

**Decentralized AIMD under Unknown Output Length**

2026-2 컴퓨터네트워크 팀 프로젝트 · NetDoctors

## 한 줄 요약

여러 LLM 에이전트가 API 한도(요청 수·토큰 수)를 나눠 쓰면 429 오류가 쏟아지고, 한 에이전트가 한도를 독점하기도 한다. 이 문제를 TCP 혼잡 제어 문제로 보고, **서버를 고치지 않고 중앙 조정자 없이** 각 에이전트가 스스로 윈도를 조절하게 했다. 요청 수 AIMD(C2)는 요청 크기가 다르면 토큰을 불공정하게 나누므로, 출력 길이를 모르는 상태에서 동작하는 **토큰 가중 AIMD(C3)** 를 제안하고 비교했다. 2차 제출에서는 성공 응답의 남은 한도 헤더를 읽어 429 전에 줄이는 **C3-ecn**을 더해 E4·E6를 다시 돌렸다 (결과 절).

| TCP | 이 프로젝트 |
| --- | --- |
| cwnd (혼잡 윈도) | 동시에 보낼 수 있는 요청 수(C2) 또는 토큰 수(C3) |
| ACK | 성공 응답 (200) |
| 손실 | 429 (내 한도 초과), 529 (서버 전체 과부하) |
| RTT | 응답 시간 (첫 토큰까지 시간, TTFT) |
| ECN | `retry-after`, 남은 한도 헤더 |
| 패킷 크기가 다른 흐름의 불공정 | 요청 크기(토큰)가 다른 에이전트의 불공정 |

## 빠른 시작

**Python 3.11 이상**이 필요하다 (`python3 --version`으로 확인). macOS 기본 `python3`는 3.9일 수 있으니, 그렇다면 python.org나 Homebrew로 3.11 이상을 설치한다. 아래 명령은 macOS·Linux 기준이고, Windows는 바로 아래 표대로 바꾼다.

| | macOS · Linux | Windows (PowerShell) |
| --- | --- | --- |
| 가상환경 만들기 | `python3 -m venv .venv` | `python -m venv .venv` |
| 가상환경의 python | `.venv/bin/python` | `.venv\Scripts\python.exe` |

```bash
git clone https://github.com/ydg138/llm-congestion-control.git
cd llm-congestion-control
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

**가상환경 이름은 반드시 `.venv`로 한다.** 실험 실행기가 저장소의 `.venv`로 가짜 서버를 직접 띄운다. 명령마다 가상환경의 python을 직접 부르므로 가상환경을 켤(activate) 필요는 없다.

**저장소는 iCloud·OneDrive 같은 동기화 폴더 밖에 받는다.** macOS에서 '데스크탑'·'문서' 폴더가 iCloud와 동기화되면 가상환경 파일 수천 개를 동기화하느라 모든 것이 수십 배 느려진다 (같은 맥에서 테스트가 바탕화면은 5분 이상, 홈 폴더는 16초). 예: `cd ~`에서 clone한다.

### 1. 테스트 (약 40초)

```bash
.venv/bin/python -m pytest -q
```

토큰 버킷, 지연 모델, 컨트롤러 규칙을 손으로 계산한 값과 비교한다. 260개 이상이고, 모두 통과해야 한다.

### 2. 짧은 확인 실행 (약 20초)

```bash
.venv/bin/python -m runner.run --exp E4 --controller C3 --seed 1 --tasks 20
.venv/bin/python -m runner.e4_check results/E4_<시각>
```

첫 줄은 가짜 서버를 띄워 E4 병목 2종을 C3로 한 번씩 돌린다. 두 줄 모두 `completed, 대조 OK`가 나오면 된다. 둘째 줄의 `<시각>`은 첫 줄 끝에 출력된 결과 폴더 이름이다.

### 3. 결과 재현

| 명령 | 내용 | 소요 시간 |
| --- | --- | --- |
| `.venv/bin/python -m runner.run --exp E4` | E4: 병목 2종 × C2·C3·C3-ecn × 시드 1\~5 = 30회 | 약 50분 |
| `.venv/bin/python -m runner.run --exp minimum` | E1·E3 × 시드 1\~5 | 약 20분 |
| `.venv/bin/python -m runner.run --exp E6 --backend ollama` | E6: 병목 2종 × C2·C3·C3-ecn × 시드 1\~5 = 30회 (GPU · Ollama 필요) | 약 45분 |

결과는 `results/<실험>_<시각>/`에 실행마다 요청 로그 CSV, 서버 통계 JSON, `runs.csv`(실행 목록), `server/`(서버 상태 로그)로 남는다. 형식은 `docs/interface.md`.

E6(로컬 LLM)는 GPU와 Ollama(`llama3.1:8b`)가 있어야 하고, 다른 창에서 `OLLAMA_NUM_PARALLEL=4 ollama serve`로 병렬 4를 켜 둔다 (Windows PowerShell은 `$env:OLLAMA_NUM_PARALLEL = "4"` 뒤 `ollama serve`). 끝나면 `.venv/bin/python -m runner.relay_check results/E6_<시각>`로 중계 오류를 확인한다. 절차는 `docs/e6_runbook.md`. 환경이 없으면 아래 릴리스의 결과 zip으로 확인한다.

### 4. Jain 지수 다시 계산 (몇 초)

```bash
.venv/bin/python -m analysis.report_tables results/E4_<시각>
.venv/bin/python -m analysis.plot results/E4_<시각>
```

결과 폴더 안 `analysis/`에 실행별 지표(`metrics_per_run.csv`), 조건별 평균 · 표준편차 · 최소 · 최대(`summary.csv`), 공정성 비교 그래프(`fairness_comparison.png`), 실행별 누적 토큰 그래프가 생긴다. Jain 지수는 두 에이전트가 같이 돈 구간에 끝난 성공 요청의 입력 + 출력 토큰으로 계산한다 (`analysis/metrics.py`).

아래 결과표는 실험을 다시 돌리지 않고 릴리스의 확정 zip으로 바로 확인할 수 있다. 2차 결과(C3-ecn 포함)는 이렇게 한다.

```bash
curl -LO https://github.com/ydg138/llm-congestion-control/releases/download/v2.0-second-submission/E4_20261226-192621.zip
unzip -q E4_20261226-192621.zip
.venv/bin/python -m analysis.report_tables E4_20261226-192621
```

E6은 같은 릴리스의 `E6_20261226-202443.zip`을 풀어 `E6_20261226-202443` 폴더에 같은 명령을 쓴다. 1차 결과(C2 · C3)는 이렇게 한다.

```bash
curl -LO https://github.com/ydg138/llm-congestion-control/releases/download/v1.0-presentation/E4_20261129-214521.zip
unzip -q E4_20261129-214521.zip
.venv/bin/python -m analysis.report_tables E4_20261129-214521
```

`analysis/summary.csv`의 `token_jain_mean`과 `heavy_share_mean`이 아래 결과표 값이다 (예: 2차 E4-input C3-ecn 0.992 · 0.54, 1차 E4-requests C3 0.901 · 0.66). zip이 Windows에서 만들어져 `unzip`이 역슬래시 경고를 내지만 정상으로 풀린다. Windows는 탐색기로 풀고 `curl` 대신 `curl.exe`를 쓴다. 1차 E6은 `E6_20261129-165514.zip`을 풀어 `E6_20261129-165514` 폴더에 같은 명령을 쓴다 (zip 안의 나머지 두 폴더는 시험 실행).

### 발표에 쓴 결과 파일

결과 CSV는 저장소에 올리지 않고 릴리스에 zip으로 첨부했다. 2차 결과는 [릴리스 v2.0-second-submission](https://github.com/ydg138/llm-congestion-control/releases/tag/v2.0-second-submission), 1차 결과는 [릴리스 v1.0-presentation](https://github.com/ydg138/llm-congestion-control/releases/tag/v1.0-presentation)에 있다.

| zip (2차) | 내용 |
| --- | --- |
| `E4_20261226-192621.zip` | **E4 2차 확정** (12/26, C2 · C3 · C3-ecn × 병목 2종 × 5회 = 30회) |
| `E6_20261226-202443.zip` | **E6 2차 확정** (12/26, 로컬 Ollama 병렬 4, 30회) |

| zip (1차) | 내용 |
| --- | --- |
| `E4_20261129-214521.zip` | **E4 확정** (아래 1차 결과표) |
| `E6_20261129-165514.zip` | **E6 확정** (로컬 Ollama) |
| `minimum_20261119-212845.zip` | E1·E3 (실행기 지터 적용 전) |
| 그 밖의 zip | 지터 전 실행, E6 보정·측정 자료 (참고용) |

## 컨트롤러

| # | 컨트롤러 | 윈도 단위 | 역할 |
| --- | --- | --- | --- |
| C0 | 고정 동시성 + 즉시 재시도 | 요청 | 나쁜 기준선 |
| C1 | 고정 + 지수 백오프·지터 | 요청 | 현업 표준 기준선 |
| C2 | AIMD + 슬로 스타트 | 요청 수 | TCP Reno |
| **C3** | **토큰 가중 AIMD** | **토큰 수** | **제안 방법** |
| C3-ecn | C3 + 남은 한도 헤더 | 토큰 수 | C3 확장 (ECN) |
| C4 | 지연 기반 (TTFT) | 요청 | 지연 기반 혼잡 제어 |
| C5 | AIMD + 명시적 신호 | 요청 | ECN |

C3는 출력 길이를 보내기 전에 모르므로, 요청을 보낼 때 예상 토큰(입력 + 출력 예상)을 예약하고 응답이 오면 실제 값으로 정산한다. 혼잡 회피는 한 바퀴(RTT)에 한 번 덧셈 증가, 429에서는 곱셈 감소. 설계와 손계산 예시는 `docs/c3_design.md`, 코드는 `client/controllers.py`.

C3-ecn은 아래 입력 토큰 병목의 한계를 줄이려고 발표 뒤에 추가한 확장이다. 성공 응답의 남은 한도 헤더가 전체의 20%보다 작으면 429를 받기 전에 윈도를 절반으로 줄인다. 서버는 원래 이 헤더를 보내므로 고치지 않는다. 설명과 손계산 예시는 `docs/controllers.md` 8절.

## 실험

| 실험 | 내용 | 보는 것 |
| --- | --- | --- |
| E1 | 에이전트 1개, C0(동시성 1·8·32·64)·C1·C2 | 처리량, 429 비율 |
| E3 | 같은 크기 C2 에이전트 2개, 한쪽이 10초 늦게 합류 | AIMD 공정성 수렴 (Chiu & Jain) |
| **E4** | **가벼운 에이전트(입력 100) + 무거운 에이전트(입력 1,000)**, 병목 2종 × C2·C3·C3-ecn | **토큰 기준 Jain 지수**, 무거운 쪽 토큰 몫, 처리량 |
| E6 | E4 축소판을 로컬 LLM(Ollama) 앞 중계 서버로 (중계 서버는 API 한도만 검사) | 가짜 서버에서 본 경향이 나오는가 |

## 결과 (두 에이전트가 같이 돈 구간의 토큰 Jain 지수, 5회 평균)

### 2차 (12/26 정식 실행, C3-ecn 포함)

12/26 데스크탑(Windows, RTX 5080)에서 main `99e47cb`로 E4 30회 · E6 30회를 돌렸다. 60회 모두 `completed`, E4 서버 통계 대조 OK, E6 중계 오류 0. 괄호는 최소\~최대.

| 실험 · 병목 | C2 | C3 | C3-ecn | 무거운 쪽 토큰 몫 (C2 / C3 / C3-ecn) |
| --- | --- | --- | --- | --- |
| E4 요청 수 (초당 20건) | 0.688 (0.653\~0.735) | 0.913 (0.814\~0.982) | 0.907 (0.808\~0.996) | 84% / 65% / 63% |
| E4 입력 토큰 (초당 5,000) | 0.989 (0.977\~1.000) | 0.815 (0.731\~0.867) | 0.992 (0.980\~1.000) | 46% / 26% / 54% |
| E6 요청 수 (초당 3건) | 0.660 (0.644\~0.672) | 0.739 (0.685\~0.781) | 0.719 (0.696\~0.740) | 86% / 80% / 81% |
| E6 입력 토큰 (초당 1,000) | 0.735 (0.635\~0.883) | 0.707 (0.611\~0.757) | 0.689 (0.611\~0.772) | 20% / 18% / 16% |

- **E4 입력 토큰 병목**: C3의 한계였던 0.815가 C3-ecn에서 0.992로 올랐다. 다섯 시드 모두 C3보다 높다. C2도 0.989로 높아서, C3-ecn이 C2 수준이 된 것으로 본다.
- **E4 요청 수 병목**: C3 수준을 유지했다 (0.913 → 0.907). 같이 돈 구간의 처리량은 C3 대비 입력 병목 −1.1% (5,080 → 5,024 토큰/초), 요청 병목 −1.5% (17.5 → 17.2 건/초). 작업 전체 완료 시간은 따로 비교하지 않았다.
- **E6 (로컬 Ollama)**: 요청 수 병목은 C3와 비슷하고, 입력 토큰 병목에서는 개선이 관찰되지 않았다. C3-ecn에서 가벼운 쪽 윈도는 중앙값 약 1,000\~2,000토큰으로 줄었다 늘었다 했지만, 입력 한도 사용률은 시드마다 77\~83%로 거의 같았다. 가벼운 쪽 요청의 69\~96%가 Ollama의 병렬 4를 넘겨 안에서 기다린 것으로 추정되므로, 윈도를 줄여도 대기만 줄고 초당 처리량은 줄지 않은 것으로 본다. 무거운 쪽은 같이 돈 약 12초 동안 2\~5건만 끝나 값의 흔들림도 크다. 최소 윈도와 20% 기준을 바꾼 실험, 상용 API 검증은 아직 하지 않았다.
- **20% 기준의 뜻**: 정수로 내린 `Remaining` 헤더 값에 적용된다. E6 요청 병목은 요청 버킷 용량이 3이므로, 요청 잔량 헤더가 0일 때 혼잡 신호로 판단한다.
- C2 · C3는 같은 날 같은 조건으로 다시 돌린 값이라 1차와 다르다 (평균 차이가 E4 최대 0.04, E6 최대 0.09. 1차 E6는 3회). C2와 C3 중 어느 쪽이 더 공정한지는 네 조건 모두 1차와 같다.

### 1차 (12/8 발표, C2 · C3)

12/8 발표에 쓴 C2·C3 20회 실행을 `analysis.report_tables`로 다시 계산한 값이다 (빠른 시작 4절). C3-ecn은 이 실행에 들어 있지 않다.

| 병목 | C2 | C3 | 무거운 쪽 토큰 몫 (C2 → C3) |
| --- | --- | --- | --- |
| 요청 수 한도 (초당 20건) | 0.663 (0.601\~0.726) | **0.901** (0.808\~0.991) | 86% → 66% |
| 입력 토큰 한도 (초당 5,000) | **0.982** (0.935\~1.000) | 0.851 (0.820\~0.925) | 45% → 29% |

- **요청 수 병목**: C2는 요청 수를 공평하게 나누므로 무거운 쪽이 토큰을 86% 가져간다. C3가 이를 크게 줄인다. 같이 돈 구간의 요청 처리량은 충전 속도 대비 C2 84\~90%, C3 86\~90%로 손해가 없다.
- **입력 토큰 병목 (한계)**: C2가 이미 공정하고 C3는 가벼운 쪽으로 치우친다. 버킷 잔량이 적을 때 큰 요청만 막혀 429가 무거운 쪽에 몰리기 때문으로 본다.
- **E6 (로컬 Ollama)**: 요청 병목에서 C3 0.725 > C2 0.649로 방향은 같지만 E4만큼 공정하지 않다. 무거운 쪽의 공정한 몫이 RTT당 요청 1건보다 작으면 C3가 C2와 같아진다 (한계).
- **실행기 위상 효과**: 두 에이전트가 같은 5ms 주기로 깨어나 한쪽이 늘 먼저 보내는 현상(TCP phase effect)을 발견해, 에이전트별 무작위 폴링 지터로 고쳤다. 위 값은 모두 지터 적용 후 값이다.

자세한 해석과 한계는 `docs/plan.md` 1절, `docs/week13.md`.

## 저장소 구조

```
server/     가짜 LLM 서버: 토큰 버킷(요청·입력·출력), 대기열, 지연 모델, 429·529
client/     컨트롤러 C0~C5, C3-ecn
runner/     작업량 생성, 실험 정의·실행, CSV 기록, E4 확인 도구, E6 중계 서버
analysis/   토큰 Jain 지수 계산(metrics.py), 통계표(report_tables.py), 그래프(plot.py)
scripts/    측정·검증 보조 스크립트
tests/      손으로 계산한 값으로 확인하는 테스트
docs/       설계 문서 (plan.md 전체 설계, c3_design.md, interface.md 로그 형식)
results/    실험 결과 (git에 올리지 않음)
```

## 팀

| 역할 | 담당 | 이름 |
| --- | --- | --- |
| P1 서버 | 가짜 LLM 서버, 실제 서버 측정과 지연 보정 | 김준수 |
| P2 컨트롤러 | C0\~C5·C3-ecn 구현, C3 설계 (팀장) | 양동규 |
| P3 실험 | 작업량, 실험 실행기, E6 중계 서버 | 박준영 |
| P4 분석·보고서 | 그래프·통계, 주간 보고서, 발표 | 김경일 |
