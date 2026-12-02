# Dice Match Game Analytics

## 실행

저장소 루트에서 Node.js와 Git을 사용합니다. 패키지 설치는 필요 없습니다.

```powershell
node analytics/simulator/run.js --matches 100 --seed 42 --out analytics/output/step22-trial --combinations all
npm.cmd test
```

출력 폴더는 새 폴더 또는 비어 있는 폴더를 지정합니다. `--help`에서 옵션을 확인할 수 있습니다. 기본값은 100경기, 시드 42, `analytics/output/trial`, 모든 조합, 경기당 최대 행동 500회입니다. `--combinations easy-normal,hard-hard`처럼 일부 조합만 선택할 수도 있습니다.

## 실험 조건

- 난이도 조합은 `easy-easy`, `easy-normal`, `easy-hard`, `normal-normal`, `normal-hard`, `hard-hard`입니다. 지정된 순서로 순환 배정하므로 조합별 경기 수 차이는 최대 1입니다.
- 각 조합 내에서 선공 좌석을 번갈아 배정합니다. 혼합 난이도는 두 경기마다 좌석을 교대하여 네 경기마다 두 난이도가 각 좌석에서 한 번씩 선공합니다.
- 엔진 v1.2와 기존 AI를 CommonJS로 직접 호출합니다. 최대 행동 수에는 굴림, 리롤, 리롤 결과 선택, 각 배치가 포함됩니다. 공격과 보상 실드 배치는 엔진이 턴을 마칠 때까지 한 턴으로 셉니다.
- `metadata.json`에는 기본 시드, 엔진 버전, Git HEAD, Node 버전, 실행 조건, 성공·실패 경기 수, 주사위 이벤트 수, 실행 시간이 기록됩니다. Git HEAD는 기준 커밋입니다. 작업 트리의 미커밋 수정 사항을 재현하려면 해당 소스도 보존해야 합니다.
- 실패하면 `failures.json`에 경기 ID, 시드, 좌석별 난이도, 선공, 행동 제한과 원인을 기록합니다. 성공 경기만 두 CSV에 기록하며, 실패가 한 건이라도 있으면 CLI 종료 코드는 1입니다.

### Experiment provenance

- `simulatorVersion`: independent simulator version (1.0.0).
- `rngAlgorithm`: Mulberry32.
- `gitDirty`: whether tracked or non-ignored untracked changes exist.
- `generatedAt`: experiment start time in ISO 8601 UTC.
- Official experiments should use a committed simulator and a clean working tree.
- CSV reproducibility is checked separately from timestamps and runtime.


## 시드와 난수

기본 시드는 부호 없는 32비트 정수입니다. 첫 경기의 시드는 기본 시드이며, 이후 경기마다 1을 더해 2³²로 나눈 나머지를 사용합니다. 경기 시드와 스트림 이름으로 UTF-8 문자열 `dice-match-step22:<경기 시드>:<이름>`을 만들고 SHA-256 해시의 첫 4바이트를 little-endian 정수로 해석합니다. 이름은 `dice`, `ai-0`, `ai-1`입니다.

각 스트림의 Mulberry32는 별도의 32비트 상태를 갖고 [0, 1) 값을 반환합니다. 엔진의 실제 굴림·리롤·공격 보상은 `dice`를, AI의 배치 선택은 행동 좌석별 스트림을 사용합니다. AI의 리롤 결정은 결정적이며, 내부 탐색에서 사용하는 고정 난수는 기존 AI 코드가 관리합니다. 동일한 시드, 배정 조건, 코드 및 실행 환경에서 CSV 행을 재현할 수 있습니다.

## 데이터 사전

플레이어는 좌석 번호 0과 1입니다. CSV는 UTF-8이며 첫 행은 헤더입니다.

| `matches.csv` 필드 | 의미 |
| --- | --- |
| `match_id`, `seed` | 실행 내 1부터 시작하는 경기 키와 경기 시드. 실패한 경기 ID는 CSV에서 비어 있을 수 있습니다. |
| `p0_difficulty`, `p1_difficulty`, `first_player` | 좌석별 AI 난이도와 선공 좌석 |
| `winner`, `is_draw` | 승리 좌석과 무승부 여부. 무승부일 때 승리 좌석은 빈 셀입니다. |
| `p0_total_score`, `p1_total_score` | 엔진이 산출한 최종 총점 |
| `p0_lines_won`, `p1_lines_won` | 좌석별로 이긴 라인 수 |
| `turn_count` | 시작 실드 턴을 포함해 엔진이 완료한 턴 수 |
| `p0_reroll_used`, `p1_reroll_used` | 좌석별 리롤 사용 여부 |
| `p0_attacks`, `p1_attacks` | 좌석별 성공 공격 수 |
| `p0_shields`, `p1_shields` | 시작·보상 실드를 실제 배치한 수. 배치 대상 보드와 관계없이 행동 좌석에 집계합니다. |

| `dice_events.csv` 필드 | 의미 |
| --- | --- |
| `match_id`, `event_id` | 경기 참조와 경기별 1부터 시작하는 순번. 두 값을 합쳐 고유 키로 씁니다. |
| `player` | 주사위를 발생시킨 행동 좌석 |
| `event_type` | `normal_roll` 일반 굴림, `start_shield` 시작 실드, `reward_shield` 공격의 `lastAction.shieldValue`, `reroll_candidate` 리롤 후보 |
| `dice_value` | 실제로 발생한 눈(1~6). AI 탐색 중 가상 주사위는 제외합니다. |
| `original_value` | 리롤 전 눈. 리롤 후보와 다르며, 다른 이벤트에서는 빈 셀입니다. |

## 분석 한계

100경기는 구현 점검용입니다. 승률과 선공 효과를 판단하기에는 표본이 작으며, AI 결과는 실제 이용자 행동을 대표하지 않습니다. 일반 눈의 분포는 `normal_roll`로 확인해야 합니다. 리롤 후보는 원래 눈을 제외한 조건부 표본이며, 공격 보상은 공격이 발생한 경기 상태에서만 관측됩니다. 후속 실험에서는 실패 수와 누락된 경기의 배정도 확인해야 합니다.
