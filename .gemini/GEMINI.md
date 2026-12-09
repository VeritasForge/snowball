# 프로젝트 컨텍스트: 스노우볼 (자산배분 대시보드)

@README.md

이 파일은 Claude Code가 이 프로젝트에서 작업할 때 참고하는 AI 전용 컨텍스트입니다.
사용자용 정보(설치, 실행, 주요 기능)는 @README.md를 참조하세요.

---

## 1. 현재 구현 현황 (Current Implementation Context)

### 1.1 Backend (`backend/`)
*   **Domain (`src/snowball/domain`)**:
    *   **Entities**: `Asset` (주식/채권 등 자산 정보), `Portfolio` (계좌 및 자산 집합), `Account` (계좌 정보).
    *   **Value Objects**: `Money`, `Quantity`, `Ratio` (타입 안전성을 위한 VO).
    *   **Services**: `RebalancingService` (리밸런싱 로직 계산 - 순수 비즈니스 로직).
    *   **Projection (`projection.py`)**: 월말 가격 → 월 수익률, 대응표 보충(`splice_returns`), 환율 반영(`to_krw`), 포트폴리오 과거 연 수익률(`calculate_annual_return`). 외부 의존 없는 순수 계산.
    *   **Proxy table (`proxy_table.py`)**: `PROXY_TABLE` — 짧은 과거를 가진 종목코드 → 보충 종목(`ProxyEntry`). 종목코드 정확 일치만 보충.
    *   `Account.monthly_contribution`: 계좌별 월 적립액. 엔티티는 값을 검증하지 않으며, 음수는 API의 계좌 수정 요청(`AccountUpdate`, `ge=0`)에서 거부된다.
    *   `Account.projection_interval_years`(`ProjectionInterval` IntEnum 2/5/10, 기본 10)·`projection_end_years`(1~50, 기본 30): 전망 표의 간격과 끝 시점. 엔티티는 검증하지 않고 `AccountUpdate`가 허용 범위 밖 값을 거부한다. DB 컬럼은 check 제약 포함, 마이그레이션 `0006_projection_range`.
    *   `classify_code` (`projection.py`): 종목코드를 국내(원화) / 미국(달러) / 지원 안 함으로 나눈다. 지원 안 하는 코드(다른 거래소 접미사, `BTC-KRW` 같은 쌍, `N225`·`KOSPI` 같은 지수 별칭)는 외부 조회 없이 "시세 없음"으로 보고한다.

*   **Use Cases (`src/snowball/use_cases`)**:
    *   `CalculatePortfolioUseCase`: 포트폴리오 자산 조회 및 리밸런싱 계산 실행.
    *   `ManageAssetsUseCase`: 자산 추가/수정/삭제.
    *   `ManageAccountsUseCase`: 계좌 생성/수정/삭제.
    *   `CalculatePortfolioReturnUseCase` (`projection.py`): 저장된 월말 가격 + 과거 시세 조회로 포트폴리오 연 수익률 계산. 필요한 종목코드를 먼저 모아 저장된 기록을 읽고, 없거나 오래된 종목만 `PriceHistoryProvider.fetch_many`로 한 번에 받는다. 이미 저장된 가격이 있는 종목은 새로 받기가 실패하거나 "없는 종목"이라는 답이 와도 지우지 않고 저장된 가격으로 계산한다.

*   **Adapters (`src/snowball/adapters`)**:
    *   **API**: RESTful API Endpoints (`/api/v1/assets`, `/api/v1/accounts`).
    *   **Persistence**: `SQLModelAssetRepository`, `SQLModelAccountRepository` (DB 접근).
    *   **External Interfaces**: `FinanceDataReader`를 이용한 실시간 주가 조회 어댑터, 과거 월말 가격 조회 어댑터(`FdrPriceHistoryProvider`, `external/price_history.py`; 동시 4개, 종목당 10초, 전체 25초 제한).
    *   **Monthly price storage**: `MonthlyPriceModel`/`PriceHistoryFetchModel` 테이블, `SqlAlchemyMonthlyPriceRepository` (월 1회 종목 전체 기간 재수신).
    *   **Portfolio return API**: `POST /api/v1/finance/portfolio-return` (무로그인, 접속 주소별 제한 `PORTFOLIO_RETURN_RATE_LIMIT` 기본 `20/minute`, 최대 30종목). 계좌 수정 `PATCH /api/v1/accounts/{id}`는 `monthly_contribution`, `projection_interval_years`, `projection_end_years`도 받고 계좌 응답에도 실림.

