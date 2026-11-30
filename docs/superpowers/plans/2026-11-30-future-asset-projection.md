# 미래 자산 전망 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 대시보드의 자산 목록 표 아래에, 목표 비중과 과거 시세로 계산한 연 수익률로 10·20·30년 뒤 자산을 표와 그래프로 보여 주는 영역을 추가한다.

**Architecture:** 서버는 "종목코드 + 목표 비중 목록"을 받아 과거 연 수익률만 계산해 돌려준다. 과거 시세는 종목별 월말 가격으로 데이터베이스에 저장해 두고, 없거나 오래된 종목만 외부에서 다시 받는다. 미래 금액과 그래프는 화면에서 계산하므로 월 적립액을 바꿀 때 서버를 거치지 않는다.

**Tech Stack:** FastAPI, SQLModel, Alembic, FinanceDataReader, pandas (서버) / Next.js 16, React 19, zustand, recharts, vitest (화면). 새 의존성은 추가하지 않는다.

**Spec:** `docs/superpowers/specs/2026-11-30-future-asset-projection-design.md` — 실행하는 사람은 이 계획과 함께 반드시 읽는다. 화면 문구와 상태별 동작은 설계 문서 3장이 기준이다.

**작업 위치:** worktree `/Users/jay/workspace/snowball/.claude/worktrees/future-asset-projection`, 브랜치 `feature/future-asset-projection`. 아래 경로는 모두 이 폴더 기준이다.

## 완료조건 (계획 전체)

아래 네 명령이 모두 통과해야 끝난 것이다. 명령을 실제로 실행하고 출력을 확인한다.

| 확인 | 명령 | 통과 기준 |
|---|---|---|
| 서버 테스트 | `cd backend && uv run pytest -q` | 실패 0, `Required test coverage of 100% reached` |
| 서버 린트 | `cd backend && uv run ruff check .` | 이 계획 시작 전보다 오류가 늘지 않음 |
| 화면 테스트 | `cd frontend && npm run test:coverage` | 실패 0, 네 항목 모두 100% |
| 화면 타입·린트 | `cd frontend && npx tsc --noEmit && npm run lint` | 오류 0 |

추가로 로컬에서 서버와 화면을 띄워 설계 문서 3장의 "상태별 모습" 표를 한 줄씩 눈으로 확인한다(Task 11).

## Global Constraints

- 타입 힌트는 `X | None`, `list[X]`, `dict[K, V]`만 쓴다. `Optional`, `List`, `Dict`를 새로 쓰지 않는다.
- 값이 유한한 도메인 값은 `backend/src/snowball/domain/enums.py`에 `StrEnum`으로 정의하고, 테스트에서도 상수를 참조한다.
- 테스트를 먼저 쓰고 실패를 확인한 뒤 구현한다. 서버·화면 모두 커버리지 100%를 유지한다.
- 금액·가격·수익률은 기존 코드와 같이 `float`으로 다룬다(`Account.cash`, `Asset.current_price`가 `float`이다).
- 기존 테스트가 실패하면 그 테스트를 고치거나 지우지 않는다. 작업을 멈추고 실패한 테스트·원인·"의도된 변경인지"를 사용자에게 보고한다.
- 커밋 메시지는 `<type>(<scope>): <subject>` 형식. main 병합과 push는 사용자 확인 뒤에만 한다.
- 단일 테스트 파일을 돌릴 때는 `--no-cov`를 붙인다(붙이지 않으면 커버리지 기준 때문에 항상 실패로 끝난다).
- 설계 문서가 정한 값: 전망 연도 10·20·30년, 물가 상승률 연 2.5%, 기간 10년 미만 경고, 12개월 미만이면 계산하지 않음, 연 수익률 15% 초과 경고, 월 적립액은 매달 말 납입.
- 화면 코드를 쓰거나 고칠 때는 `vercel-react-best-practices`, `vercel-composition-patterns` 스킬의 기준을 따른다. 리뷰에서도 같은 기준을 본다.

## Review Focus

설계 문서에는 없지만 실제로 쓰다 보면 만나는 입력들이다. 각 줄의 테스트는 괄호 안 Task에 들어 있다.

1. 이 기능이 생기기 전에 브라우저에 저장된 게스트 데이터에는 월 적립액이 없다 → 0으로 읽히고 화면에 `NaN`이 나오지 않아야 한다. (Task 9)
2. 금액이 단위 경계에 걸린다(99,995,000원) → "10,000만 원"이 아니라 "1억 원"으로 보여야 한다. (Task 8)
3. 종목코드에 공백이나 소문자가 섞였거나(`" spy "`), 같은 종목코드가 두 줄에 있다 → 같은 종목으로 보고 외부 조회는 한 번만 한다. (Task 6)
4. 어떤 달의 가격이 0이거나 수익률이 −100%다 → 0으로 나누지 않고, 화면 계산도 유한한 숫자를 낸다. (Task 1, Task 8)
5. 목표 비중을 빠르게 여러 번 고친다 → 먼저 보낸 요청의 응답이 나중 요청의 결과를 덮어쓰지 않아야 한다. (Task 10)

## 파일 구조

| 파일 | 새로/수정 | 책임 |
|---|---|---|
| `backend/src/snowball/domain/enums.py` | 수정 | `ReturnStatus` 추가 |
| `backend/src/snowball/domain/exceptions.py` | 수정 | `PriceHistoryNotFound`, `PriceHistoryUnavailable` 추가 |
| `backend/src/snowball/domain/projection.py` | 새로 | 수익률 계산(순수 함수)과 결과 자료형 |
| `backend/src/snowball/domain/proxy_table.py` | 새로 | 대응표 |
| `backend/src/snowball/domain/ports.py` | 수정 | `PriceHistoryProvider`, `MonthlyPriceRepository` |
| `backend/src/snowball/domain/entities.py` | 수정 | `Account.monthly_contribution` |
| `backend/src/snowball/adapters/db/models.py` | 수정 | 계좌 칸 추가, 월말 가격 표 2개 |
| `backend/src/snowball/adapters/db/repositories.py` | 수정 | 계좌 매핑, `SqlAlchemyMonthlyPriceRepository` |
| `backend/alembic/versions/0004_…`, `0005_…` | 새로 | 마이그레이션 2개 |
| `backend/src/snowball/adapters/external/price_history.py` | 새로 | 외부에서 월말 가격 받기 |
| `backend/src/snowball/use_cases/projection.py` | 새로 | 저장·조회·보충·환율을 묶어 수익률 산출 |
| `backend/src/snowball/adapters/api/dtos.py`, `routes.py` | 수정 | 호출 주소와 계좌 응답 |
| `frontend/src/types.ts` | 수정 | `Account.monthly_contribution`, `PortfolioReturn` |
| `frontend/src/lib/projection.ts` | 새로 | 금액 계산과 금액 표기(순수 함수) |
| `frontend/src/lib/store.ts`, `hooks/useAccounts.ts`, `hooks/usePortfolioData.ts`, `hooks/useAssetActions.ts` | 수정 | 월 적립액 상태 |
| `frontend/src/lib/hooks/usePortfolioReturn.ts` | 새로 | 수익률 받아 오기 |
| `frontend/src/components/ProjectionChart.tsx`, `FutureProjection.tsx` | 새로 | 그래프, 영역 전체 |
| `frontend/src/app/page.tsx` | 수정 | 자산 목록 표 아래에 배치 |

---

### Task 0: 기준선 확보

**스킬:** 없음

- [ ] **Step 1:** `cd frontend && npm ci`
- [ ] **Step 2:** `cd backend && uv run pytest -q` → `320 passed`, 커버리지 100%인지 확인(계획 작성 시점의 값).
- [ ] **Step 3:** `cd frontend && npm run test:coverage && npx tsc --noEmit && npm run lint` → 통과 수와 오류 수를 기록한다.
- [ ] **Step 4:** `cd backend && uv run ruff check . | tail -1` → 오류 수를 기록한다.

**완료조건:** 네 명령의 결과가 기록되어 있고 실패가 없다. 실패가 있으면 진행하지 않고 사용자에게 보고한다.

---

### Task 1: 수익률 계산 (순수 도메인)

**스킬:** `superpowers:test-driven-development`

**Files:**
- Modify: `backend/src/snowball/domain/enums.py`
- Create: `backend/src/snowball/domain/projection.py`
- Test: `backend/tests/unit/domain/test_projection.py`, `backend/tests/unit/domain/test_enums.py`

**Interfaces — Produces:**

