# 미래 자산 전망의 간격과 끝 시점 설정 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 미래 자산 전망에서 간격(2·5·10년)과 끝 시점(1~50년)을 사용자가 정하고, 그 설정을 계좌에 저장한다.

**Architecture:** 월 적립액이 지나가는 경로를 그대로 따른다. `account` 테이블에 정수 컬럼 두 개를 추가하고, 계좌 수정 요청(`PATCH /api/v1/accounts/{id}`)으로 받아, 화면이 그 값으로 표의 행과 그래프를 계산한다. 수익률 계산과 `POST /api/v1/finance/portfolio-return`은 건드리지 않는다.

**Tech Stack:** FastAPI, SQLModel, Alembic, pytest / Next.js, React, zustand, recharts, vitest

**Spec:** `docs/superpowers/specs/2026-12-09-projection-range-design.md`

**작업 위치:** worktree `/Users/jay/workspace/snowball-projection-range`, 브랜치 `feature/projection-range`. 아래 경로는 모두 이 worktree 기준이다. main 머지와 push는 사용자 확인을 받은 뒤에만 한다.

## Global Constraints

- 간격은 2, 5, 10만 허용한다. 끝 시점은 1 이상 50 이하 정수만 허용한다.
- 기본값은 간격 10, 끝 시점 30이다. 설정을 건드리지 않은 계좌의 화면은 지금과 똑같이 10·20·30년이 보여야 한다.
- 컬럼 이름은 `projection_interval_years`, `projection_end_years`다. 화면의 계좌 타입과 요청·응답도 같은 이름을 쓴다.
- 간격이나 끝 시점을 바꿔도 수익률 요청(`portfolio-return`)이 나가면 안 된다.
- 테스트를 먼저 쓴다(실패 확인 → 구현 → 통과 확인). 커버리지는 백엔드·프론트엔드 모두 100%이고 커밋 훅이 강제한다.
- 기존 테스트가 실패하면 테스트를 고치지 말고 멈춰서 사용자에게 보고한다. 단, 이 계획이 명시한 변경(계좌 fixture에 새 필드 추가, 그래프에 새 prop 전달)은 예외다.
- 커밋 메시지는 `<type>(<scope>): <subject>` 형식이고 끝에 `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`를 붙인다.
- React 코드를 쓰는 작업(Task 4~6)은 시작 전에 `/vercel-react-best-practices`와 `/vercel-composition-patterns`를 읽는다. 모든 구현 작업은 `superpowers:test-driven-development`를 따른다.

## 전체 완료조건

아래 명령이 모두 통과해야 한다. 마지막 작업(Task 7)에서 실제로 실행하고 출력을 확인한다.

| 확인 | 명령 | 통과 기준 |
|---|---|---|
| 백엔드 테스트 | `cd backend && uv run pytest` | 실패 0, 커버리지 100% |
| 백엔드 린트 | `cd backend && uv run ruff check .` | 오류 0 |
| 프론트엔드 테스트 | `cd frontend && npm run test:coverage` | 실패 0, 커버리지 100% |
| 타입 검사 | `cd frontend && npx tsc --noEmit` | 오류 0 |
| 프론트엔드 린트 | `cd frontend && npm run lint` | 오류 0 |
| 옛 이름 잔재 | `grep -rn "HORIZONS\|MAX_YEARS" frontend/src frontend/tests` | 결과 없음 |
| 화면 확인 | 로컬에서 대시보드를 띄워 "2년 간격 · 10년"과 "2년 간격 · 50년"을 고름 | 표가 5행 / 25행(표 안 스크롤), 그래프 글자가 겹치지 않음, 새로고침 뒤에도 유지 |

## Review Focus

설계 문서가 직접 말하지 않지만 실제 사용에서 부딪힐 가능성이 높은 경우다. 각 항목의 테스트는 해당 작업에 들어 있다.