### 1.2 Frontend (`frontend/`)
*   **Components (`src/components/`)**:
    *   `DashboardClient`: 메인 대시보드 컨테이너. 데이터 로딩 및 상태 관리.
    *   `AssetTable`: 자산 목록 테이블. CRUD 동작 및 리밸런싱 결과 표시.
    *   `Header`: 네비게이션 및 사용자 정보.
    *   `AddAssetDialog`: 자산 추가 모달.
    *   `NumberFormatInput`: 금액 입력 포맷팅 컴포넌트.
    *   `CategorySelector`: 자산군(주식, 채권 등) 선택 UI.
    *   `DonutChart`: Asset allocation visualization using `recharts`. Shows portfolio breakdown including cash.
    *   `SummarySection`: Portfolio summary statistics (Total, P&L, Invested, Cash) in a responsive grid.
    *   `FutureProjection`: 자산 목록 아래 전망 표 + 월 적립액 입력 + 간격 선택·끝 시점 입력(끝 시점은 입력란을 벗어나거나 Enter일 때 저장). 표는 최대 360px 높이에서 세로 스크롤 (`ProjectionChart` 포함).
    *   `ProjectionChart`: 전망 성장 곡선 (`recharts`). `labelYears`로 받은 연도에만 글자를 단다.
    *   `usePortfolioReturn` (`lib/hooks/`): 종목코드·목표 비중이 바뀔 때만 `portfolio-return` 요청.
    *   `lib/projection.ts`: 미래 금액·지금 가치 계산, 금액 억/만 단위 포맷 (화면에서 계산). `buildHorizons`(간격의 배수 + 끝 시점), `pickLabelYears`(6개 초과 시 글자 솎기, 끝 시점은 항상 포함), 검증 함수·기본값을 내보낸다 (고정 `HORIZONS`는 없어짐).
    *   `updateProjectionRange` (`lib/hooks/useAssetActions.ts`): 간격·끝 시점 저장. 비로그인 값은 `lib/store.ts`(zustand)에 둔다. 이 설정을 바꿔도 `portfolio-return` 요청은 나가지 않는다.

*   **Features**:
    *   **Multi-Account**: 다중 계좌 지원 및 계좌 간 전환.
    *   **Real-time Updates**: 10초 주기로 자산 현재가 자동 갱신.
    *   **Interactive Calculation**: 목표 비중 수정 시 즉시 리밸런싱 수량/금액 재계산.
    *   **Trade Execution**: 매수/매도 버튼 클릭 시 모의 체결(DB 반영) 기능.
    *   **Theme**: Dark Mode Dashboard (Dark Blue/Grey palette with Teal/Purple accents) matching strict visual design.
    *   **Visualization**: Donut chart showing current asset allocation with cash segment.

---

## 2. Claude Code Configuration

### 2.1 Directory Structure
```
.claude/
├── settings.local.json    # 권한, hooks, 모델 설정
├── agents/                # 실행 에이전트 (도구)
│   ├── tdd-developer.md   # ★ 핵심: RED → GREEN → REFACTOR
│   ├── code-reviewer.md   # 코드 품질 검토
│   ├── test-reviewer.md   # 테스트 품질 검토
│   └── security-reviewer.md # 보안 검토
├── commands/              # 슬래시 명령어
│   ├── speckit.*.md       # spec-kit 워크플로우 (9개)
│   ├── tdd.md             # /tdd - 빠른 TDD
│   ├── review.md          # /review - 코드 리뷰
│   ├── test-backend.md    # /test-backend
│   ├── test-frontend.md   # /test-frontend
│   └── build-fix.md       # /build-fix
├── rules/                 # 항상 준수할 규칙
│   ├── security.md        # 보안 규칙
│   ├── coding-style.md    # 코딩 스타일
│   ├── testing.md         # 테스트 규칙
│   ├── git-workflow.md    # Git 워크플로우
│   └── snowball-domain.md # 도메인 규칙
└── skills/                # 지식 레이어 (원칙/철학)
    ├── tdd-workflow/SKILL.md      # TDD 철학
    ├── coding-standards/SKILL.md  # 코딩 규칙
    └── test-writing/SKILL.md      # 테스트 작성 표준
```

### 2.2 Development Agents (실행 도구)