```python
# enums.py
class ReturnStatus(StrEnum):
    OK = "ok"
    NO_TARGET_WEIGHT = "no_target_weight"
    PRICE_NOT_FOUND = "price_not_found"
    INSUFFICIENT_HISTORY = "insufficient_history"

# projection.py
MonthlySeries = dict[str, float]          # "YYYY-MM" -> 값

@dataclass(frozen=True)
class Holding: code: str | None; weight: float            # weight는 퍼센트(60 = 60%)
@dataclass(frozen=True)
class WeightedReturns: weight: float; returns: MonthlySeries | None   # None = 항상 0%
@dataclass(frozen=True)
class AnnualReturn: rate: float; start_month: str; end_month: str; months: int
@dataclass(frozen=True)
class Substitution: code: str; proxy_code: str; before_month: str
@dataclass(frozen=True)
class PortfolioReturn:
    status: ReturnStatus
    annual_return: float | None = None
    period_start: str | None = None
    period_end: str | None = None
    years: float | None = None
    substitutions: tuple[Substitution, ...] = ()
    missing_codes: tuple[str, ...] = ()

def is_usd_code(code: str) -> bool
def monthly_returns(prices: MonthlySeries) -> MonthlySeries
def to_krw(prices: MonthlySeries, fx: MonthlySeries) -> MonthlySeries
def splice_returns(own: MonthlySeries, proxy: MonthlySeries) -> tuple[MonthlySeries, str | None]
def calculate_annual_return(series: list[WeightedReturns]) -> AnnualReturn | None
```

규칙(시그니처와 테스트만으로 정해지지 않는 부분):
- `is_usd_code`: 길이가 6이고 첫 글자가 숫자면 국내 종목(`False`), 그 밖은 달러 종목(`True`). `0162Z0`은 국내 종목이다.
- `monthly_returns`: 바로 앞 달의 가격이 있고 0보다 클 때만 그 달의 수익률을 낸다.
- `to_krw`: 두 쪽 모두에 있는 달만 남기고 곱한다.
- `splice_returns`: `own`의 첫 달보다 앞선 달만 `proxy`에서 가져온다. 가져온 달이 있으면 둘째 값은 `own`의 첫 달, 없으면 `None`. `own`이 비어 있으면 `({}, None)`.
- `calculate_annual_return`: 비중은 `max(100, 비중 합)`으로 나눈다. `returns`가 `None`이 아닌 모든 항목에 공통으로 있는 달 중 **가장 긴 연속 구간**(길이가 같으면 가장 최근 구간)을 쓴다. 달마다 `Σ 비중 × 수익률`, 연 수익률은 `누적곱 ** (12 / 개월 수) − 1`. 가격이 있는 항목이 하나도 없거나 공통 달이 없으면 `None`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
A = {"2020-01": 0.10, "2020-02": 0.0, "2020-03": -0.05}
B = {"2020-02": 0.05, "2020-03": 0.10}

def test_monthly_returns_skips_month_after_gap():
    assert monthly_returns({"2020-01": 100, "2020-02": 110, "2020-04": 99}) == {"2020-02": pytest.approx(0.10)}

def test_monthly_returns_skips_when_previous_price_is_zero():
    assert monthly_returns({"2020-01": 0, "2020-02": 5}) == {}

def test_monthly_returns_handles_year_boundary():
    assert monthly_returns({"2019-12": 100, "2020-01": 120}) == {"2020-01": pytest.approx(0.20)}

def test_to_krw_keeps_only_common_months():
    assert to_krw({"2020-01": 10, "2020-02": 11}, {"2020-02": 1200}) == {"2020-02": 13200}

def test_splice_uses_proxy_only_before_own_start():
    own = {"2020-03": 0.01, "2020-04": 0.02}
    proxy = {"2020-01": 0.05, "2020-02": 0.06, "2020-03": 0.99}
    assert splice_returns(own, proxy) == (
        {"2020-01": 0.05, "2020-02": 0.06, "2020-03": 0.01, "2020-04": 0.02}, "2020-03")

def test_splice_without_earlier_proxy_months_reports_nothing():
    assert splice_returns({"2020-03": 0.01}, {"2020-03": 0.5}) == ({"2020-03": 0.01}, None)

def test_splice_with_empty_own_returns_empty():
    assert splice_returns({}, {"2020-01": 0.05}) == ({}, None)

def test_annual_return_uses_common_period_and_target_weights():
    r = calculate_annual_return([WeightedReturns(60, A), WeightedReturns(40, B)])
    assert (r.start_month, r.end_month, r.months) == ("2020-02", "2020-03", 2)
    assert r.rate == pytest.approx(1.0302 ** 6 - 1)        # 0.195444…

def test_weights_below_100_leave_remainder_at_zero_return():
    r = calculate_annual_return([WeightedReturns(60, A), WeightedReturns(20, B)])
    assert r.rate == pytest.approx((1.01 * 0.99) ** 6 - 1)

def test_series_without_prices_counts_as_zero_and_keeps_period():
    r = calculate_annual_return([WeightedReturns(60, A), WeightedReturns(20, B), WeightedReturns(20, None)])
    assert r.rate == pytest.approx((1.01 * 0.99) ** 6 - 1)

def test_weights_above_100_are_scaled_down():
    r = calculate_annual_return([WeightedReturns(120, A), WeightedReturns(80, B)])
    assert r.rate == pytest.approx(1.0302 ** 6 - 1)

def test_longest_run_is_used_and_latest_wins_a_tie():
    s = {"2020-01": 0.01, "2020-02": 0.01, "2020-05": 0.02, "2020-06": 0.02}
    r = calculate_annual_return([WeightedReturns(100, s)])
    assert (r.start_month, r.end_month) == ("2020-05", "2020-06")

@pytest.mark.parametrize("series", [[], [WeightedReturns(100, None)],
                                    [WeightedReturns(50, {"2020-01": 0.1}), WeightedReturns(50, {"2021-01": 0.1})]])
def test_annual_return_is_none_without_usable_data(series):
    assert calculate_annual_return(series) is None

@pytest.mark.parametrize("code,expected", [("360750", False), ("0162Z0", False), ("SPY", True), ("BRK.B", True)])
def test_is_usd_code(code, expected):
    assert is_usd_code(code) is expected
```

`test_enums.py`에는 `ReturnStatus`의 네 값이 위 문자열과 같은지 확인하는 테스트를 더한다.

- [ ] **Step 2:** `cd backend && uv run pytest tests/unit/domain/test_projection.py --no-cov -q` → import 오류로 실패 확인.
- [ ] **Step 3:** 위 Interfaces대로 구현.
- [ ] **Step 4:** 같은 명령 → 전부 통과. 이어서 `uv run pytest -q` → 커버리지 100%.
- [ ] **Step 5:** `git commit -m "feat(domain): add portfolio annual return calculation"`

**완료조건:** `cd backend && uv run pytest -q` 통과, 커버리지 100%.

---

### Task 2: 대응표

**스킬:** `superpowers:test-driven-development`

**Files:**
- Create: `backend/src/snowball/domain/proxy_table.py`
- Test: `backend/tests/unit/domain/test_proxy_table.py`

**Interfaces — Produces:**

```python
@dataclass(frozen=True)
class ProxyEntry:
    code: str          # 보충받는 종목
    name: str
    proxy_code: str    # 과거를 채워 줄 종목(달러 종목)
    fx_exposed: bool   # True = 보충 종목 가격을 원화로 환산, False = 달러 가격 그대로
    basis: str         # 이 짝이 맞다고 본 근거

PROXY_TABLE: dict[str, ProxyEntry]
```

처음 넣는 줄은 설계 과정에서 확인한 두 개뿐이다. 확인하지 않은 짝은 넣지 않는다.

| code | name | proxy_code | fx_exposed | basis |
|---|---|---|---|---|
| `360750` | TIGER 미국S&P500 | `SPY` | True | S&P500 추종, 환율 노출. 주간 수익률 상관계수 0.75(원화 환산 SPY) |
| `133690` | TIGER 미국나스닥100 | `QQQ` | True | 나스닥100 추종, 환율 노출. 주간 수익률 상관계수 0.76(원화 환산 QQQ) |

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_table_keys_match_entry_codes():
    assert all(k == e.code for k, e in PROXY_TABLE.items())

def test_every_entry_has_basis_and_usd_proxy():
    for e in PROXY_TABLE.values():
        assert e.basis.strip() and e.name.strip()
        assert is_usd_code(e.proxy_code) and not is_usd_code(e.code)

def test_no_entry_is_its_own_or_a_chained_proxy():
    assert all(e.proxy_code not in PROXY_TABLE for e in PROXY_TABLE.values())

def test_initial_entries():
    assert PROXY_TABLE["360750"].proxy_code == "SPY" and PROXY_TABLE["360750"].fx_exposed is True
    assert PROXY_TABLE["133690"].proxy_code == "QQQ"
```

