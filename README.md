# 장애물 달리기 3d 게임

마을 도로를 따라 달리며 허들, 낮은 바, 벽을 피하는 3D 장애물 달리기 게임 

- 충돌 판정과 애니메이션 기법을 구현
- 게임에서 충돌이 어떻게 적용되는지 충돌 박스 시각화
- 기획과 요구사항은 `docs/PLAN.md`에서 확인
- Python + PyOpenGL (`python/`) 사용

## 실행 방법

필요한 것: Python 3.10 이상, [uv](https://docs.astral.sh/uv/)

```bash
cd python
uv sync                  # 처음 한 번: pygame-ce, PyOpenGL, numpy 설치
uv run marathon.py       # 게임 실행
```

### 조작

화면 아래 줄에 키 안내가 있고, 켜져 있는 키(일시정지, A, S, Z, X, 음소거 D)는 회색 배경에 흰 글자로 표시됩니다.


| 키       | 동작                                                                       |
| ------- | ------------------------------------------------------------------------ |
| `Space` | 시작. 달리는 중에는 일시정지/계속 (끝난 뒤에는 다시 시작)                                       |
| `←` `→` | 좌우로 피하기. 누르고 있으면 가속하고 놓으면 서서히 멈춤                                         |
| `↑`     | 점프. 살짝 누르면 작게, 꾹 누르면 높게 뜀. 달리던 속도를 유지한 채 날아가고, 공중에서도 좌우로 움직일 수 있음        |
| `↓`     | 슬라이드. 누르고 있는 동안 계속 슬라이드 (낮은 바 아래로 통과)                                    |
| `A`     | 플레이어 박스(하늘색), 구간 마진을 더한 판정 박스(노란 점선), 모든 장애물 박스 표시 켜기/끄기 (기본 꺼짐)         |
| `S`     | 충돌 시 화면 흔들림 켜기/끄기                                                        |
| `D`     | 소리(효과음과 배경음악) 끄기/켜기                                                      |
| `Z`     | 도로 위 경로 표시(트랙 띠, 화살표, 지나온 자취) 켜기/끄기 (기본 켜짐)                              |
| `X`     | 애니메이션 블렌딩 패널 켜기/끄기. `1` `2` `3`: cross-fade 시간 0.0 / 0.2 / 1.0초, `0`: 자동 |
| `C`     | 다시 시작                                                                    |
| `F12`   | 스크린샷                                                                     |
| `Esc`   | 종료                                                                       |


전진은 자동으로 움직입니다. 가야 할 길은 도로 위에 구간 색 띠, 가장자리 레일, 진행 방향 화살표, 코너 꺾임 화살표로 보이고, 지나온 자리는 청록색 자취로 남습니다. 허들은 점프, 낮은 바는 슬라이드, 벽은 양옆으로 미끄러지니 벽이 없는 쪽으로 피해서 지나갑니다(구간이 올라갈수록 빨리 미끄러집니다). 결승선을 지나면 팡파르와 함께 색종이와 불꽃놀이가 터지고 카메라가 천천히 돕니다. 차선을 가로지르는 자동차, 강아지 떼, 다른 러너는 출발한 쪽에 서 있으면 피할 수 있습니다. 장애물에 닿지 않고 5개를 연속으로 지나가거나 다음 구간에 들어서면 금빛 보상 이펙트(불꽃 샤워, 효과음, 문구)가 터집니다. 부딪히면 HP(하트)가 하나 줄고 휘청거리며 느려집니다. 구간 끝의 급수대 근처에서 길 오른쪽 가장자리로 달리면 작업자가 내민 물을 받아 HP를 회복합니다. 경로는 `route.json`에 미리 정해져 있고, 도로 위에 구간 색 점선으로 그려져 있으며 화면 위에 다음 코너 방향과 거리가 나옵니다. 코스는 3개 구간이며 뒤로 갈수록 충돌 판정 영역(margin)이 커집니다(0.00 / 0.15 / 0.30 m).

## 구현한 그래픽스 기법

- **충돌 (collision):** `python/collision3d.py`.
  - 높이를 포함한 3D AABB 겹침 검사에 구간별 margin(장애물 박스를 모든 방향으로 키움) 추가함
  - 충돌한 순간 2초 동안 플레이어 위에 충돌 박스 시각화(`python/viz.py`)
- **애니메이션 (animation)**
  - 기본으로 제공된glTF 스키닝과 `Animator`를 확장해 달리기, 점프, 낙하, 슬라이드, 휘청거림 상태 기계(`python/runner.py`)에 연결
  - `N`키 패널(`python/animhud.py`)이 cross-fade의 두 클립 가중치를 막대로 보여줌
- **기타:** 가변 점프와 관성이 있는 좌우 이동, 거리 컬링과 그림자 컬링(마을 물체 860여 개), 텍스트용 작은 HUD 셰이더(`python/hud.py`).

## 파일 구성



```text
p3_3d/
├── README.md              
├── ASSETS.md              에셋 전체 목록과 라이선스
├── CLAUDE.md              AI 코딩 도구용 작업 안내
├── route.json             마라톤 경로(꺾이는 점의 좌표)
├── scene.json             스타터 마을 배치 (스타터)
├── town.json              scene.json을 2x2로 이어 붙인 마을 (tools/make_town.py가 생성)
├── docs/
│   ├── PLAN.md            기획서(요구사항 R1~R8, 변경 기록)
│   └── perf.json          perf.py의 프레임 시간 측정 결과
├── tools/
│   ├── make_bgm.py        배경음악, 경적, 보상 차임, 팡파르 합성
│   └── make_town.py       town.json 생성
├── python/
│   ├── pyproject.toml, uv.lock
│   ├── marathon.py        실행 진입점: 장면, 입력, 카메라, HUD
│   ├── course.py          코스 경로, 장애물, 구간 margin, 급수대
│   ├── world.py           경로 위 이동, 충돌, HP, 급수, 보상, 결승
│   ├── runner.py          러너 상태 기계와 이동 물리
│   ├── collision3d.py     AABB + margin 충돌 판정
│   ├── npc.py             가로지르는 NPC 러너, 자동차, 강아지 떼
│   ├── autopilot.py       코스를 스스로 달리는 입력 생성기
│   │   ── 표시 ──
│   ├── renderer.py        렌더러
│   ├── hud.py             2D HUD
│   ├── viz.py             충돌 박스 시각화
│   ├── feedback.py        충돌 피드백(문구, 소리, 흔들림)
│   ├── animhud.py         애니메이션 블렌딩 패널
│   ├── effects.py         결승, 보상 파티클
│   ├── trackviz.py        도로 위 경로 표시와 지나온 자취
│   ├── boxmodel.py        장애물용 색 박스 모델
│   ├── sound.py           효과음과 배경음악
│   ├── camera.py          행렬 도우미와 3인칭 따라가기 카메라
│   ├── perf.py            전 코스 프레임 시간 측정
│   ├── main.py, actors.py, physics.py, minimap.py, scene.py, gltf.py   (스타터)
│   └── tests/             단위 테스트 12개 파일 (R1~R5, R7, R8과 보상, 키, 경로 표시 등)
└── assets/
    ├── models/            Kenney CC0 3D 모델(GLB)과 키트별 License.txt
    │   ├── mini-characters/    플레이어, 작업자, NPC 러너
    │   ├── cube-pets/          강아지
    │   ├── car-kit/            자동차
    │   ├── city-kit-suburban/  주택, 길, 나무
    │   ├── city-kit-roads/     도로, 가로등, 신호등
    │   ├── city-kit-commercial/ 상가
    │   └── nature-kit/         나무, 바위, 꽃
    └── sounds/
        ├── *.wav               게임에서 쓰는 효과음, bgm.wav, fanfare.wav, horn.wav, reward.wav
        ├── sounds.json         역할별 파일과 음량
        └── library/            CC0 효과음 라이브러리
```



주요 파일의 역할


| 경로                                                          | 내용                                            |
| ----------------------------------------------------------- | --------------------------------------------- |
| `python/marathon.py`                                        | 실행 진입점. 장면, 카메라, HUD, 입력                      |
| `python/world.py`                                           | 게임 규칙 (경로 위 이동, 충돌, HP, 급수). OpenGL 없음        |
| `python/runner.py`                                          | 러너 상태 기계와 이동 물리. OpenGL 없음                    |
| `python/course.py`                                          | 코스 경로, 장애물 배치, 구간 margin, 급수대. OpenGL 없음      |
| `python/collision3d.py`                                     | AABB + margin 충돌 판정                           |
| `python/viz.py`, `feedback.py`, `animhud.py`, `hud.py`      | 학습 시각화, 충돌 피드백, 블렌딩 패널, 2D HUD                |
| `python/trackviz.py`                                        | 도로 위 경로 표시(트랙 띠, 레일, 화살표)와 플레이어가 지나온 자취       |
| `python/effects.py`                                         | 결승 색종이와 불꽃놀이 파티클                              |
| `python/autopilot.py`, `perf.py`                            | 코스를 스스로 달리는 입력 생성기, 프레임 시간 측정                 |
| `python/tests/`                                             | 단위 테스트 (요구사항 R1\~R5, R7, R8)                  |
| `route.json`                                                | 마라톤 경로(꺾이는 점의 좌표). 미리 정해 둔 경로이며 고치면 코스가 바뀜    |
| `tools/make_bgm.py`, `assets/sounds/bgm.wav`, `fanfare.wav` | 배경음악(직접 작곡한 8비트 풍 반복곡)과 결승 팡파르를 합성하는 스크립트와 결과 |
| `tools/make_town.py`, `town.json`                           | 스타터 마을을 2 × 2로 이어 붙여 만든 장면                    |
| `docs/`                                                     | 기획서, 구현 계획서, 성능 측정 결과(`perf.json`)            |


## 테스트와 측정

```bash
cd python
uv run python -m unittest discover tests     # 97개, 10초 안팎
uv run perf.py                               # 오토파일럿으로 코스 전체를 달리며 프레임 시간 측정 (약 2분)
```

`perf.py`는 결과를 `docs/perf.json`에 작성



## 개발과 시연에 쓰는 환경 변수


| 변수                                  | 뜻                                      |
| ----------------------------------- | -------------------------------------- |
| `CG_AUTO=1`                         | 오토파일럿이 대신 달림                           |
| `CG_MISTAKE=hurdle,bar,wall`        | 오토파일럿이 그 종류의 장애물을 일부러 실패               |
| `CG_S=150`                          | 코스의 150 m 지점에서 시작                      |
| `CG_SHOT=파일.png`, `CG_SHOT_SEC=2.0` | 창을 숨기고 그 시간이 지난 장면을 저장한 뒤 종료           |
| `CG_BOXES=1`                        | 모든 장애물 박스를 처음부터 표시 (A키와 같음)            |
| `CG_LOG=파일.jsonl`                   | 게임이 끝나면 이벤트 로그(충돌, 상태 전환, 회복, 피드백)를 저장 |


## 출처와 라이선스

이 작품에 새로 내려받은 에셋은 없습니다. Starter Pack에 들어 있던 에셋 중 아래만 쓰고, 쓰지 않는 모델과 소리는 지웠습니다. 외부 에셋은 모두 **CC0**(Creative Commons Zero, 출처 표기 없이 수정, 공개, 상업적 사용 가능)이고, 그래도 출처를 적습니다. 각 키트의 원본 `License.txt`는 `assets/models/<키트>/`와 `assets/sounds/library/<폴더>/`에 있습니다.

### 3D 모델 (Kenney, [https://kenney.nl](https://kenney.nl), CC0)


| 쓴 곳                               | 모델                                             | 키트                                                                                                                                                                                                                                                                              |
| --------------------------------- | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 달리는 플레이어                          | `mini-characters/character-female-b.glb`       | [Mini Characters 2.0](https://kenney.nl/assets/mini-characters)                                                                                                                                                                                                                 |
| 급수대 작업자, NPC 러너                   | `character-worker.glb`, `character-male-c.glb` | Mini Characters 2.0                                                                                                                                                                                                                                                             |
| 강아지 떼                             | `cube-pets/animal-dog.glb`                     | [Cube Pets 2.0](https://kenney.nl/assets/cube-pets)                                                                                                                                                                                                                             |
| 가로지르는 자동차                         | `car-kit/taxi.glb`, `car-kit/delivery.glb`     | [Car Kit 3.1](https://kenney.nl/assets/car-kit)                                                                                                                                                                                                                                 |
| 마을 배경(주택, 상가, 도로, 가로등, 나무, 주차된 차) | `town.json`이 쓰는 모델                             | [City Kit Suburban 2.0](https://kenney.nl/assets/city-kit-suburban), [City Kit Roads 2.2](https://kenney.nl/assets/city-kit-roads), [City Kit Commercial 2.1](https://kenney.nl/assets/city-kit-commercial), [Nature Kit 2.1](https://kenney.nl/assets/nature-kit), Car Kit 3.1 |


- 마을 배치는 Starter Pack의 `scene.json`을 `tools/make_town.py`로 2 × 2로 이어 붙임

### 효과음


| 소리                          | 파일                                                                        | 출처                                                                                                                                             | 라이선스                                |
| --------------------------- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- |
| 발소리, 착지, 충돌, 시작과 선택, 이동     | `step_hard_*`, `step_grass_*`, `bounce_*`, `wall_*`, `select_0`, `move_0` | Kenney [Impact Sounds](https://kenney.nl/assets/impact-sounds), [Interface Sounds](https://kenney.nl/assets/interface-sounds)                  | CC0                                 |
| 강아지 짖는 소리                   | `bark_0..1`                                                               | OpenGameArt "dog barking mono" by HaelDB, [https://opengameart.org/content/dog-barking-mono](https://opengameart.org/content/dog-barking-mono) | CC0 (OGA-BY 3.0과 이중 라이선스 중 CC0를 따름) |
| 점프 소리                       | `throw_0..1`                                                              | earshot 0.4.1([https://github.com/Leonxlnx/earshot)의](https://github.com/Leonxlnx/earshot)의) 소리 은행을 코드로 렌더링                                    | earshot 코드는 MIT. 녹음이 아니라 코드로 만든 소리  |
| 배경음악, 자동차 경적, 보상 차임, 결승 팡파르 | `bgm.wav`, `horn.wav`, `reward.wav`, `fanfare.wav`                        | 직접 작곡하고 `tools/make_bgm.py`가 사각파, 삼각파, 노이즈로 합성. 어떤 게임의 곡도 가져오지 않음                                                                              | 직접 만든 소리 (CC0로 사용 가능)               |


### 코드로 만든 것과 글꼴

- 장애물(허들, 낮은 바, 벽), 급수 컵, 선: 색 박스(`python/boxmodel.py`)
- 결승 색종이, 불꽃놀이, 보상 파티클, 도로 위 경로 표시: 코드로 그린 도형
- HUD 하트: 코드에서 만든 7 × 6 픽셀 이미지
- 글꼴: 실행하는 컴퓨터의 시스템 글꼴(macOS AppleSDGothicNeo 등)을 불러 쓰고, 저장소에 글꼴 파일은 없습니다.

전체 목록과 정리 내용은 `ASSETS.md` 에서 확인 가능합니다.