| Agent | 역할 | 실행 방식 |
|-------|------|----------|
| `tdd-developer` | RED → GREEN → REFACTOR 수행 | 순차 (작업별) |
| `code-reviewer` | 코드 품질 검토 | 병렬 (리뷰 시) |
| `test-reviewer` | 테스트 품질 검토 | 병렬 (리뷰 시) |
| `security-reviewer` | 보안 검토 | 병렬 (리뷰 시) |

#### Context 전달 규칙

> **중요**: Subagent는 **zero context**로 시작합니다.
> Main agent의 context가 자동 전달되지 않으므로,
> prompt에 필요한 정보를 명시적으로 전달해야 합니다.

Agent 호출 시 반드시 포함할 정보:
- 작업 대상 파일 경로
- 관련 spec/plan 요약
- 이전 단계 결과 (리뷰어의 경우)

#### TDD Development Loop

```
tdd-developer (개발)
      ↓ 완료
┌─────┼─────┐
↓     ↓     ↓  ← 병렬 실행
code  test  security
      ↓
결과 종합 → PASS? → 완료
      ↓ FAIL
피드백 → tdd-developer로 돌아감
```

### 2.3 Available Commands

#### Spec-Kit Workflow (핵심)
| Command | Description |
|---------|-------------|
| `/speckit.specify` | 기능 명세 작성 |
| `/speckit.clarify` | 명세 명확화 질문 |
| `/speckit.plan` | 기술 계획 수립 |
| `/speckit.tasks` | 작업 분해 |
| `/speckit.implement` | TDD Loop 실행 |
| `/speckit.analyze` | 일관성 분석 |

#### Utility Commands
| Command | Description |
|---------|-------------|
| `/tdd` | 빠른 TDD 워크플로우 |
| `/review` | 코드 리뷰 실행 |
| `/test-backend` | 백엔드 테스트 실행 |
| `/test-frontend` | 프론트엔드 테스트 실행 |
| `/build-fix` | 빌드 오류 진단 및 수정 |
| `/wrap` | 프로젝트 문서 업데이트 (README.md, CLAUDE.md) |
| `/commit` | 작업 마무리 및 커밋/푸시 |

### 2.4 Key Rules (Always Follow)
1. **Security**: 하드코딩된 비밀 금지, 입력 검증 필수
2. **Testing**: 80% 이상 커버리지, TDD 준수
3. **Coding Style**: 불변성 우선, 단일 책임 원칙
4. **Domain**: Decimal 사용, Value Object 래핑

자세한 규칙은 다음 파일들을 참조하세요:
- @.claude/rules/security.md - 보안 규칙
- @.claude/rules/testing.md - 테스트 규칙
- @.claude/rules/coding-style.md - 코딩 스타일
- @.claude/rules/snowball-domain.md - 도메인 규칙

---

## 3. AI 사고 프로세스 (Chain of Thought)
복잡한 문제 해결이나 설계 결정이 필요한 경우, 다음 단계를 거쳐 사고 과정을 명시적으로 기술합니다.
**특히, 사고를 할 때 반드시 `sequentialthinking` MCP 도구를 사용하여 논리적 흐름을 단계별로 구성하고 스스로 검증해야 합니다.**

1.  **상황 분석**: 현재 요청과 관련된 컨텍스트, 제약 조건, 관련 파일들을 파악합니다.
2.  **전략 수립**: 가능한 해결책들을 나열하고 장단점을 비교하여 최적의 전략을 선택합니다.
3.  **단계별 계획**: 선택한 전략을 실행하기 위한 구체적인 단계(Step-by-step)를 정의합니다.
4.  **검증 및 회고**: 계획이 요구사항을 충족하는지, 누락된 부분은 없는지 검토합니다.

---

## 4. Test Protection Protocol

코드 변경 시 기존 테스트 보호를 위한 **필수** 워크플로우입니다. 모든 코드 수정 전/후 반드시 수행해야 합니다.

### 변경 전 (Pre-Change Validation)

1. **테스트 존재 확인**
   - Backend: `backend/tests/` 디렉토리 확인
   - Frontend: `frontend/` 내 테스트 파일 확인

2. **기존 테스트 실행 (베이스라인 확보)**
   ```bash
   # Backend
   cd backend && uv run pytest -v

   # Frontend
   cd frontend && npm test
   ```

3. **통과 상태 확인**
   - 모든 테스트가 PASS인지 확인
   - FAIL이 있다면 먼저 수정 후 진행
   - 베이스라인 테스트 결과 기록

### 변경 후 (Post-Change Validation)

1. **전체 테스트 재실행**
   - 변경 범위와 무관하게 **전체 테스트 스위트** 실행
   - 단위 테스트만이 아닌 통합 테스트도 포함