- [ ] **Step 2:** `uv run pytest tests/unit/domain/test_proxy_table.py --no-cov -q` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인, `uv run pytest -q` 100%.
- [ ] **Step 5:** `git commit -m "feat(domain): add proxy table for short-history tickers"`

**완료조건:** `cd backend && uv run pytest -q` 통과, 커버리지 100%.

---

### Task 3: 계좌의 월 적립액 (서버)

**스킬:** `superpowers:test-driven-development`

**Files:**
- Modify: `backend/src/snowball/domain/entities.py` (`Account`), `backend/src/snowball/adapters/db/models.py` (`AccountModel`), `backend/src/snowball/adapters/db/repositories.py` (`SqlAlchemyAccountRepository._to_entity`, `save`의 두 갈래), `backend/src/snowball/adapters/api/dtos.py` (`AccountUpdate`, `AccountResponse`), `backend/src/snowball/adapters/api/routes.py` (`update_account`, `map_calculation_result`)
- Create: `backend/alembic/versions/0004_account_monthly_contribution_add_monthly_contribution.py`
- Test: `backend/tests/integration/test_repositories.py`, `backend/tests/e2e/test_accounts.py`, `backend/tests/unit/infrastructure/test_alembic.py`

**Interfaces — Produces:**
- `Account.monthly_contribution: float = 0.0` (엔티티), `AccountModel.monthly_contribution: float = 0.0`
- `AccountUpdate.monthly_contribution: float | None = Field(default=None, ge=0)`
- `AccountResponse.monthly_contribution: float = 0.0` → `GET /accounts`, `PATCH /accounts/{id}`, 프리셋 적용 응답에 모두 실린다.
- 마이그레이션: `revision = '0004_account_monthly_contribution'`, `down_revision = '0003_preset_tables'`. `account.monthly_contribution` FLOAT NOT NULL, `server_default='0'`. `0003`처럼 이미 칸이 있으면 건너뛴다(운영 DB가 `create_all`로 먼저 만들어졌을 수 있다). SQLite에서는 `batch_alter_table`을 쓴다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
# test_repositories.py
def test_account_monthly_contribution_round_trips(session):
    repo = SqlAlchemyAccountRepository(session)
    saved = repo.save(Account(name="a", user_id=_user(session), monthly_contribution=500000))
    assert repo.get(saved.id).monthly_contribution == 500000
    saved.monthly_contribution = 0
    assert repo.save(saved).monthly_contribution == 0

# test_accounts.py
def test_new_account_has_zero_monthly_contribution(client):
    client.post("/accounts", json={"name": "a"})
    assert client.get("/accounts").json()[0]["monthly_contribution"] == 0

def test_patch_updates_monthly_contribution_without_touching_cash(client):
    acc = client.post("/accounts", json={"name": "a", "cash": 1000}).json()
    res = client.patch(f"/accounts/{acc['id']}", json={"monthly_contribution": 500000})
    assert res.json()["monthly_contribution"] == 500000 and res.json()["cash"] == 1000
    assert client.get("/accounts").json()[0]["monthly_contribution"] == 500000

def test_patch_rejects_negative_monthly_contribution(client):
    acc = client.post("/accounts", json={"name": "a"}).json()
    assert client.patch(f"/accounts/{acc['id']}", json={"monthly_contribution": -1}).status_code == 422
```

`_user`는 같은 파일의 기존 테스트가 계좌를 만들 때 쓰는 방식을 따른다. `test_alembic.py`에는 "0003까지 올린 DB에 계좌 한 줄을 넣고 head로 올리면 그 줄의 `monthly_contribution`이 0"인 테스트를 기존 테스트의 틀로 더한다.

- [ ] **Step 2:** `uv run pytest tests/integration/test_repositories.py tests/e2e/test_accounts.py tests/unit/infrastructure/test_alembic.py --no-cov -q` → 새 테스트 실패 확인.
- [ ] **Step 3:** 구현. `update_account`에는 `cash`와 같은 형태의 줄을 하나 더한다.
- [ ] **Step 4:** 같은 명령 통과(`test_alembic_check_no_drift` 포함), `uv run pytest -q` 100%.
- [ ] **Step 5:** `git commit -m "feat(db): add monthly contribution to account"`

**완료조건:** `cd backend && uv run pytest -q` 통과, 커버리지 100%. 기존 계좌 응답을 통째로 비교하던 테스트가 깨지면 고치지 말고 보고한다.

---

### Task 4: 월말 가격 저장

**스킬:** `superpowers:test-driven-development`

**Files:**
- Modify: `backend/src/snowball/domain/ports.py`, `backend/src/snowball/adapters/db/models.py`, `backend/src/snowball/adapters/db/repositories.py`
- Create: `backend/alembic/versions/0005_monthly_price_tables_monthly_price_tables.py`
- Test: `backend/tests/integration/test_monthly_price_repository.py`

**Interfaces — Produces:**

```python
# ports.py
@dataclass(frozen=True)
class PriceFetchRecord: fetched_at: datetime; found: bool

class MonthlyPriceRepository(ABC):
    def get_fetch(self, code: str) -> PriceFetchRecord | None
    def get_prices(self, code: str) -> MonthlySeries
    def replace(self, code: str, prices: MonthlySeries, fetched_at: datetime) -> None   # found=True로 기록
    def mark_not_found(self, code: str, fetched_at: datetime) -> None                  # 가격을 지우고 found=False로 기록

# models.py
class MonthlyPriceModel(SQLModel, table=True):      # __tablename__ = "monthly_price"
    code: str (PK); month: str (PK, "YYYY-MM"); close: float
class PriceHistoryFetchModel(SQLModel, table=True): # __tablename__ = "price_history_fetch"
    code: str (PK); fetched_at: datetime; found: bool

# repositories.py
class SqlAlchemyMonthlyPriceRepository(MonthlyPriceRepository): __init__(self, session: Session)
```

- 마이그레이션: `revision = '0005_monthly_price_tables'`, `down_revision = '0004_account_monthly_contribution'`. `0003`의 `_table_exists` 방식으로 이미 있으면 건너뛴다.
- `replace`는 한 번의 커밋 안에서 그 종목의 기존 줄을 모두 지우고 새로 넣는다. 덧붙이지 않는다(설계 문서 5.2).
- `replace`와 `mark_not_found`는 커밋에서 `IntegrityError`가 나면 `rollback`하고 조용히 끝낸다. 같은 종목을 다른 요청이 먼저 저장한 경우다.

"언제 다시 받을지"는 저장된 마지막 달이 아니라 `fetched_at`으로 판단한다(Task 6). 상장폐지된 종목처럼 더 이상 새 달이 생기지 않는 종목을 요청마다 다시 받지 않기 위해서다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
T = datetime(2026, 11, 30, 12, 0)

def test_unknown_code_has_no_fetch_and_no_prices(repo):
    assert repo.get_fetch("SPY") is None and repo.get_prices("SPY") == {}

def test_replace_stores_prices_and_marks_found(repo):
    repo.replace("SPY", {"2026-09": 1.0, "2026-10": 2.0}, T)
    assert repo.get_prices("SPY") == {"2026-09": 1.0, "2026-10": 2.0}
    assert repo.get_fetch("SPY") == PriceFetchRecord(fetched_at=T, found=True)

def test_replace_discards_previous_months(repo):
    repo.replace("SPY", {"2026-09": 1.0, "2026-10": 2.0}, T)
    repo.replace("SPY", {"2026-10": 9.0}, T)
    assert repo.get_prices("SPY") == {"2026-10": 9.0}

def test_prices_are_isolated_per_code(repo):
    repo.replace("SPY", {"2026-10": 1.0}, T); repo.replace("QQQ", {"2026-10": 2.0}, T)
    assert repo.get_prices("SPY") == {"2026-10": 1.0}

def test_mark_not_found_clears_prices(repo):
    repo.replace("SPY", {"2026-10": 1.0}, T); repo.mark_not_found("SPY", T)
    assert repo.get_prices("SPY") == {} and repo.get_fetch("SPY").found is False

def test_replace_swallows_integrity_error_from_concurrent_writer(repo, session, monkeypatch):
    def boom(): raise IntegrityError("x", {}, Exception())
    monkeypatch.setattr(session, "commit", boom)
    repo.replace("SPY", {"2026-10": 1.0}, T)      # 예외 없이 끝나야 한다
    monkeypatch.undo()
    assert repo.get_prices("SPY") == {}

def test_mark_not_found_swallows_integrity_error(repo, session, monkeypatch): ...   # 위와 같은 형태
```