1. **화면이 서버보다 먼저 배포된 경우**: 계좌 응답에 새 필드가 없다. 전망 영역은 빈 표나 `NaN`이 아니라 기본값(10년 간격 · 30년)으로 보여야 한다. → Task 6
2. **끝 시점 입력을 비운 채 벗어난 경우**: 요청을 보내지 않고 입력란이 이전 값으로 돌아와야 한다. → Task 6
3. **이전 버전에서 저장된 게스트 브라우저 저장소**: 새 키가 없다. 기본값으로 읽혀야 한다. → Task 5
4. **끝 시점이 간격보다 짧은 경우**(10년 간격 · 1년): 표는 "1년 뒤" 한 행, 그래프는 점 두 개(지금, 1년)로 그려져야 한다. → Task 3, Task 4
5. **두 값 중 하나만 고치는 요청**: 간격만 보낸 `PATCH`가 끝 시점과 월 적립액을 바꾸면 안 된다. → Task 2

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `backend/src/snowball/domain/enums.py` | 간격 열거형 `ProjectionInterval` 추가 |
| `backend/src/snowball/domain/entities.py` | `Account`에 두 필드 |
| `backend/src/snowball/adapters/db/models.py` | `AccountModel`에 두 컬럼과 값 제약 |
| `backend/src/snowball/adapters/db/repositories.py` | 엔티티 변환과 `save` 양쪽 |
| `backend/alembic/versions/0006_projection_range_add_projection_range.py` | 새 마이그레이션 |
| `backend/src/snowball/adapters/api/dtos.py` | `AccountUpdate`, `AccountResponse` |
| `backend/src/snowball/adapters/api/routes.py` | 계좌 계산 응답과 `PATCH` |
| `frontend/src/lib/projection.ts` | 행 목록·그래프 글자 지점 계산, `HORIZONS`·`MAX_YEARS` 제거 |
| `frontend/src/components/ProjectionChart.tsx` | 글자 지점을 prop으로 받음 |
| `frontend/src/types.ts`, `frontend/src/lib/store.ts`, `frontend/src/lib/hooks/useAccounts.ts`, `useAssetActions.ts`, `usePortfolioData.ts` | 두 값의 상태·저장·수정 |
| `frontend/src/components/FutureProjection.tsx`, `frontend/src/app/page.tsx` | 입력 UI와 연결 |
| `README.md`, `CLAUDE.md` | 기능·배포 순서 기록 |

---

### Task 1: 계좌에 간격·끝 시점 컬럼 추가 (도메인, DB)

**Files:**
- Modify: `backend/src/snowball/domain/enums.py`, `backend/src/snowball/domain/entities.py:38-45`, `backend/src/snowball/adapters/db/models.py:28-36`, `backend/src/snowball/adapters/db/repositories.py:82-90,134-155`
- Create: `backend/alembic/versions/0006_projection_range_add_projection_range.py`
- Test: `backend/tests/unit/infrastructure/test_alembic.py`, `backend/tests/integration/test_repositories.py`

**Interfaces:**
- Produces:
  - `ProjectionInterval(IntEnum)`: `YEARS_2 = 2`, `YEARS_5 = 5`, `YEARS_10 = 10` (`domain/enums.py`)
  - `Account.projection_interval_years: ProjectionInterval = ProjectionInterval.YEARS_10`, `Account.projection_end_years: int = 30` (`monthly_contribution` 바로 아래)
  - 마이그레이션 개정 번호 `0006_projection_range`, 이전 개정 `0005_monthly_price_tables`
  - 값 제약 이름 `ck_account_projection_interval`, `ck_account_projection_end_years`

- [ ] **Step 1: 변경 전 기준 확보** — `cd backend && uv run pytest` 실행, 모두 통과하는지 확인. 실패가 있으면 멈추고 보고한다.

- [ ] **Step 2: 실패하는 테스트 작성**

`test_alembic.py`에 추가 (같은 파일의 `test_0004_adds_monthly_contribution_defaulting_to_zero`와 같은 방식으로 DB를 준비한다):

```python
def test_0006_adds_projection_range_with_current_screen_defaults(tmp_path):
    # Given: 0005까지 올린 DB에 계좌 한 줄
    # When: head까지 올림
    # Then: 그 계좌의 projection_interval_years == 10, projection_end_years == 30

def test_0006_rejects_out_of_range_projection_values(tmp_path):
    # head까지 올린 DB에서 아래 UPDATE가 각각 IntegrityError
    #   projection_interval_years = 3
    #   projection_end_years = 0
    #   projection_end_years = 51

def test_create_all_db_stamped_at_0005_upgrades_to_head(tmp_path):
    # Given: SQLModel.metadata.create_all 로 만든 DB를 0005로 stamp
    # When: head까지 올림 → 오류 없이 끝남 (컬럼이 이미 있으면 건너뜀)

def test_downgrade_to_0005_removes_projection_columns(sqlite_url):
    # head → 0005_monthly_price_tables 로 내리면 두 컬럼이 없고, 다시 올리면 생김
```

`test_repositories.py`에 추가:

```python
def test_account_projection_range_defaults_when_not_given(session):
    # 값 없이 저장한 계좌를 다시 읽으면 ProjectionInterval.YEARS_10, 30

def test_account_projection_range_round_trips_on_create_and_update(session):
    # 생성: (YEARS_2, 10) 저장 후 조회 → 같은 값, 간격은 ProjectionInterval 타입
    # 수정: (YEARS_5, 12)로 바꿔 save 후 조회 → 같은 값
```

- [ ] **Step 3: 실패 확인** — `cd backend && uv run pytest tests/unit/infrastructure/test_alembic.py tests/integration/test_repositories.py -k "projection or 0006 or 0005" --no-cov -v`. 기대: 새 테스트가 컬럼·필드 없음으로 실패.

- [ ] **Step 4: 구현**
  - `enums.py`: `ProjectionInterval(IntEnum)` 추가.
  - `entities.py`: `Account`에 두 필드 추가. 엔티티는 값을 검증하지 않는다(월 적립액과 같음).
  - `models.py`: `AccountModel`에 정수 컬럼 두 개(`server_default` "10", "30")와 `__table_args__`의 `CheckConstraint` 두 개. 제약 식은 `projection_interval_years IN (2, 5, 10)`, `projection_end_years BETWEEN 1 AND 50`. 모델의 컬럼 타입은 `int`로 둔다(열거형으로 두면 SQLModel이 이름 문자열로 저장한다).
  - `repositories.py`: `_to_entity`에서 `ProjectionInterval(model.projection_interval_years)`로 변환하고, `save`의 수정·생성 양쪽에 두 값을 싣는다.
  - 마이그레이션: `0004_monthly_contribution_add_monthly_contribution.py`와 같은 구조. `projection_interval_years` 컬럼이 이미 있으면 `upgrade` 전체를 건너뛴다. `batch_alter_table("account")` 안에서 컬럼 두 개(NOT NULL, `server_default`)와 값 제약 두 개를 추가한다. `downgrade`는 제약과 컬럼을 지운다.

- [ ] **Step 5: 통과 확인** — `cd backend && uv run pytest`. 기대: 실패 0, 커버리지 100%. `test_alembic_check_no_drift`와 `test_every_revision_id_fits_alembic_version_column`도 통과해야 한다.

- [ ] **Step 6: 커밋** — `feat(db): add projection interval and end year columns to account`

---

### Task 2: 계좌 조회·수정 API에 두 값 싣기

**Files:**
- Modify: `backend/src/snowball/adapters/api/dtos.py:52-64`, `backend/src/snowball/adapters/api/routes.py:199-209,245-251`
- Test: `backend/tests/e2e/test_accounts.py`

**Interfaces:**
- Consumes: Task 1의 `ProjectionInterval`, `Account`의 두 필드
- Produces: 계좌 응답 JSON의 `projection_interval_years`(2·5·10), `projection_end_years`(정수). `PATCH /api/v1/accounts/{id}` 본문에 두 키를 각각 선택적으로 받는다.

- [ ] **Step 1: 실패하는 테스트 작성** (`test_accounts.py`, 같은 파일의 월 적립액 테스트와 같은 client·인증 fixture 사용)

```python
def test_account_list_returns_default_projection_range(...):
    # 새 계좌 조회 → projection_interval_years == 10, projection_end_years == 30

def test_patch_account_updates_projection_range(...):
    # PATCH {"projection_interval_years": 2, "projection_end_years": 10} → 200
    # 다시 조회 → 2, 10

def test_patch_interval_only_keeps_end_years_and_contribution(...):
    # 먼저 월 적립액 500000, 끝 시점 12 로 설정
    # PATCH {"projection_interval_years": 5} → 끝 시점 12, 월 적립액 500000 그대로

@pytest.mark.parametrize("body", [
    {"projection_interval_years": 3},
    {"projection_interval_years": 0},
    {"projection_end_years": 0},
    {"projection_end_years": 51},
    {"projection_end_years": 12.5},
    {"projection_end_years": -1},
])
def test_patch_account_rejects_invalid_projection_range(..., body):
    # → 422, 저장된 값은 바뀌지 않음
```

- [ ] **Step 2: 실패 확인** — `cd backend && uv run pytest tests/e2e/test_accounts.py -k projection --no-cov -v`. 기대: 응답에 키 없음 / `extra="forbid"`로 422.

- [ ] **Step 3: 구현**
  - `AccountUpdate`: `projection_interval_years: ProjectionInterval | None = None`, `projection_end_years: int | None = Field(default=None, ge=1, le=50)`.
  - `AccountResponse`: `projection_interval_years: ProjectionInterval = ProjectionInterval.YEARS_10`, `projection_end_years: int = 30`.
  - `routes.py`: `AccountCalculatedResponse(...)` 생성에 두 값을 싣고, `update_account`에서 값이 `None`이 아니면 반영한다(월 적립액과 같은 자리).