2. **회귀 감지 (Regression Detection)**
   - 변경 전 PASS → 변경 후 FAIL: **Breaking Change 감지**
   - 새로운 FAIL 발생 시 즉시 다음 단계로

3. **개발자 알림 (Immediate Notification)**

   테스트 실패 시 **작업 중단** 후 다음 정보 제공:

   ```
   ⚠️ TEST FAILURE DETECTED

   Failed Test(s):
   - test_rebalancing_calculates_correct_quantities (backend/tests/test_rebalancing.py:45)

   Failure Reason:
   AssertionError: Expected 5, got 3

   Likely Cause:
   [AI 분석] 리밸런싱 로직에서 현금 비중 계산 방식이 변경되어 기존 테스트 가정이 깨졌습니다.

   ❓ Action Required:
   이 변경이 의도된 동작 변경인가요?
   - YES → 테스트 업데이트 승인 필요
   - NO → 코드 수정 필요
   ```

4. **자동 수정 금지**
   - 개발자 승인 없이 실패한 테스트를 수정/삭제/주석 처리하지 않음
   - "테스트가 너무 엄격하다" 판단하지 않음
   - 테스트가 틀렸다고 가정하지 않음

### Breaking Change 대응

| 상황 | AI 행동 | 개발자 행동 |
|------|---------|------------|
| 기존 테스트 FAIL | ❌ 코드 커밋 중단<br>✅ 개발자에게 보고 | 의도 확인 후 승인/거부 |
| 새 기능, 기존 테스트 PASS | ✅ 진행 가능 | - |
| 테스트 없는 코드 | ❌ TDD 위반 경고<br>✅ 테스트 먼저 작성 요청 | 테스트 작성 지시 |

### TDD 워크플로우와의 통합

Test Protection Protocol은 **기존 TDD 워크플로우를 보완**합니다:

```
[TDD Cycle by tdd-developer.md]
RED → GREEN → REFACTOR
  ↓      ↓        ↓
[Test Protection Protocol]
사전 검증 → 구현 → 사후 검증 (회귀 탐지)
```

- **TDD**: 새 기능 개발 시 테스트 우선 작성
- **Test Protection**: 기존 코드 변경 시 회귀 방지

### 적용 범위

이 프로토콜은 다음 상황에 **필수 적용**됩니다:

- ✅ 기존 함수/클래스 수정
- ✅ 기존 API 엔드포인트 변경
- ✅ Domain 로직 변경 (RebalancingService, Value Objects 등)
- ✅ 리팩토링 (동작 변경 없어야 함 검증)
- ❌ 순수 문서 수정 (*.md)
- ❌ 테스트 파일 자체 작성/수정 (단, 실행은 필요)

### 예외 처리

프로토콜 적용이 어려운 경우:

1. **테스트 환경 미구성**: 개발자에게 알림 후 환경 구성 요청
2. **외부 의존성 실패**: Mock/Stub 사용 또는 통합 테스트 스킵 고려
3. **시간 제약**: 없음. 테스트는 항상 우선순위 1순위

### 참고 문서

- `.claude/rules/testing.md` - 테스트 작성 규칙
- `.claude/agents/tdd-developer.md` - TDD 개발 워크플로우
- `.claude/commands/test-backend.md` - 백엔드 테스트 실행
- `.claude/commands/test-frontend.md` - 프론트엔드 테스트 실행

---