`repo` fixture는 `tests/conftest.py`의 `session`으로 만든다.

- [ ] **Step 2:** `uv run pytest tests/integration/test_monthly_price_repository.py --no-cov -q` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인. `uv run pytest -q` 100%(`test_alembic_check_no_drift`, 왕복 테스트 포함).
- [ ] **Step 5:** `git commit -m "feat(db): store monthly closing prices per ticker"`

**완료조건:** `cd backend && uv run pytest -q` 통과, 커버리지 100%.

---

### Task 5: 외부에서 월말 가격 받기

**스킬:** `superpowers:test-driven-development`

**Files:**
- Modify: `backend/src/snowball/domain/exceptions.py`, `backend/src/snowball/domain/ports.py`
- Create: `backend/src/snowball/adapters/external/price_history.py`
- Test: `backend/tests/unit/adapters/test_price_history.py`

**Interfaces — Produces:**

```python
# exceptions.py
class PriceHistoryNotFound(Exception): ...       # 외부가 "없는 종목"이라고 답함
class PriceHistoryUnavailable(Exception): ...    # 시간 초과·연결 오류 등 일시적 실패

# ports.py
class PriceHistoryProvider(ABC):
    def fetch_monthly_closes(self, code: str) -> MonthlySeries   # 위 두 예외를 던진다

# price_history.py
class FdrPriceHistoryProvider(PriceHistoryProvider):
    def __init__(self, today: Callable[[], date] = date.today)
```

동작:
- `fdr.DataReader(code, "1990-01-01")`을 부른다.
- `Adj Close` 열이 있으면 그것을, 없으면 `Close`를 쓴다. 빈 값은 버린다.
- 달마다 마지막 거래일 값을 그 달의 값으로 삼는다. **오늘이 속한 달은 버린다**(아직 끝나지 않은 달).
- 결과가 비었으면 `PriceHistoryNotFound`. 예외에 `response.status_code == 404`가 있으면 `PriceHistoryNotFound`. 그 밖의 예외는 모두 `PriceHistoryUnavailable`.

실제로 확인한 외부 동작: 없는 숫자 코드 `999999`는 빈 표가 돌아오고, 없는 영문 코드 `ZZZZQQ`와 글자가 섞인 국내 코드 `0162Z0`은 `404 Client Error` 예외가 난다.

- [ ] **Step 1: 실패하는 테스트 작성** — `fdr.DataReader`를 `monkeypatch`로 바꿔 끼운다(`tests/unit/adapters/test_market_data.py`의 방식).

```python
def _df(rows, col="Close"):   # rows: {"2026-09-29": 10.0, ...}
    return pd.DataFrame({col: list(rows.values())}, index=pd.to_datetime(list(rows)))

provider = FdrPriceHistoryProvider(today=lambda: date(2026, 11, 30))

def test_takes_last_trading_day_of_each_month_and_drops_current_month(patch_fdr):
    patch_fdr(_df({"2026-09-29": 10.0, "2026-09-30": 11.0, "2026-10-30": 12.0, "2026-11-27": 13.0}))
    assert provider.fetch_monthly_closes("360750") == {"2026-09": 11.0, "2026-10": 12.0}

def test_prefers_adjusted_close_when_present(patch_fdr):
    df = _df({"2026-10-30": 12.0}); df["Adj Close"] = [11.5]
    patch_fdr(df)
    assert provider.fetch_monthly_closes("SPY") == {"2026-10": 11.5}

def test_drops_missing_values(patch_fdr):
    patch_fdr(_df({"2026-09-30": 11.0, "2026-10-30": float("nan")}))
    assert provider.fetch_monthly_closes("SPY") == {"2026-09": 11.0}

def test_requests_full_history_from_1990(patch_fdr):
    calls = patch_fdr(_df({"2026-10-30": 1.0}))
    provider.fetch_monthly_closes("SPY")
    assert calls == [("SPY", "1990-01-01")]

@pytest.mark.parametrize("result", [pd.DataFrame(), None])
def test_empty_result_is_not_found(patch_fdr, result):
    patch_fdr(result)
    with pytest.raises(PriceHistoryNotFound): provider.fetch_monthly_closes("999999")

def test_only_current_month_data_is_not_found(patch_fdr):
    patch_fdr(_df({"2026-11-27": 13.0}))
    with pytest.raises(PriceHistoryNotFound): provider.fetch_monthly_closes("NEW")

def test_http_404_is_not_found(patch_fdr):
    err = requests.HTTPError("404 Client Error"); err.response = SimpleNamespace(status_code=404)
    patch_fdr(raises=err)
    with pytest.raises(PriceHistoryNotFound): provider.fetch_monthly_closes("ZZZZQQ")

@pytest.mark.parametrize("err", [requests.Timeout(), ValueError("<!DOCTYPE HTML>"), _http_error(500)])
def test_other_errors_are_unavailable(patch_fdr, err):
    patch_fdr(raises=err)
    with pytest.raises(PriceHistoryUnavailable): provider.fetch_monthly_closes("SPY")
```

`patch_fdr`는 `fdr.DataReader`를 바꿔 끼우고 호출 인자 목록을 돌려주는 fixture, `_http_error(code)`는 `response.status_code`가 `code`인 `requests.HTTPError`를 만드는 도우미다. 둘 다 이 테스트 파일 안에 둔다.

- [ ] **Step 2:** `uv run pytest tests/unit/adapters/test_price_history.py --no-cov -q` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인, `uv run pytest -q` 100%.
- [ ] **Step 5:** `git commit -m "feat(api): fetch monthly price history from market data source"`

**완료조건:** `cd backend && uv run pytest -q` 통과, 커버리지 100%.

---

### Task 6: 수익률 산출 유스케이스

**스킬:** `superpowers:test-driven-development`

**Files:**
- Create: `backend/src/snowball/use_cases/projection.py`
- Test: `backend/tests/unit/use_cases/test_projection.py`

**Interfaces:**
- Consumes: Task 1의 함수·자료형, Task 2의 `PROXY_TABLE`/`ProxyEntry`, Task 4의 `MonthlyPriceRepository`/`PriceFetchRecord`, Task 5의 `PriceHistoryProvider`와 두 예외.
- Produces:

```python
FX_CODE = "USD/KRW"
MIN_MONTHS = 12
NOT_FOUND_TTL = timedelta(hours=24)

class CalculatePortfolioReturnUseCase:
    def __init__(self, price_repo: MonthlyPriceRepository, provider: PriceHistoryProvider,
                 proxy_table: Mapping[str, ProxyEntry] = PROXY_TABLE,
                 now: Callable[[], datetime] = datetime.utcnow)
    def execute(self, holdings: list[Holding]) -> PortfolioReturn    # PriceHistoryUnavailable을 그대로 올린다
```

순서:
1. 종목코드는 앞뒤 공백을 떼고 대문자로 바꾼다. 빈 문자열은 종목코드 없음으로 본다. 비중이 0 이하인 항목은 뺀다. 남은 것이 없으면 `NO_TARGET_WEIGHT`.
2. 종목코드가 `^[A-Z0-9._-]{1,20}$`에 맞지 않으면 외부에 묻지 않고 "없는 종목"으로 친다(`USD/KRW`를 종목으로 넣는 것도 여기서 걸린다).
3. 종목별 가격 불러오기 — 한 번의 `execute` 안에서 같은 코드는 한 번만 불러온다.
   - 조회 기록이 `found=True`이고 `fetched_at`이 지금과 같은 연·월이면 저장된 가격을 쓴다.
   - 조회 기록이 `found=False`이고 `fetched_at`이 24시간 이내면 "없는 종목"으로 친다.
   - 그 밖에는 외부에서 받는다. 받으면 `replace`, `PriceHistoryNotFound`면 `mark_not_found` 후 "없는 종목".