- [ ] **Step 4: 통과 확인** — `cd backend && uv run pytest && uv run ruff check .`. 기대: 실패 0, 커버리지 100%, 린트 오류 0.

- [ ] **Step 5: 커밋** — `feat(api): accept and return projection interval and end year on accounts`

---

### Task 3: 행 목록과 그래프 글자 지점 계산 (화면 쪽 순수 함수)

**Files:**
- Modify: `frontend/src/lib/projection.ts`
- Test: `frontend/tests/lib/projection.test.ts`

**Interfaces:**
- Produces (모두 `lib/projection.ts`에서 export):
  - `INTERVAL_OPTIONS = [2, 5, 10] as const`, `type ProjectionInterval = (typeof INTERVAL_OPTIONS)[number]`
  - `DEFAULT_INTERVAL_YEARS = 10`, `DEFAULT_END_YEARS = 30`, `MIN_END_YEARS = 1`, `MAX_END_YEARS = 50`, `MAX_CHART_LABELS = 6`
  - `buildHorizons(intervalYears: number, endYears: number): number[]`
  - `pickLabelYears(horizons: number[]): number[]`
  - `isValidInterval(value: unknown): value is ProjectionInterval`, `isValidEndYears(value: unknown): value is number`
  - `buildGrowthSeries(start, annualReturn, monthly, endYears = DEFAULT_END_YEARS): GrowthPoint[]`
- 이 작업에서는 `HORIZONS`와 `MAX_YEARS`를 지우지 않는다. 아직 그래프와 전망 컴포넌트가 쓰고 있다(Task 6에서 지운다).

- [ ] **Step 1: 변경 전 기준 확보** — `cd frontend && npm run test:coverage`, `npx tsc --noEmit` 모두 통과 확인.

- [ ] **Step 2: 실패하는 테스트 작성**

```ts
describe('buildHorizons', () => {
  it.each([
    [10, 30, [10, 20, 30]],
    [2, 10, [2, 4, 6, 8, 10]],
    [5, 12, [5, 10, 12]],       // 배수가 아닌 끝 시점은 마지막 행
    [10, 3, [3]],               // 끝 시점이 간격보다 짧음
    [10, 1, [1]],
    [5, 50, [5, 10, 15, 20, 25, 30, 35, 40, 45, 50]],
  ])('간격 %i년, 끝 %i년', (interval, end, expected) => {
    expect(buildHorizons(interval, end)).toEqual(expected);
  });
  it('2년 간격 50년은 25행이고 마지막이 50이다', () => { /* length 25, at(-1) 50 */ });
});

describe('pickLabelYears', () => {
  it('6개 이하면 그대로 돌려준다', () => {
    expect(pickLabelYears([2, 4, 6, 8, 10])).toEqual([2, 4, 6, 8, 10]);
    expect(pickLabelYears([5, 10, 15, 20, 25, 30])).toHaveLength(6);
  });
  it('25행이면 10·20·30·40·50만 고른다', () => {
    expect(pickLabelYears(buildHorizons(2, 50))).toEqual([10, 20, 30, 40, 50]);
  });
  it('15행이면 6·12·18·24·30을 고른다', () => {
    expect(pickLabelYears(buildHorizons(2, 30))).toEqual([6, 12, 18, 24, 30]);
  });
  it('배수가 아닌 끝 시점도 항상 포함한다', () => {
    expect(pickLabelYears(buildHorizons(5, 48)).at(-1)).toBe(48);
  });
  it('빈 목록은 빈 목록', () => { expect(pickLabelYears([])).toEqual([]); });
});

describe('isValidInterval / isValidEndYears', () => {
  // isValidInterval: 2·5·10 true / 3, 0, '2', undefined false
  // isValidEndYears: 1, 30, 50 true / 0, 51, 12.5, NaN, '30', undefined false
});

describe('buildGrowthSeries', () => {
  it('끝 시점을 주면 0년부터 그 해까지 만든다', () => { /* (…, 12) → length 13, at(-1).year 12 */ });
  it('끝 시점 1년이면 점이 두 개다', () => { /* length 2 */ });
  it('끝 시점을 안 주면 30년까지다', () => { /* length 31 */ });
});
```

- [ ] **Step 3: 실패 확인** — `cd frontend && npx vitest run tests/lib/projection.test.ts`. 기대: export 없음으로 실패.