## 5. Recent Changes
- Bug Fix: 게스트 데이터(자산·현금·월 적립액·전망 설정)를 페이지를 열 때 브라우저에서 다시 읽도록 수정, 새로고침해도 유지됨 (`usePortfolioData`가 `persist.rehydrate()` 호출)
- Feature: 전망 표 간격(2·5·10년)과 끝 시점(1~50년)을 계좌별로 저장 (`account.projection_interval_years`·`projection_end_years`, 마이그레이션 0006 — 새 코드를 띄우기 전에 `alembic upgrade head` 필수)
- Feature: 미래 자산 전망 — 목표 비중의 과거 연 수익률(월말 가격 저장, 대응표로 짧은 과거 보충)로 10/20/30년 뒤 금액을 표·그래프로 표시 (`FutureProjection`, `POST /api/v1/finance/portfolio-return`)
- DB: 월 적립액(`Account.monthly_contribution`)과 월말 가격 테이블 마이그레이션 추가 (새 코드를 띄우기 전에 `alembic upgrade head` 필수 — README 배포 순서 참고)
- Docs: 대응표 추가 방법을 README.md에 기록 (`domain/proxy_table.py`)
- Bug Fix: Guest users no longer redirected to /auth on first visit (frontend/src/lib/hooks/usePortfolioData.ts:18-35)
- Auth: Added `isAuthenticated` check before redirect in fetchWithAuth - only authenticated users redirect on token refresh failure
- Refactor: Prevent "Bearer null" headers by conditionally adding Authorization header
- Tests: Added unit tests for guest mode access and auth redirect behavior (frontend/tests/hooks/usePortfolioData.test.ts)
- Tests: Updated vitest setup with localStorage mock (frontend/vitest.setup.ts)
- Docs: Applied Best Practice - CLAUDE.md중복 제거 및 @import 패턴 (282줄, 12% 감소)
- Commands: Added `/wrap` (문서 업데이트) and `/commit` (작업 마무리) commands
- Commands: Constitution update workflow with user approval protocol
- Test Protection Protocol: Added pre/post-change test validation workflow
- Claude Code Configuration: Added agents, commands, rules, hooks
- Security Hardening: IDOR Fix in Account Listing

---

## 🚨 Core Constitution (Must Follow)
@.specify/memory/constitution.md

---

## 6. Compound Engineering & Ralph Loop

이 프로젝트는 **Compound Engineering** 철학을 따르며, **Ralph Loop**를 통한 밤샘 자율 개발을 지원합니다.

### 6.1 Compound Engineering 원칙

> "각 작업이 다음 작업을 더 쉽게 만들어야 한다"

**핵심 원칙**:
1. ✅ 모든 작업이 다음 작업을 용이하게
2. ✅ 취향을 시스템에 내장 (이 CLAUDE.md에 문서화)
3. ✅ 시스템 개선에 50% 시간 할당 (기능 50%, 패턴 문서화 50%)
4. ✅ 안전망 구축 (자동화된 테스트와 검토)
5. ✅ 계획을 새로운 코드로 (계획 문서가 가장 중요한 산출물)

**참고**: @research/compound-engineering.md - 상세 학습 문서

### 6.2 Compound Engineering 워크플로우

**4단계 루프**:

```
Plan (40%) → Work (20%) → Review (40%) → Compound ★
    ↓                                          ↓
    └──────────────← 다음 반복 ←───────────────┘
```

**각 단계**:

#### 1️⃣ Plan 단계 (40%)
```bash
/workflows:plan
```
- 요구사항 분석
- 코드베이스 연구
- 도메인 패턴 참조 (docs/solutions/)
- 상세 계획 작성 (docs/plans/YYYY-MM-DD-feature-name.md)

#### 2️⃣ Work 단계 (20%)
```bash
/tdd
```
- RED: 실패하는 테스트 작성
- GREEN: 테스트 통과하는 최소 코드
- REFACTOR: 코드 개선 (테스트 유지)

#### 3️⃣ Review 단계 (40%)
```bash
/workflows:review
```
- 14개 리뷰 에이전트 병렬 실행:
  - code-reviewer, test-reviewer, security-reviewer
  - performance-reviewer, data-reviewer, deployment-reviewer
  - architecture-reviewer, domain-reviewer, etc.
- P1 (필수) 이슈 모두 수정
- P2 (권장) 이슈 가능한 한 수정

#### 4️⃣ Compound 단계 ★ 가장 중요
```bash
/workflows:compound
```
- **해결책 문서화** (docs/solutions/)
- **패턴 추출 및 태깅**
- **이 CLAUDE.md 업데이트** (새 패턴, 주의사항 추가)
- **다음 반복에서 자동 적용 확인**

**핵심**: 처음 3단계는 기능을 생성하지만, **4단계가 시스템을 개선**합니다!

### 6.3 디렉토리 구조

```
snowball/
├── docs/
│   ├── brainstorms/         # 아이디어 정리
│   ├── solutions/           # ★ 도메인 패턴 저장소 (가장 중요!)
│   │   ├── financial/       # 금융 계산 패턴
│   │   ├── domain/          # 도메인 모델 패턴
│   │   ├── testing/         # 테스트 전략
│   │   └── security/        # 보안 패턴
│   └── plans/               # 계획 문서
└── todos/                   # 작업 추적
    ├── 001-ready-p1-*.md    # 우선순위 P1, 준비 완료
    └── 002-blocked-p2-*.md  # 우선순위 P2, 차단됨
```

