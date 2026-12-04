# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

PNU 컴퓨터 그래픽스 P3: Python + PyOpenGL로 만든 3D 장애물 마라톤 게임. 기획은 `docs/PLAN.md`(요구사항 R1~R8), 구현 기록은 `docs/IMPLEMENTATION.md`. 영상과 보고서는 사용자가 직접 만든다(녹화 기능과 보고서는 만들지 않는다).

## 명령 (모두 `python/`에서 실행)

```bash
uv sync                                              # 처음 한 번
uv run marathon.py                                   # 게임 실행
uv run python -m unittest discover tests             # 전체 테스트(GL 없이 1~10초)
uv run python -m unittest tests.test_collision.SectionMargin   # 테스트 하나
uv run perf.py                                       # 오토파일럿으로 전 코스를 달려 fps 측정, docs/perf.json 갱신(약 2분, R6 목표 평균 55 fps)
uv run python ../tools/make_bgm.py                   # bgm/fanfare/horn/reward .wav 재합성
uv run python ../tools/make_town.py                  # scene.json을 2x2로 이어 town.json 생성
```

개발용 환경 변수: `CG_AUTO=1`(오토파일럿), `CG_S=150`(코스 150 m 지점에서 시작), `CG_SHOT=파일.png CG_SHOT_SEC=2`(창 숨기고 장면 저장 후 종료), `CG_BOXES=1`, `CG_KEYLOG=1`(키 이벤트 출력), `CG_LOG=파일.jsonl`. 린터는 없다.

## 구조

**GL 없는 시뮬레이션 층**과 **표시 층**이 나뉘어 있고, 테스트와 오토파일럿은 앞쪽만 쓴다(그리기는 가짜 렌더러로 호출 수만 센다). 규칙을 바꿀 때는 표시 쪽이 아니라 이쪽에서 바꾼다.

- `course.py`: `route.json`의 꺾이는 점(x, z)으로 직선 구간을 만든다. **모든 꺾임은 90°**라서 모든 박스가 월드에서도 축에 평행(AABB)하게 유지된다. 구간 3개(길이 1/3씩)마다 충돌 margin(0.10/0.20/0.40)이 다르고, 장애물(`Obstacle`)과 급수대를 배치한다.
- `runner.py` → `world.py`: `Runner.update`가 (앞, 옆) 이동량을 돌려주고 `World`가 경로 위 위치, 충돌, HP/무적, 급수, 보상, 결승을 처리한다. 일어난 일은 `World.events`에 기록되고 `on_hit/on_state/on_heal/on_reward` 관찰자로 표시 층에 전달된다.
- `collision3d.py`: 장애물 박스를 margin만큼 모든 방향으로 키워 겹침을 검사(엄격한 부등호, 닿기만 하면 충돌 아님). 플레이어를 키워도 결과가 같아서 `viz.py`는 플레이어 쪽에 margin 박스를 그린다.
- `npc.py`: 차선을 가로지르는 `Crosser`(러너 `NpcRunner`, `Car`, `DogPack`). `lead` 거리로 출발 시점을 정해서, 플레이어 상자가 닿기 시작하는 순간(`entry`) 상자 뒤쪽 가장자리가 출발한 쪽을 벗어나게 한다. 출발한 쪽이 안전하고 그 쪽은 가장 가까운 벽의 안전한 쪽에 맞춘다(`_start_side`).
- 벽은 `Obstacle.lateral_at(clock)`으로 양옆을 미끄러진다. 위상을 맞춰서 제때 도착하면 벽이 원래 쪽 1.2 m에 오도록 했고, `World.clock`은 시작 위치까지의 시간을 더한 시계다. `OBSTACLES`는 모듈 전역 공유 객체이고 `World`가 `set_time`으로 상태를 바꾸므로, 테스트에서 월드를 새로 만들면 상태가 초기화된다.
- `autopilot.py`: 테스트, `perf.py`, `CG_AUTO`의 입력 생성기. 벽은 도착 시각의 위치를 예측해 피한다. 새 장애물이나 경로를 바꾸면 이 오토파일럿이 코스 전체를 충돌 0회로 완주하는지가 회귀 검사(`test_npc`, `test_crossers`, `test_rewards`)다.
- 표시 층: `marathon.py`(`Game`: 장면, 입력, 카메라, HUD), `renderer.py`(Starter 코드를 고침: 그림자 대상 목록, 정적 물체 캐시, `draw_shapes`의 alpha), `hud.py`, `viz.py`(충돌 박스), `feedback.py`, `effects.py`(파티클, 결승과 보상), `trackviz.py`(도로 위 경로 표시), `animhud.py`, `sound.py`. `main.py`, `actors.py`, `physics.py`, `minimap.py`, `scene.py`, `gltf.py`는 Starter Pack 코드를 그대로 가져다 쓴다.

## 주의할 점

- **키는 글자가 아니라 자판 위치(scancode)로 처리한다** (`marathon.KEY_BY_SCANCODE`). 한글 입력기가 켜져 있으면 예전 `B` 키가 'ㅠ'(key=12640)로 오지만 scancode는 그대로다. 새 키는 이 표에 넣어야 한다.
- 가로지르는 장애물의 위치(`npc.SPECS/CAR_SPECS/PACK_SPECS`의 s)는 고정 장애물 사이 가운데(s = 23 + 14k), 코너와 급수대에서 9 m 이상, 첫 벽 이후여야 한다(`test_crossers`가 검사). `route.json`을 바꾸면 이 값들과 `docs/perf.json`을 다시 맞춰야 한다. 테스트에서 시작 위치를 정할 때는 코너를 넘지 않게 한다(옆 오프셋을 그 구간에 적용하기 때문).
- 성능은 PyOpenGL 호출 수(그려지는 인스턴스 수)가 지배한다. 새 물체는 거리로 걸러 그리고(`CULL`, `NEAR_CROSSER`), 매 프레임 계산이 큰 것은 캐시한다(`TRACK_STEP`).
- 새 효과음은 `assets/sounds/sounds.json`에 역할을 등록해야 `Sound.play(역할)`로 쓸 수 있다. 쓰지 않는 에셋은 일부러 지웠다(`ASSETS.md`). 새 모델이 필요하면 git 기록에서 되살린다.

## 작업 규칙

- 커밋 메시지는 제목 한 줄만, `prefix: 내용` 형식(feat, fix, refactor, docs, style, test, chore), 공동 작성자 줄 없음. 기능마다 따로 커밋한다.
- `docs/IMPLEMENTATION.md`는 커밋하지 않는다(로컬 문서). 사용자가 요청한 기능이나 값을 바꾸면 `docs/PLAN.md` 맨 아래 변경 기록 표에 한 줄 추가하고 `README.md`와 `ASSETS.md`도 맞춘다.
- 오류나 디버깅 요청에는 원인을 단정하지 말고 가설 2~3개와 확인 방법 후보를 제시한 뒤 사용자가 고르게 한다. 응답은 한국어로 한다.