- [ ] **Step 4: 구현** — `pickLabelYears`만 계산식을 정해 둔다. 나머지는 시그니처와 테스트대로 쓴다.

```ts
export function pickLabelYears(horizons: number[]): number[] {
  if (horizons.length <= MAX_CHART_LABELS) return horizons;
  const step = Math.ceil(horizons.length / MAX_CHART_LABELS);
  // 끝 시점부터 거꾸로 step 칸마다 하나씩 고른다.
  return horizons.filter((_, i) => (horizons.length - 1 - i) % step === 0);
}
```

- [ ] **Step 5: 통과 확인** — `cd frontend && npm run test:coverage && npx tsc --noEmit`. 기대: 실패 0, 커버리지 100%.

- [ ] **Step 6: 커밋** — `feat(ui): compute projection rows and chart label years from interval and end year`

---

### Task 4: 그래프가 글자 지점을 받아 그리기

**Files:**
- Modify: `frontend/src/components/ProjectionChart.tsx`, `frontend/src/components/FutureProjection.tsx` (그래프 호출 한 줄)
- Test: `frontend/tests/components/ProjectionChart.test.tsx`

**Interfaces:**
- Consumes: Task 3의 `buildGrowthSeries`, `pickLabelYears`, `buildHorizons`
- Produces: `ProjectionChart` props `{ series: GrowthPoint[]; showContribution: boolean; labelYears: number[] }`. 끝 시점은 `series`의 마지막 해에서 읽는다.

- [ ] **Step 1: 실패하는 테스트 작성** — 기존 테스트의 렌더 호출에 `labelYears={[10, 20, 30]}`을 더하고(이 계획이 명시한 변경), 아래를 추가한다. 금액 글자를 세는 방법은 기존 `'10·20·30년 지점에만 금액을 적는다'` 테스트를 따른다.

```ts
it('대체 설명에 끝 시점을 적는다', () => {
  // series = buildGrowthSeries(10_000_000, 0.07, 500_000, 12), labelYears [5, 10, 12]
  // → getByRole('img', { name: '12년 자산 성장 그래프' })
});
it('labelYears 지점에만 금액을 적는다', () => {
  // 50년 series, labelYears [10, 20, 30, 40, 50] → 금액 글자 5개
});
it('마지막 지점의 금액은 오른쪽 끝에 맞춘다', () => {
  // 끝 시점 12년 → 12년 지점 글자의 text-anchor 가 'end', 나머지는 'middle'
});
it('끝 시점 1년이면 금액을 한 곳에만 적는다', () => {
  // series 길이 2, labelYears [1] → 금액 글자 1개, 오류 없이 그려짐
});
```

- [ ] **Step 2: 실패 확인** — `cd frontend && npx vitest run tests/components/ProjectionChart.test.tsx`.

- [ ] **Step 3: 구현**
  - `HORIZONS` import를 지우고 `labelYears` prop을 쓴다. 가로축 `ticks`는 `[0, ...labelYears]`, 금액 글자는 해가 `labelYears`에 들어 있는 점에만, 오른쪽 맞춤은 `series`의 마지막 해에만 적용한다.
  - 대체 설명은 `` `${끝 시점}년 자산 성장 그래프` ``.
  - 글자를 그리는 함수가 `labelYears`를 써야 하므로 컴포넌트 밖 상수 대신 `useMemo`로 만든다.
  - `FutureProjection.tsx`는 이 작업에서 `<ProjectionChart ... labelYears={[...HORIZONS]} />`만 넘기게 고친다(동작은 그대로, Task 6에서 교체).

- [ ] **Step 4: 통과 확인** — `cd frontend && npm run test:coverage && npx tsc --noEmit && npm run lint`. 기대: 실패 0, 커버리지 100%.

- [ ] **Step 5: 커밋** — `feat(ui): draw projection chart labels at given years`

---

### Task 5: 화면의 계좌 상태·게스트 저장·수정 함수

**Files:**
- Modify: `frontend/src/types.ts:24-29`, `frontend/src/lib/store.ts`, `frontend/src/lib/hooks/useAccounts.ts:34-77`, `frontend/src/lib/hooks/useAssetActions.ts` (`updateMonthlyContribution` 아래), `frontend/src/lib/hooks/usePortfolioData.ts:19-30,76`
- Test: `frontend/tests/lib/store.test.ts`, `frontend/tests/hooks/useAccounts.test.ts`, `frontend/tests/hooks/useAssetActions.test.ts`
- 계좌 fixture에 새 필드 두 개 추가(타입 오류가 나는 곳만): `frontend/tests/components/` 아래 `AccountHeader`, `AccountTabs`, `AssetTable`, `FutureProjection`, `PresetManagerModal`, `SummarySection` 테스트와 `frontend/tests/hooks/usePortfolioData-replaceAccount.test.ts`, `frontend/tests/integration/Home.test.tsx`