4. 종목코드가 있는 항목마다: 달러 종목이면 환율(`FX_CODE`도 3번 방식으로 불러온다)로 원화 환산 → 월 수익률. 대응표에 있으면 보충 종목의 가격(`fx_exposed`가 `True`면 원화 환산, `False`면 그대로)으로 월 수익률을 구해 `splice_returns`. 보충 종목이 "없는 종목"이면 보충 없이 진행한다.
5. 환율은 "없는 종목"으로 기억하지 않는다. 외부가 환율을 "없음"으로 답하면 `mark_not_found`를 부르지 않고 바로 `PriceHistoryUnavailable`을 던지며, 저장된 "없음" 기록도 무시하고 다시 묻는다(종목 탓이 아니라 시스템 문제이고, 한 번의 빈 응답이 달러 종목 전체를 24시간 막으면 안 된다). 성공한 환율 조회는 다른 종목처럼 저장해 재사용한다.
6. "없는 종목"이 하나라도 있으면 `PRICE_NOT_FOUND`와 `missing_codes`(입력 순서, 중복 없이).
7. `calculate_annual_return` 결과가 `None`이거나 `months < MIN_MONTHS`면 `INSUFFICIENT_HISTORY`.
8. 그 밖에는 `OK`: `annual_return=rate`, `period_start/end`, `years=months/12`. `substitutions`에는 `before_month > period_start`인 것만 담는다(계산 기간 안에서 실제로 쓰인 보충만).

- [ ] **Step 1: 실패하는 테스트 작성** — 저장소와 외부 조회는 메모리 가짜(`FakeRepo`, `FakeProvider(prices: dict[str, MonthlySeries | Exception])`, 호출 기록 `calls`)로 대체한다. `months(start, n, growth)`는 `start`부터 `n`개월 동안 매달 `growth`배 오르는 가격을 만드는 도우미다.

```python
NOW = datetime(2026, 11, 30, 12, 0)

def test_two_domestic_tickers_give_ok_with_period():
    uc, _ = make({"069500": months("2025-09", 14, 1.01), "148070": months("2025-09", 14, 1.00)})
    r = uc.execute([Holding("069500", 60), Holding("148070", 40)])
    assert r.status == ReturnStatus.OK
    assert (r.period_start, r.period_end) == ("2025-10", "2026-10") and r.years == pytest.approx(13 / 12)
    assert r.annual_return == pytest.approx(1.006 ** 12 - 1)

def test_all_zero_weights_return_no_target_weight_without_fetching():
    uc, provider = make({})
    assert uc.execute([Holding("069500", 0)]).status == ReturnStatus.NO_TARGET_WEIGHT
    assert uc.execute([]).status == ReturnStatus.NO_TARGET_WEIGHT and provider.calls == []

def test_unknown_ticker_is_reported_and_remembered():
    uc, provider = make({"069500": months("2025-09", 14, 1.01), "999999": PriceHistoryNotFound()})
    r = uc.execute([Holding("069500", 50), Holding("999999", 50)])
    assert r.status == ReturnStatus.PRICE_NOT_FOUND and r.missing_codes == ("999999",) and r.annual_return is None
    uc.execute([Holding("999999", 100)])
    assert provider.calls.count("999999") == 1                      # 24시간 안에는 다시 묻지 않는다

def test_unknown_ticker_is_retried_after_24_hours(): ...            # now를 25시간 뒤로 → calls.count == 2
def test_prices_fetched_this_month_are_reused(): ...                 # 두 번 execute → calls.count("069500") == 1
def test_prices_fetched_last_month_are_refetched_and_replaced(): ... # now를 다음 달로 → calls.count == 2, repo 가격이 새 값
def test_provider_failure_propagates():                              # PriceHistoryUnavailable → pytest.raises
def test_malformed_code_is_missing_without_calling_provider():       # "A B", "USD/KRW" → PRICE_NOT_FOUND, calls == []
def test_code_is_trimmed_uppercased_and_fetched_once():              # [Holding(" spy ", 50), Holding("SPY", 50)] → calls == ["SPY", "USD/KRW"]
def test_holding_without_code_counts_as_zero_return():               # [Holding("069500", 50), Holding(None, 50), Holding("", 0)] → OK, 수익률 절반, missing_codes == ()
def test_usd_ticker_is_converted_with_exchange_rate():               # SPY 가격 일정 + 환율 매달 1% 상승 → annual_return ≈ 1.01**12 - 1
def test_missing_exchange_rate_is_a_failure_not_a_missing_ticker():  # "USD/KRW": PriceHistoryNotFound → raises PriceHistoryUnavailable
def test_less_than_12_months_is_insufficient_history():              # 가격 12개월(수익률 11개월) → INSUFFICIENT_HISTORY
def test_exactly_12_months_of_returns_is_ok():                       # 가격 13개월 → OK

def test_short_history_is_extended_with_proxy():
    table = {"360750": ProxyEntry("360750", "TIGER 미국S&P500", "SPY", True, "t")}
    uc, _ = make({"360750": months("2025-09", 14, 1.01), "SPY": months("2023-09", 38, 1.00),
                  "USD/KRW": months("2023-09", 38, 1.02)}, proxy_table=table)
    r = uc.execute([Holding("360750", 100)])
    assert r.period_start == "2023-10" and r.substitutions == (Substitution("360750", "SPY", "2025-10"),)

def test_hedged_proxy_ignores_exchange_rate():     # fx_exposed=False, 환율이 변해도 보충 구간 수익률은 달러 기준
def test_missing_proxy_falls_back_to_own_history():# "SPY": PriceHistoryNotFound → OK, substitutions == ()
def test_substitution_outside_period_is_not_reported():
    # 다른 종목이 짧아 계산 기간이 보충 구간보다 뒤에서 시작 → substitutions == ()
```

이름만 적은 테스트는 주석의 단정을 그대로 코드로 옮긴다.

- [ ] **Step 2:** `uv run pytest tests/unit/use_cases/test_projection.py --no-cov -q` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인, `uv run pytest -q` 100%.
- [ ] **Step 5:** `git commit -m "feat(domain): add portfolio return use case with price cache and proxy fill"`

**완료조건:** `cd backend && uv run pytest -q` 통과, 커버리지 100%.

---

### Task 7: 호출 주소

**스킬:** `superpowers:test-driven-development`

**Files:**
- Modify: `backend/src/snowball/adapters/api/dtos.py`, `backend/src/snowball/adapters/api/routes.py`
- Test: `backend/tests/e2e/test_finance.py`, 필요하면 `backend/tests/unit/adapters/test_routes.py`

**Interfaces:**
- Consumes: Task 6의 유스케이스, Task 4·5의 구현체.
- Produces: `POST /api/v1/finance/portfolio-return` (로그인 불필요, 기존 `/finance/*`와 같은 `@limiter.limit(_finance_rate_limit)`)

```python
class PortfolioReturnItem(BaseModel):        # extra="forbid"
    code: str | None = Field(default=None, max_length=40)
    weight: float = Field(ge=0, le=1000)
class PortfolioReturnRequest(BaseModel):     # extra="forbid"
    items: list[PortfolioReturnItem] = Field(max_length=30)
class SubstitutionResponse(BaseModel): code: str; proxy_code: str; before_month: str
class PortfolioReturnResponse(BaseModel):
    status: ReturnStatus
    annual_return: float | None
    period_start: str | None
    period_end: str | None
    years: float | None
    substitutions: list[SubstitutionResponse]
    missing_codes: list[str]

def get_price_history_provider() -> FdrPriceHistoryProvider
def get_monthly_price_repo(session: Session = Depends(get_session)) -> SqlAlchemyMonthlyPriceRepository
```

- 계산 결과는 상태와 무관하게 200으로 돌려준다(`status`로 구분). `PriceHistoryUnavailable`은 503 `"Price history temporarily unavailable"`. 예외 내용을 응답에 싣지 않고 `logger.warning`으로만 남긴다.
- 종목 수 상한은 30이다.

- [ ] **Step 1: 실패하는 테스트 작성** — `app.dependency_overrides[get_price_history_provider]`로 가짜 조회기를 끼운다.