### 6.4 누적된 도메인 패턴 (Compounded Knowledge)

**금융 계산 패턴**:
- Decimal 정밀도: @docs/solutions/financial/decimal-precision.md
- 비중 검증: @docs/solutions/financial/ratio-validation.md
- 리밸런싱 알고리즘: @docs/solutions/financial/rebalancing-algorithm.md

**도메인 패턴**:
- Value Object 설계: @docs/solutions/domain/value-object-design.md
- Entity 검증: @docs/solutions/domain/entity-validation.md

**테스트 전략**:
- 금융 테스트: @docs/solutions/testing/financial-test-strategy.md
- 엣지 케이스: @docs/solutions/testing/edge-case-checklist.md

**보안 패턴**:
- IDOR 방지: @docs/solutions/security/idor-prevention.md

### 6.5 Ralph Loop (자율 실행 모드)

**Ralph Loop**는 동일한 프롬프트를 반복 주입하여 **밤새 자율로 작업**합니다.

#### 자율 실행 시작 시 (각 Ralph 반복 시작)

1. **이 CLAUDE.md 읽기** - 누적된 지식 로드
2. **docs/solutions/ 참조** - 도메인 패턴 활용
3. **todos/ 에서 다음 작업 선택** - 우선순위 기반

#### 자율 실행 종료 시 (각 Ralph 반복 종료)

1. **`/workflows:compound` 실행** - 학습 문서화
2. **docs/solutions/ 업데이트** - 새 패턴 추가
3. **이 CLAUDE.md 업데이트** - 주의사항, 발견사항 추가

#### 완료 신호

모든 작업이 완료되면 다음을 출력:

```
<promise>ALL_FEATURES_COMPLETE</promise>
```

**완료 조건** (모두 충족 필수):
- [ ] todos/ 디렉토리의 모든 작업 완료
- [ ] 모든 테스트 통과 (backend: 80%+, frontend: 70%+)
- [ ] 모든 타입 체크 통과 (mypy, tsc)
- [ ] 각 기능에 대한 솔루션 문서 작성 (docs/solutions/)
- [ ] CLAUDE.md 업데이트 완료

**중요**: 위 조건이 **모두 TRUE**가 아니면 절대 `<promise>`를 출력하지 마세요. 거짓말하지 마세요.

#### 안전 규칙 (Ralph Loop 실행 시)

**절대 하지 말 것**:
- ❌ 테스트 통과하지 않으면 커밋하지 마세요
- ❌ 이 CLAUDE.md의 도메인 규칙 위반하지 마세요
- ❌ 하드코딩된 비밀 (API 키, 패스워드) 절대 금지
- ❌ `git push --force` 절대 금지
- ❌ 데이터베이스 삭제 명령 실행 금지

**필수 체크**:
- ✅ 모든 테스트 통과 확인
- ✅ 타입 체크 통과 확인 (`mypy backend/`, `npx tsc --noEmit`)
- ✅ 린트 통과 확인
- ✅ Clean Architecture 레이어 준수 확인

#### Ralph Loop 실행 방법

```bash
# 밤에 실행 (잠자기 전)
/rl "$(cat ralph-prompts/overnight-feature-development.md)" \
  --max-iterations 30 \
  --completion-promise "ALL_FEATURES_COMPLETE"
```

**참고**: @research/ralph-loop-compound-engineering-integration.md - 상세 통합 가이드

### 6.6 작업 크기 최적화

**원칙**: "각 작업은 단일 컨텍스트 윈도우 내에서 완료 가능해야"

**✅ 적절한 크기** (Snowball 예시):
- 데이터베이스 열 추가 및 마이그레이션
- 단일 UI 컴포넌트 구현
- Value Object 추가 및 테스트
- API 엔드포인트 1개 추가

**❌ 너무 큰 작업** (분할 필요):
- "전체 대시보드 구축" → 10-20개 작은 작업으로 분할
- "인증 시스템 추가" → 5-10개 작은 작업으로 분할
- "API 전체 리팩토링" → 엔드포인트별로 분할

### 6.7 모니터링

**진행 상황 추적**:
```bash
# Ralph Loop 상태 확인
head -20 .claude/ralph-loop.local.md

# 진행 파일 확인
cat .ralph-loop/progress.yaml

# 최근 커밋 확인
git log --oneline -10
```

**알림 설정** (선택):
- Slack/이메일 알림 (에러, 완료)
- `.claude/hooks/error-notification.sh`
- `.claude/hooks/completion-notification.sh`

---