**Interfaces:**
- Consumes: Task 3의 `ProjectionInterval`, `isValidInterval`, `isValidEndYears`, `DEFAULT_INTERVAL_YEARS`, `DEFAULT_END_YEARS`
- Produces:
  - `Account.projection_interval_years: ProjectionInterval`, `Account.projection_end_years: number` (`types.ts`, 필수 필드)
  - `type ProjectionRangePatch = { projection_interval_years?: ProjectionInterval; projection_end_years?: number }` (`types.ts`)
  - 게스트 저장소: 상태 `projectionIntervalYears`(기본 10), `projectionEndYears`(기본 30), 함수 `setProjectionRange(patch: ProjectionRangePatch): void`
  - `updateProjectionRange(accountId: number, patch: ProjectionRangePatch): Promise<void>` — `useAssetActions`가 돌려주고 `usePortfolioData`가 그대로 내보낸다.

- [ ] **Step 1: 실패하는 테스트 작성**

`store.test.ts`:
```ts
it('간격과 끝 시점의 기본값은 10과 30이다', ...);
it('setProjectionRange 는 준 값만 바꾼다', () => { /* {projection_end_years: 12} → 끝 12, 간격 10 그대로 */ });
it('reset 은 간격과 끝 시점도 기본값으로 되돌린다', ...);
it('새 키가 없는 예전 저장 내용을 읽어도 기본값이 채워진다', () => {
  // localStorage 'portfolio-storage' 에 {state:{assets:[],cash:0,monthlyContribution:5},version:0} 를 넣고
  // usePortfolioStore.persist.rehydrate() → projectionIntervalYears 10, projectionEndYears 30, monthlyContribution 5
});
```

`useAccounts.test.ts`:
```ts
it('게스트 계좌에 저장소의 간격과 끝 시점을 싣는다', ...); // 저장소 (2, 10) → 계좌 (2, 10)
```

`useAssetActions.test.ts` (같은 파일의 `updateMonthlyContribution` 테스트와 같은 준비 방식):
```ts
it('로그인 사용자는 화면 상태를 먼저 고치고 PATCH 를 한 번 보낸다', () => {
  // updateProjectionRange(1, {projection_interval_years: 2})
  // → 계좌 상태 간격 2, fetch 1회, 본문 {"projection_interval_years":2}
});
it('게스트는 저장소에 저장하고 요청을 보내지 않는다', ...);
it.each([
  { projection_interval_years: 3 }, { projection_end_years: 0 }, { projection_end_years: 51 },
  { projection_end_years: 12.5 }, { projection_end_years: NaN }, {},
])('허용되지 않는 값 %o 는 무시한다', ...); // 상태 그대로, fetch 0회, 저장소 그대로
it('요청이 실패해도 예외를 던지지 않는다', ...);
```

- [ ] **Step 2: 실패 확인** — `cd frontend && npx vitest run tests/lib/store.test.ts tests/hooks/useAccounts.test.ts tests/hooks/useAssetActions.test.ts`.

- [ ] **Step 3: 구현**
  - `updateProjectionRange`는 `updateMonthlyContribution`과 같은 순서다: 검증(주어진 키마다 `isValidInterval` / `isValidEndYears`, 하나라도 틀리거나 키가 없으면 그냥 반환) → `markMutation()` → `setAccounts` → 게스트면 `storeSetProjectionRange(patch)` 후 반환 → 아니면 `PATCH` 본문에 `patch`를 그대로 보낸다.
  - `useAccounts.ts`: 게스트 계좌에 두 값을 싣는다. 월 적립액과 같은 방식(저장소 구독 → ref)이다.
  - `usePortfolioData.ts`: 게스트가 값을 바꾸면 계좌를 다시 만들도록 `useEffect` 의존 목록에 저장소의 두 값을 더하고, `updateProjectionRange`를 내보낸다.
  - 저장소의 `persist` 설정(`name`, `version`)은 바꾸지 않는다. 기본 병합이 빠진 키를 기본값으로 채운다.

- [ ] **Step 4: 통과 확인** — `cd frontend && npm run test:coverage && npx tsc --noEmit && npm run lint`. 기대: 실패 0, 커버리지 100%.