```python
def test_portfolio_return_ok(client, fake_provider):
    fake_provider.set({"069500": months("2025-09", 14, 1.01)})
    res = client.post("/finance/portfolio-return", json={"items": [{"code": "069500", "weight": 100}]})
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "annual_return": pytest.approx(1.01 ** 12 - 1),
                          "period_start": "2025-10", "period_end": "2026-10",
                          "years": pytest.approx(13 / 12), "substitutions": [], "missing_codes": []}

def test_portfolio_return_reports_missing_ticker(client, fake_provider):
    fake_provider.set({"999999": PriceHistoryNotFound()})
    body = client.post("/finance/portfolio-return", json={"items": [{"code": "999999", "weight": 100}]}).json()
    assert body["status"] == "price_not_found" and body["missing_codes"] == ["999999"] and body["annual_return"] is None

def test_portfolio_return_works_without_login(session, fake_provider): ...   # get_current_user를 덮어쓰지 않은 클라이언트로 200
def test_portfolio_return_stores_prices_for_next_call(client, fake_provider): ...  # 두 번 호출 → fake_provider.calls 길이 1
def test_upstream_failure_returns_503_without_details(client, fake_provider):
    fake_provider.set({"069500": PriceHistoryUnavailable("secret upstream text")})
    res = client.post("/finance/portfolio-return", json={"items": [{"code": "069500", "weight": 100}]})
    assert res.status_code == 503 and "secret" not in res.text

@pytest.mark.parametrize("body", [
    {"items": [{"code": "A", "weight": 1}] * 31}, {"items": [{"code": "A", "weight": -1}]},
    {"items": [{"code": "A", "weight": 1, "x": 1}]}, {}])
def test_portfolio_return_rejects_bad_input(client, body):
    assert client.post("/finance/portfolio-return", json=body).status_code == 422

def test_portfolio_return_is_rate_limited(client, monkeypatch): ...  # 같은 파일의 기존 /finance 요청 제한 테스트와 같은 방식
```

- [ ] **Step 2:** `uv run pytest tests/e2e/test_finance.py --no-cov -q` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인, `uv run pytest -q` 100%. e2e 테스트는 커버리지 집계에서 빠지므로(`pyproject.toml`의 `omit`), 라우트의 모든 갈래가 100%에 잡히지 않으면 `tests/unit/adapters/test_routes.py`에 같은 단정의 테스트를 둔다.
- [ ] **Step 5:** `git commit -m "feat(api): add portfolio return endpoint"`

**완료조건:** `cd backend && uv run pytest -q` 통과 100%, `uv run ruff check .`의 오류 수가 Task 0보다 늘지 않음.

---

### Task 8: 금액 계산과 표기 (화면, 순수 함수)

**스킬:** `superpowers:test-driven-development`, `vercel-react-best-practices`

**Files:**
- Create: `frontend/src/lib/projection.ts`
- Test: `frontend/tests/lib/projection.test.ts`

**Interfaces — Produces:**

```ts
export const HORIZONS = [10, 20, 30] as const;
export const INFLATION_RATE = 0.025;
export const SHORT_PERIOD_YEARS = 10;
export const HIGH_RETURN_THRESHOLD = 0.15;

export interface Projection { lump: number; withContribution: number; difference: number }
export interface GrowthPoint { year: number; lump: number; withContribution: number }

export function projectValue(start: number, annualReturn: number, monthly: number, years: number): Projection
export function presentValue(amount: number, years: number): number
export function buildGrowthSeries(start: number, annualReturn: number, monthly: number): GrowthPoint[]   // year 0..30, 31개
export function formatKoreanAmount(amount: number): string
```

- 식은 설계 문서 4.2 그대로다. 월 수익률이 0이면 적립분은 `monthly × 12 × years`.
- `formatKoreanAmount`: 절댓값을 원 단위로 반올림한다. 그 값이 1만 미만이면 원 단위 정수에 천 단위 쉼표(`9,500원`). 1만 이상이면 만 단위로 반올림하고, 그 값이 1만(=1억) 미만이면 만 단위 정수에 천 단위 쉼표(`8,553만 원`), 1만 이상이면 억 단위로 바꿔 소수 둘째 자리까지 반올림하고 끝의 0을 뗀다(`1.05억 원`, `3억 원`). 음수는 앞에 `-`.

- [ ] **Step 1: 실패하는 테스트 작성**

```ts
it('projects lump sum and monthly contributions', () => {
  const p = projectValue(10_000_000, 0.07, 500_000, 10);
  expect(Math.round(p.lump)).toBe(19_671_514);
  expect(Math.round(p.withContribution)).toBe(105_197_379);
  expect(Math.round(p.difference)).toBe(85_525_866);
});
it('matches the 20 and 30 year examples', () => {
  expect(Math.round(projectValue(10_000_000, 0.07, 500_000, 20).withContribution)).toBe(292_465_033);
  expect(Math.round(projectValue(10_000_000, 0.07, 500_000, 30).withContribution)).toBe(660_848_852);
});
it('adds contributions linearly at zero return', () => {
  expect(projectValue(1000, 0, 100, 10)).toEqual({ lump: 1000, withContribution: 13000, difference: 12000 });
});
it('equals lump when there is no contribution', () => {
  const p = projectValue(10_000_000, 0.07, 0, 30);
  expect(p.withContribution).toBe(p.lump); expect(p.difference).toBe(0);
});
it('stays finite at negative and total-loss returns', () => {
  expect(projectValue(1000, -0.05, 100, 30).lump).toBeCloseTo(1000 * 0.95 ** 30);
  const wiped = projectValue(1000, -1, 100, 10);
  expect(wiped.lump).toBe(0); expect(Number.isFinite(wiped.withContribution)).toBe(true);
});
it('discounts by 2.5% a year', () => {
  expect(Math.round(presentValue(660_848_852, 30))).toBe(315_054_856);
  expect(presentValue(100, 0)).toBe(100);
});
it('builds 31 yearly points starting at the start amount', () => {
  const s = buildGrowthSeries(10_000_000, 0.07, 500_000);
  expect(s).toHaveLength(31);
  expect(s[0]).toEqual({ year: 0, lump: 10_000_000, withContribution: 10_000_000 });
  expect(Math.round(s[30].withContribution)).toBe(660_848_852);
});
it.each([
  [105_197_379, '1.05억 원'], [660_848_852, '6.61억 원'], [300_000_000, '3억 원'],
  [85_525_866, '8,553만 원'], [19_671_514, '1,967만 원'], [9_500, '9,500원'], [0, '0원'],
  [99_995_000, '1억 원'], [9_999.6, '1만 원'], [-85_525_866, '-8,553만 원'],
])('formats %d as %s', (n, s) => expect(formatKoreanAmount(n)).toBe(s));
```

- [ ] **Step 2:** `cd frontend && npx vitest run tests/lib/projection.test.ts` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인.
- [ ] **Step 5:** `git commit -m "feat(ui): add future value projection math and amount formatting"`

**완료조건:** `cd frontend && npx vitest run tests/lib/projection.test.ts` 전부 통과.

---

### Task 9: 월 적립액 상태 (화면)

**스킬:** `superpowers:test-driven-development`, `vercel-react-best-practices`

**Files:**
- Modify: `frontend/src/types.ts`, `frontend/src/lib/store.ts`, `frontend/src/lib/hooks/useAccounts.ts`, `frontend/src/lib/hooks/usePortfolioData.ts`, `frontend/src/lib/hooks/useAssetActions.ts`
- Test: `frontend/tests/lib/store.test.ts`, `frontend/tests/hooks/useAccounts.test.ts`, `frontend/tests/hooks/useAssetActions.test.ts`, `frontend/tests/hooks/usePortfolioData.test.ts`

**Interfaces:**
- Consumes: Task 3의 `monthly_contribution` 응답 필드와 `PATCH /accounts/{id}`.
- Produces:
  - `Account.monthly_contribution: number` (`types.ts`)
  - 저장소: `monthlyContribution: number`(기본 0), `setMonthlyContribution(amount: number): void`. `reset()`은 이것도 0으로 되돌린다.
  - 게스트 계좌(`useAccounts`)의 `monthly_contribution`은 저장소 값이다. 저장소 값이 바뀌면 `usePortfolioData`의 게스트 재계산이 다시 돈다(`storeCash`와 같은 방식).
  - `useAssetActions`가 `updateMonthlyContribution(accountId: number, val: string | number): Promise<void>`를 돌려주고, `usePortfolioData`가 그대로 내보낸다. `updateCash`와 같은 흐름이다: 쉼표를 떼고 숫자로 바꾸고, 숫자가 아니거나 음수면 아무것도 하지 않는다. 화면 상태를 먼저 바꾸고, 게스트면 저장소에, 아니면 `PATCH`에 `{ monthly_contribution }`만 보낸다. 다른 계산값은 건드리지 않는다.

