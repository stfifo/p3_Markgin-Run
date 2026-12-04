# 장애물 마라톤 (P3 3D 작품)

마을 도로를 따라 달리며 허들, 낮은 바, 벽을 피하는 3D 장애물 달리기 게임입니다. 충돌 판정과 애니메이션 기법을 구현했고, 게임을 하면서 두 기법이 작동하는 원리를 눈으로 볼 수 있게 만들었습니다.
기획과 요구사항은 `docs/PLAN.md`, 구현 계획과 진행 기록은 `docs/IMPLEMENTATION.md`에 있습니다. (이 저장소는 Starter Pack을 첫 커밋으로 하여 그 위에 만들었습니다.)

**선택한 트랙: Python + PyOpenGL** (`python/`). `web/`(three.js) 폴더는 Starter Pack 그대로이며 이 작품에서는 쓰지 않습니다.

## 실행 방법

필요한 것: Python 3.10 이상, [uv](https://docs.astral.sh/uv/)

```bash
cd python
uv sync                  # 처음 한 번: pygame-ce, PyOpenGL, numpy 설치
uv run marathon.py       # 게임 실행
```

창이 뜨면 `Space`로 시작합니다. 한글 글꼴은 macOS의 AppleSDGothicNeo를 먼저 찾고(없으면 Windows 맑은 고딕, 나눔고딕, Noto CJK 순), 하나도 없으면 한글이 깨져 보입니다.

### 조작

| 키 | 동작 |
|---|---|
| `Space` | 시작 (게임이 끝난 뒤에는 다시 시작) |
| `←` `→` | 좌우로 피하기. 누르고 있으면 가속하고 놓으면 서서히 멈춤 |
| `↑` | 점프. 살짝 누르면 작게, 꾹 누르면 높게 뜀. 달리던 속도를 유지한 채 날아가고, 공중에서도 좌우로 움직일 수 있음 |
| `↓` | 슬라이드. 누르고 있는 동안 계속 슬라이드 (낮은 바 아래로 통과) |
| `R` | 다시 시작 |
| `B` | 플레이어 박스(하늘색), 구간 마진을 더한 판정 박스(노란 점선), 모든 장애물 박스 표시 켜기/끄기 (기본 꺼짐) |
| `C` | 충돌 시 화면 흔들림 켜기/끄기 |
| `N` | 애니메이션 블렌딩 패널 켜기/끄기. `1` `2` `3`: cross-fade 시간 0.0 / 0.2 / 1.0초, `0`: 자동 |
| `M` | 소리(효과음과 배경음악) 끄기/켜기 |
| `F12` | 스크린샷 |
| `Esc` | 종료 |

전진은 자동입니다. 허들은 점프, 낮은 바는 슬라이드, 벽은 옆으로 피해서 지나갑니다. 결승선을 지나면 팡파르와 함께 색종이와 불꽃놀이가 터지고 카메라가 천천히 돕니다. 부딪히면 HP(하트)가 하나 줄고 휘청거리며 느려집니다. 구간 끝의 급수대 근처에서 길 오른쪽 가장자리로 달리면 작업자가 내민 물을 받아 HP를 회복합니다. 경로는 `route.json`에 미리 정해져 있고, 도로 위에 구간 색 점선으로 그려져 있으며 화면 위에 다음 코너 방향과 거리가 나옵니다. 코스는 3개 구간이며 뒤로 갈수록 충돌 판정 영역(margin)이 커집니다(0.00 / 0.15 / 0.30 m).

## 구현한 그래픽스 기법

- **충돌 (collision):** `python/collision3d.py`. 높이를 포함한 3D AABB 겹침 검사에 구간별 margin(장애물 박스를 모든 방향으로 키움)을 더했습니다. 충돌한 순간 2초 동안 플레이어에 실제로 검사한 박스(빨간 반투명 면)와 margin으로 키운 박스(점선)를 보여 줍니다(`python/viz.py`). 장애물에 margin을 더하든 플레이어에 더하든 겹침 결과가 같아서, 점선 박스가 곧 margin입니다.
- **애니메이션 (animation):** 스타터의 glTF 스키닝과 `Animator`를 확장해 달리기, 점프, 낙하, 슬라이드, 휘청거림 상태 기계(`python/runner.py`)에 연결했습니다. `N`키 패널(`python/animhud.py`)이 cross-fade의 두 클립 가중치를 막대로 보여 줍니다.
- **그 밖에:** 가변 점프와 관성이 있는 좌우 이동, 거리 컬링과 그림자 컬링(마을 물체 860여 개), 텍스트용 작은 HUD 셰이더(`python/hud.py`).

## 파일 구성

| 경로 | 내용 |
|---|---|
| `python/marathon.py` | 실행 진입점. 장면, 카메라, HUD, 입력 |
| `python/world.py` | 게임 규칙 (경로 위 이동, 충돌, HP, 급수). OpenGL 없음 |
| `python/runner.py` | 러너 상태 기계와 이동 물리. OpenGL 없음 |
| `python/course.py` | 코스 경로, 장애물 배치, 구간 margin, 급수대. OpenGL 없음 |
| `python/collision3d.py` | AABB + margin 충돌 판정 |
| `python/viz.py`, `feedback.py`, `animhud.py`, `hud.py` | 학습 시각화, 충돌 피드백, 블렌딩 패널, 2D HUD |
| `python/effects.py` | 결승 색종이와 불꽃놀이 파티클 |
| `python/autopilot.py`, `perf.py` | 코스를 스스로 달리는 입력 생성기, 프레임 시간 측정 |
| `python/tests/` | 단위 테스트 (요구사항 R1~R5, R7, R8) |
| `route.json` | 마라톤 경로(꺾이는 점의 좌표). 미리 정해 둔 경로이며 고치면 코스가 바뀜 |
| `tools/make_bgm.py`, `assets/sounds/bgm.wav`, `fanfare.wav` | 배경음악(직접 작곡한 8비트 풍 반복곡)과 결승 팡파르를 합성하는 스크립트와 결과 |
| `tools/make_town.py`, `town.json` | 스타터 마을을 2 × 2로 이어 붙여 만든 장면 |
| `docs/` | 기획서, 구현 계획서, 성능 측정 결과(`perf.json`) |

## 테스트와 측정

```bash
cd python
uv run python -m unittest discover tests     # 48개, 1초 안팎
uv run perf.py                               # 오토파일럿으로 코스 전체를 달리며 프레임 시간 측정 (약 2분)
```

`perf.py`는 결과를 `docs/perf.json`에 씁니다.

## 개발과 시연에 쓰는 환경 변수

| 변수 | 뜻 |
|---|---|
| `CG_AUTO=1` | 오토파일럿이 대신 달림 |
| `CG_MISTAKE=hurdle,bar,wall` | 오토파일럿이 그 종류의 장애물을 일부러 실패 |
| `CG_S=150` | 코스의 150 m 지점에서 시작 |
| `CG_SHOT=파일.png`, `CG_SHOT_SEC=2.0` | 창을 숨기고 그 시간이 지난 장면을 저장한 뒤 종료 |
| `CG_BOXES=1` | 모든 장애물 박스를 처음부터 표시 (B키와 같음) |
| `CG_LOG=파일.jsonl` | 게임이 끝나면 이벤트 로그(충돌, 상태 전환, 회복, 피드백)를 저장 |

## 출처와 라이선스

사용한 3D 모델, 소리, 글꼴과 라이선스는 `ASSETS.md`에 있습니다. 새로 내려받은 에셋은 없고 Starter Pack에 들어 있던 것과 직접 합성한 배경음악만 썼습니다.