- [ ] **Step 5: 커밋** — `feat(ui): store and update projection interval and end year per account`

---

### Task 6: 전망 영역에 간격 선택과 끝 시점 입력 넣기

**Files:**
- Modify: `frontend/src/components/FutureProjection.tsx`, `frontend/src/app/page.tsx:46,206`, `frontend/src/lib/projection.ts` (`HORIZONS`, `MAX_YEARS` 삭제)
- Test: `frontend/tests/components/FutureProjection.test.tsx`, `frontend/tests/integration/Home.test.tsx`

**Interfaces:**
- Consumes: Task 3의 `buildHorizons`, `pickLabelYears`, `INTERVAL_OPTIONS`, 기본값 상수 / Task 4의 `labelYears` prop / Task 5의 `updateProjectionRange`, `ProjectionRangePatch`
- Produces: `FutureProjection` props에 `onUpdateProjectionRange: (accountId: number, patch: ProjectionRangePatch) => void` 추가

**화면 규칙 (설계 문서 3절):**
- 머리줄 순서: 제목 → 간격 선택 → 끝 시점 입력 → 월 적립액. 좁으면 줄바꿈(`flex-wrap`).
- 간격 선택: `role="radiogroup"` `aria-label="간격"` 안에 "2년", "5년", "10년" 세 개. 고른 것을 누르면 요청을 보내지 않는다.
- 끝 시점 입력: `aria-label="끝 시점"`, 뒤에 글자 "년 뒤까지". 입력 중인 글자는 컴포넌트 안에 두고, **입력란을 벗어나거나 Enter를 누를 때** 한 번 반영한다. 1~50 정수가 아니면 요청하지 않고 저장된 값으로 되돌린다. 저장된 값과 같으면 요청하지 않는다.
- 두 입력은 금액을 못 보여 주는 상태(자산 없음, 계산 중, 오류)에서도 월 적립액처럼 항상 보인다.
- 표: 행은 `buildHorizons(간격, 끝 시점)`. 표를 감싼 영역은 최대 높이 280px(그래프 높이)에서 세로 스크롤하고 머리행은 고정한다.
- 고수익 경고: `` `과거 수익률이 매우 높습니다. 같은 속도가 ${끝 시점}년 동안 이어지기는 어렵습니다` ``
- 계좌에 두 값이 없으면(`undefined`) `DEFAULT_INTERVAL_YEARS`, `DEFAULT_END_YEARS`로 본다.

- [ ] **Step 1: 실패하는 테스트 작성** (`FutureProjection.test.tsx`, 기존 fixture와 `usePortfolioReturn` mock을 그대로 쓴다)

```ts
it('기본값에서는 10·20·30년 뒤 세 행을 보인다', ...);
it('2년 간격 10년이면 2·4·6·8·10년 뒤 다섯 행을 보인다', ...);
it('5년 간격 12년이면 5·10·12년 뒤를 보인다', ...);
it('10년 간격 1년이면 1년 뒤 한 행만 보인다', ...);
it('2년 간격 50년이면 25행을 모두 보인다', ...);
it('간격 "2년"을 누르면 onUpdateProjectionRange(계좌 id, {projection_interval_years: 2})', ...);
it('이미 고른 간격을 누르면 호출하지 않는다', ...);
it('끝 시점에 12를 넣고 벗어나면 onUpdateProjectionRange(계좌 id, {projection_end_years: 12})', ...);
it('끝 시점에서 Enter 를 눌러도 반영한다', ...);
it('입력하는 동안에는 호출하지 않는다', ...); // "1", "12" 타이핑 중 호출 0회
it.each(['', '0', '51', '12.5', 'abc'])('끝 시점 "%s" 는 호출하지 않고 이전 값으로 되돌린다', ...);
it('끝 시점을 같은 값으로 두고 벗어나면 호출하지 않는다', ...);
it('고수익 경고에 끝 시점을 적는다', ...); // 끝 12년 → "…12년 동안 이어지기는 어렵습니다"
it('계좌에 간격·끝 시점이 없으면 10·20·30년 뒤를 보인다', ...); // 두 필드를 지운 계좌
it('자산이 없어도 간격과 끝 시점 입력은 보인다', ...);
it('간격·끝 시점이 바뀌어도 수익률을 다시 요청하지 않는다', ...); // rerender 후 usePortfolioReturn 인자의 assets 동일
```

기존 상수 `HIGH`(파일 41행)는 기본값 30년 문구 그대로라 고치지 않는다. `Home.test.tsx`에는 `page.tsx`가 `updateProjectionRange`를 넘기는지 확인하는 테스트 하나를 더한다(간격 "2년" 클릭 → `PATCH` 본문에 `projection_interval_years: 2`).