- [ ] **Step 1: 실패하는 테스트 작성** — 각 파일의 기존 테스트 틀을 따른다. 단정:
  - 저장소: 기본값 0, `setMonthlyContribution(500000)` 후 500000, `reset()` 후 0.
  - 저장소: `localStorage`의 `portfolio-storage`에 `monthlyContribution`이 없는 예전 데이터(`{"state":{"assets":[],"cash":1000},"version":0}`)를 넣고 `rehydrate()` → `monthlyContribution === 0`, `cash === 1000`.
  - `useAccounts`(게스트): 저장소 값이 300000이면 계좌의 `monthly_contribution === 300000`.
  - `updateMonthlyContribution`(로그인): `"500,000"` → 계좌 상태 500000, `fetch`가 `PATCH …/accounts/1`에 본문 `{"monthly_contribution":500000}`으로 한 번 불림.
  - `updateMonthlyContribution`(게스트): 저장소 값이 바뀌고 `fetch`는 불리지 않음.
  - `"abc"`와 `-1`: 상태도 바뀌지 않고 `fetch`도 불리지 않음.
  - `fetch`가 실패해도 예외가 밖으로 나오지 않음.
- [ ] **Step 2:** `npx vitest run tests/lib/store.test.ts tests/hooks` → 새 테스트 실패 확인.
- [ ] **Step 3:** 구현. 계좌 객체를 직접 만드는 기존 테스트·목(`src/mocks/handlers.ts` 포함)에 `monthly_contribution: 0`이 필요해 타입 오류가 나면 그 값만 더한다(단정은 바꾸지 않는다).
- [ ] **Step 4:** `npx vitest run && npx tsc --noEmit` 통과.
- [ ] **Step 5:** `git commit -m "feat(ui): keep monthly contribution per account and for guests"`

**완료조건:** `cd frontend && npx vitest run && npx tsc --noEmit` 통과.

---

### Task 10: 수익률 받아 오기 (화면)

**스킬:** `superpowers:test-driven-development`, `vercel-react-best-practices`

**Files:**
- Modify: `frontend/src/types.ts`
- Create: `frontend/src/lib/hooks/usePortfolioReturn.ts`
- Test: `frontend/tests/hooks/usePortfolioReturn.test.ts`

**Interfaces:**
- Consumes: Task 7의 호출 주소와 응답 형태.
- Produces:

```ts
// types.ts
export type ReturnStatus = 'ok' | 'no_target_weight' | 'price_not_found' | 'insufficient_history';
export interface PortfolioReturn {
  status: ReturnStatus; annual_return: number | null;
  period_start: string | null; period_end: string | null; years: number | null;
  substitutions: { code: string; proxy_code: string; before_month: string }[];
  missing_codes: string[];
}

// usePortfolioReturn.ts
export type ReturnPhase = 'idle' | 'loading' | 'ready' | 'error';
export function usePortfolioReturn(assets: Pick<Asset, 'code' | 'target_weight'>[]):
  { phase: ReturnPhase; result: PortfolioReturn | null; retry: () => void }
```

동작:
- 요청 본문은 `{ items: assets.map(a => ({ code: a.code || null, weight: a.target_weight })) }`. 인증 헤더 없이 `fetch`로 `POST ${API_URL}/finance/portfolio-return`.
- 요청을 다시 보낼지는 **종목코드와 목표 비중의 목록**만으로 정한다. 현재가·수량·평단가·현금·이름이 바뀌어도 다시 보내지 않는다.
- 목록이 바뀌면 500ms 기다렸다가 한 번만 보낸다. 처음 한 번과 `retry()`는 기다리지 않는다.
- 자산이 없으면 요청하지 않고 `phase: 'idle'`.
- 요청을 보내는 순간 `phase: 'loading'`, `result: null`(이전 숫자를 남기지 않는다).
- 새 요청을 보낼 때 이전 요청을 `AbortController`로 취소한다. 취소된 요청의 결과나 오류는 상태에 반영하지 않는다.
- 응답이 200이 아니거나 `fetch`가 실패하면 `phase: 'error'`.

- [ ] **Step 1: 실패하는 테스트 작성** — `vi.useFakeTimers()`와 `fetch` 목을 쓴다. 단정:
  - 자산 1개로 렌더 → `fetch`가 즉시 한 번, 본문이 위 형태, `phase`가 `loading` → 응답 뒤 `ready`와 `result`.
  - 자산이 빈 배열 → `fetch` 0번, `phase === 'idle'`.
  - `current_price`·`quantity`만 다른 새 배열로 다시 렌더 → `fetch` 추가 호출 없음.
  - `target_weight`를 세 번 연달아 바꿈 → 500ms 전에는 추가 호출 0번, 500ms 뒤 1번이고 본문은 마지막 값.
  - 첫 요청이 끝나기 전에 비중을 바꿈 → 첫 요청의 `signal.aborted === true`; 첫 요청이 나중에 응답해도 `result`는 둘째 요청의 값.
  - 응답 503 → `phase === 'error'`; `retry()` → 기다림 없이 `fetch` 한 번 더, 성공하면 `ready`.
  - `fetch`가 네트워크 오류로 실패 → `phase === 'error'`.
  - 요청 중 언마운트 → 요청이 취소되고 상태 갱신 경고가 없음.
  - 자산이 있다가 빈 배열이 됨 → `phase === 'idle'`, `result === null`.
- [ ] **Step 2:** `npx vitest run tests/hooks/usePortfolioReturn.test.ts` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인, `npx tsc --noEmit`.
- [ ] **Step 5:** `git commit -m "feat(ui): fetch portfolio return when holdings or weights change"`

**완료조건:** `cd frontend && npx vitest run tests/hooks/usePortfolioReturn.test.ts && npx tsc --noEmit` 통과.

---

### Task 11: 전망 영역과 배치 (화면)

**스킬:** `superpowers:test-driven-development`, `vercel-react-best-practices`, `vercel-composition-patterns`, `frontend-design:frontend-design`(모양), 구현 뒤 `web-design-guidelines`(접근성 점검)

**Files:**
- Create: `frontend/src/components/ProjectionChart.tsx`, `frontend/src/components/FutureProjection.tsx`
- Modify: `frontend/src/app/page.tsx` (`<AssetTable … />` 바로 아래, 같은 왼쪽 칸 안)
- Test: `frontend/tests/components/ProjectionChart.test.tsx`, `frontend/tests/components/FutureProjection.test.tsx`, `page.tsx`의 기존 통합 테스트(`frontend/tests/integration/`)

**Interfaces:**
- Consumes: Task 8의 함수·상수, Task 9의 `updateMonthlyContribution`과 `Account.monthly_contribution`, Task 10의 `usePortfolioReturn`.
- Produces:

```ts
// ProjectionChart.tsx
export function ProjectionChart(props: { series: GrowthPoint[]; showContribution: boolean }): JSX.Element
// FutureProjection.tsx
export function FutureProjection(props: {
  account: Account;
  onUpdateMonthlyContribution: (accountId: number, value: string | number) => void;
}): JSX.Element
```

`page.tsx`: `<FutureProjection key={activeAccount.id} account={activeAccount} onUpdateMonthlyContribution={updateMonthlyContribution} />`.

화면 규칙(설계 문서 3장이 기준이며, 문구는 아래를 그대로 쓴다):

| 조건 | 보이는 것 |
|---|---|
| `account.assets.length === 0` 또는 `total_asset_value <= 0` | `자산을 추가하면 전망이 표시됩니다` |
| `phase === 'loading'` | `전망을 계산하는 중…` (금액 없음) |
| `phase === 'error'` | `전망을 계산하지 못했습니다` + `다시 시도` 버튼(`retry` 호출) |
| `status === 'no_target_weight'` | `목표 비중을 입력하면 전망이 표시됩니다` |
| `status === 'price_not_found'` | `{이름들}의 과거 시세를 찾지 못해 전망을 계산할 수 없습니다` — 이름은 `missing_codes`를 계좌 자산의 `code`로 찾아 `name`으로 바꾸고, 못 찾으면 코드를 그대로 쓴다. 쉼표로 잇는다 |
| `status === 'insufficient_history'` | `과거 데이터가 부족해 전망을 계산할 수 없습니다` |
| `status === 'ok'` | 머리줄, 그래프, 표, 아랫줄 |