- [ ] **Step 2: 실패 확인** — `cd frontend && npx vitest run tests/components/FutureProjection.test.tsx tests/integration/Home.test.tsx`.

- [ ] **Step 3: 구현** — 위 화면 규칙대로. `FutureProjection.tsx`가 300줄을 넘으면 머리줄 입력(간격 선택 + 끝 시점 입력)을 `frontend/src/components/ProjectionRangeControls.tsx`로 떼어 낸다. 마지막에 `projection.ts`에서 `HORIZONS`와 `MAX_YEARS`를 지우고 `buildGrowthSeries` 주석의 "0~30년"을 고친다.

- [ ] **Step 4: 통과·잔재 확인**
  - `cd frontend && npm run test:coverage && npx tsc --noEmit && npm run lint` → 실패 0, 커버리지 100%
  - `grep -rn "HORIZONS\|MAX_YEARS" frontend/src frontend/tests` → 결과 없음

- [ ] **Step 5: 화면 확인** — 백엔드(`alembic upgrade head` 후 기동)와 프론트엔드를 로컬에서 띄우고 브라우저로 확인한다. `/web-design-guidelines`로 입력의 이름표·키보드 조작도 본다.

| 조작 | 기대 |
|---|---|
| 처음 열기 | 10·20·30년 뒤 세 행, 그래프는 지금과 같음 |
| 간격 2년, 끝 시점 10 | 다섯 행, 그래프 다섯 곳에 금액 |
| 간격 2년, 끝 시점 50 | 25행이 표 안에서 스크롤됨, 그래프 금액은 10·20·30·40·50년에만, 글자 겹침 없음, 전망 영역 높이가 늘지 않음 |
| 새로고침 | 설정 유지 |
| 로그아웃 뒤 게스트로 같은 조작 | 같은 동작, 새로고침 뒤 유지 |
| 폭 375px | 머리줄이 줄바꿈되고 가로 스크롤 없음 |

- [ ] **Step 6: 커밋** — `feat(ui): let users choose projection interval and end year`

---

### Task 7: 문서, 코드 리뷰, 최종 검증

**Files:**
- Modify: `README.md`, `CLAUDE.md`

- [ ] **Step 1: 문서 갱신**
  - `README.md`: 미래 자산 전망 설명에 간격·끝 시점 설정을 적고, 배포 순서에 "이 버전도 새 코드를 띄우기 전에 `alembic upgrade head`가 필요하다(마이그레이션 0006)"를 더한다.
  - `CLAUDE.md`: 1.1의 `Account` 설명에 두 필드와 검증 위치(`AccountUpdate`), 1.2의 `FutureProjection`·`lib/projection.ts` 설명, 5절 Recent Changes 맨 위에 한 줄.

- [ ] **Step 2: 코드 리뷰** — 작업마다 리뷰를 거쳤으면(subagent-driven-development) 브랜치 전체 리뷰 한 번, 아니면 `/code-review`를 실행한다. React 코드는 `/vercel-react-best-practices` 기준을 포함한다. 주요 지적은 고치고 해당 작업의 검증 명령을 다시 돌린다.

- [ ] **Step 3: 최종 검증** — 위 "전체 완료조건" 표의 명령을 모두 실행하고 출력을 확인한다. 통과하지 못한 항목은 원인을 찾아 보완 작업을 추가하고 다시 검증한다.

- [ ] **Step 4: 커밋** — `docs: describe projection interval and end year settings`

- [ ] **Step 5: 사용자에게 보고** — 검증 출력과 함께 결과를 알리고, main 머지와 push를 해도 되는지 묻는다. 확인 없이 머지하지 않는다.

---

## 설계 문서에서 구체화한 것

| 설계 문서 | 이 계획에서 정한 것 | 이유 |
|---|---|---|
| "간격·끝 시점을 바꿀 때마다 한 번 보냄" | 끝 시점은 입력란을 벗어나거나 Enter를 누를 때 한 번 보냄 | "12"를 치는 도중의 "1"이 저장되고 표가 한 행으로 바뀌는 것을 막음. 간격은 누를 때마다 보냄 |
| "그래프 높이 정도에서 표 안 스크롤" | 최대 높이 280px, 머리행 고정 | 그래프 높이가 280px |
| 그래프 글자를 솎는 계산식(구현자에게 맡김) | Task 3의 `pickLabelYears` | 25행 → 10·20·30·40·50년 예시를 만족 |