`ok`일 때:
- 머리줄: `이 배분의 과거 연 수익률 7.0% (최근 20.1년 기준)` — 수익률과 햇수는 소수 첫째 자리. 음수는 `-3.2%`로 그대로.
- `years < 10`이면 `기간이 짧아 실제와 크게 다를 수 있습니다`.
- `annual_return > 0.15`이면 `과거 수익률이 매우 높습니다. 같은 속도가 30년 동안 이어지기는 어렵습니다`.
- 두 경고는 `role="note"`의 글로 보인다(색만으로 구분하지 않는다).
- 월 적립액 칸: 기존 `NumberFormatInput`을 쓰고 `aria-label="월 적립액"`. 값이 바뀌면 `onUpdateMonthlyContribution(account.id, value)`.
- 표: 행은 `10년 뒤`, `20년 뒤`, `30년 뒤`. 시작 금액은 `account.total_asset_value`.
  - `monthly_contribution > 0`: 열 `그냥 두면`, `매달 넣으면`, `차이`. `매달 넣으면` 금액 아래에 `지금 가치로 약 {금액}`. `차이`는 앞에 `+`.
  - `monthly_contribution === 0`: `그냥 두면` 열만. 그 금액 아래에 `지금 가치로 약 {금액}`.
- 금액은 모두 `formatKoreanAmount`.
- 그래프: `buildGrowthSeries` 결과를 `ProjectionChart`에 넘긴다. `recharts`로 금색 실선(`매달 넣으면`), 회색 점선(`그냥 두면`), 두 선 사이 옅은 면, 10·20·30년 지점의 금액 표시. `showContribution`이 `false`면 선 하나만. 색은 `globals.css`의 `--accent`, `--muted`, `--border`를 쓴다. 감싸는 요소에 `role="img"`와 `aria-label="30년 자산 성장 그래프"`.
- 아랫줄: 보충마다 `{이름}의 {YYYY}년 {M}월 이전은 {proxy_code}로 보충했습니다`(이름은 위와 같은 방식으로 찾는다). 그리고 항상 `과거 수익률은 미래 수익을 보장하지 않습니다`.
- 배치: 넓은 화면에서는 그래프 왼쪽·표 오른쪽, 좁은 화면에서는 그래프 위·표 아래(`flex-col lg:flex-row`). 카드 모양은 `SummarySection`·`DonutChart`의 `bg-card`, `border-border`를 따른다.

- [ ] **Step 1: 실패하는 테스트 작성** — `recharts`는 `tests/components/DonutChart.test.tsx`처럼 `vi.mock`으로 대체하고, `usePortfolioReturn`도 `vi.mock`으로 대체해 상태를 직접 준다. 계좌는 총 자산 10,000,000, 자산 `{ code: '360750', name: 'TIGER 미국S&P500', target_weight: 100 }`. 단정(위 표의 문구를 `getByText`로 확인):
  - 위 표의 일곱 조건마다 해당 문구가 보이고, `ok`가 아닌 경우 `10년 뒤`가 보이지 않는다.
  - `error`에서 `다시 시도`를 누르면 `retry`가 한 번 불린다.
  - `ok`, 연 0.07, 20.1년, 월 적립액 500,000 → `7.0%`, `최근 20.1년 기준`, `1,967만 원`, `1.05억 원`, `+8,553만 원`, `지금 가치로 약 8,218만 원`, `6.61억 원`이 보인다.
  - `ok`, 월 적립액 0 → `매달 넣으면`과 `차이`가 없고 `그냥 두면`과 `7,612만 원`이 보인다. `ProjectionChart`가 `showContribution: false`를 받는다.
  - `years: 6.3` → 기간 경고가 보이고, `years: 10` → 보이지 않는다.
  - `annual_return: 0.151` → 높은 수익률 경고가 보이고, `0.15` → 보이지 않는다.
  - `annual_return: -0.032` → `-3.2%`가 보이고 금액이 표시된다.
  - `substitutions: [{ code: '360750', proxy_code: 'SPY', before_month: '2020-09' }]` → `TIGER 미국S&P500의 2020년 9월 이전은 SPY로 보충했습니다`.
  - `missing_codes: ['999999']`(계좌에 없는 코드) → `999999의 과거 시세를…`.
  - `월 적립액` 칸에 `300000`을 넣으면 `onUpdateMonthlyContribution(1, …)`이 불린다. 이때 `usePortfolioReturn`의 인자(자산 목록)는 바뀌지 않는다.
  - `ProjectionChart`: `role="img"`와 `aria-label`이 있고, `showContribution`에 따라 선이 2개/1개 그려진다.
  - `page.tsx`: 계좌가 있을 때 `미래 자산 전망` 제목이 자산 목록 표 뒤에 나온다(문서 순서 비교).
- [ ] **Step 2:** `npx vitest run tests/components/FutureProjection.test.tsx tests/components/ProjectionChart.test.tsx` → 실패 확인.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** `npm run test:coverage && npx tsc --noEmit && npm run lint` 통과(네 항목 100%).
- [ ] **Step 5: 눈으로 확인.** 서버(`cd backend && uv run uvicorn main:app --reload`)와 화면(`cd frontend && npm run dev`)을 띄우고 아래를 확인해 결과를 한 줄씩 기록한다. 서버·화면 실행 명령이 다르면 `README.md`의 실행 방법을 따른다.
  - 게스트로 `360750` 60%, `069500` 40%를 넣으면 수익률·기간·보충 안내·그래프·표가 보인다.
  - 월 적립액을 바꾸면 네트워크 요청 없이 표와 그래프가 즉시 바뀐다.
  - 목표 비중을 바꾸면 잠시 뒤 요청이 한 번 나가고, 같은 종목은 두 번째부터 응답이 빠르다.
  - 종목코드를 `999999`로 바꾸면 "과거 시세를 찾지 못해" 문구가 보인다.
  - 창을 좁히면 그래프가 위, 표가 아래로 쌓이고 가로 스크롤이 생기지 않는다.
  - 자산 목록 표의 위치가 이전과 같다.
  - 처음 보는 종목 10개로 된 포트폴리오의 첫 요청에 걸린 시간을 재서 기록한다. 10초를 넘으면 구현을 바꾸지 말고 측정값과 함께 사용자에게 보고한다(배포 환경의 응답 시간 제한 안에 드는지 판단할 근거다).
- [ ] **Step 6:** `git commit -m "feat(ui): show future asset projection below the asset table"`

**완료조건:** `cd frontend && npm run test:coverage && npx tsc --noEmit && npm run lint` 통과, Step 5의 일곱 줄이 모두 확인·기록됨.

---

### Task 12: 문서, 대응표 후보 보고, 최종 검증

**스킬:** 프로젝트의 `/wrap`(문서 갱신). 코드 리뷰는 실행 방식에 내장된 리뷰가 없으면 `/code-review`를 한 번 돌리고, 화면 코드는 `vercel-react-best-practices` 기준을 포함한다.

**Files:**
- Modify: `README.md`(주요 기능에 "미래 자산 전망" 한 줄), `CLAUDE.md`(1.1·1.2 현황과 5장 Recent Changes), `PRODUCT.md`(Capabilities and Constraints에 한 줄)

- [ ] **Step 1:** 세 문서를 갱신한다. 대응표에 줄을 추가하는 방법("`backend/src/snowball/domain/proxy_table.py`에 한 줄 추가 → 테스트 → 커밋 → 배포", 근거 칸에 추종 지수·환율 노출 여부·확인 방법을 적는다)을 `README.md`에 적는다.
- [ ] **Step 2: 대응표 후보 보고.** 대응표에 줄을 더하지는 않는다. 아래 스크립트를 한 번 실행해, 사용자에게 보여 줄 후보 목록만 만든다.
  - `fdr.StockListing('ETF/KR')`에서 시가총액 상위 100개 중 이름에 `미국S&P500` 또는 `미국나스닥100`이 들어 있고 `커버드콜`, `레버리지`, `인버스`, `2X`, `타겟`, `혼합`, `액티브`가 들어 있지 않은 것.
  - 종목마다: 종목코드, 이름, 데이터 시작 달, 이름에 `(H)`가 있는지, 후보 보충 종목(SPY/QQQ)과의 주간 수익률 상관계수.
  - 이 표를 최종 보고에 붙이고 "추가할 줄을 골라 달라"고 요청한다.
- [ ] **Step 3: 최종 검증.** "완료조건 (계획 전체)" 표의 네 명령을 실행하고 출력을 확인한다. 통과하지 못한 항목은 원인을 찾아 보완 Task를 이 문서에 추가하고 다시 검증한다.
- [ ] **Step 4:** `git commit -m "docs: document future asset projection"`
- [ ] **Step 5:** 사용자에게 보고한다: 네 명령의 결과, Task 11 Step 5의 확인 결과, 대응표 후보 표, 그리고 main 병합·push 여부 확인 요청.

**완료조건:** 계획 전체 완료조건의 네 명령이 모두 통과하고 그 출력이 보고에 들어 있다.
