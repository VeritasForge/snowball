# Snowball - 자산배분 대시보드

투자 포트폴리오를 관리하고 목표 비중에 따른 리밸런싱 필요 금액과 수량을 자동으로 계산해주는 웹 대시보드입니다.

## 기술 스택
-   **Frontend**: Next.js 16+, React 19+, TypeScript, Tailwind CSS, Recharts, Lucide Icons
-   **Backend**: Python 3.12+, FastAPI, SQLModel, Pydantic V2, Finance DataReader, Uvicorn
-   **Database**: PostgreSQL (Docker)
-   **Package Managers**: uv (Backend), npm (Frontend)

## 시작하기 (Getting Started)

### 1. 데이터베이스 실행
Docker가 실행 중인지 확인한 후, 아래 명령어로 DB 컨테이너를 실행합니다.
```bash
docker-compose up -d
```

### 2. 백엔드(Backend) 설정 및 실행
백엔드는 Python 패키지 매니저인 `uv`를 사용합니다.
```bash
cd backend

# 서버 실행 (필요한 패키지가 자동으로 설치됩니다)
uv run uvicorn main:app --reload --port 8000
```
서버가 실행되면 API 문서는 http://localhost:8000/docs 에서 확인할 수 있습니다.

### 3. 프론트엔드(Frontend) 설정 및 실행
**주의:** `npm install` 시 권한 오류가 발생할 경우 아래 해결 방법을 참고하세요.

```bash
cd frontend

# 의존성 패키지 설치
npm install

# 개발 서버 실행
npm run dev
```
브라우저에서 http://localhost:3000 으로 접속하여 대시보드를 사용하세요.

### ⚠️ npm install 권한 오류 해결 방법
만약 `npm install` 실행 시 `EACCES: permission denied` 에러가 발생한다면, 다음 명령어를 순서대로 실행하여 권한을 복구하고 재시도하세요.

1. **npm 캐시 폴더 소유권 복구** (비밀번호 입력 필요)
   ```bash
   sudo chown -R $(whoami) ~/.npm
   ```

2. **캐시 및 모듈 정리**
   ```bash
   npm cache clean --force
   cd frontend
   rm -rf node_modules package-lock.json
   ```

3. **다시 설치**
   ```bash
   npm install
   ```
   *그래도 안 될 경우:* `npm install --force`

## 주요 기능
1.  **자산 관리**: "미국주식", "금" 등 자산명과 목표 비중(%) 등록 및 수정
2.  **포트폴리오 현황**: 각 자산의 현재가와 보유 수량 입력
3.  **리밸런싱 계산**: 목표 비중에 맞는 매수/매도 수량과 금액 자동 계산
4.  **실시간 데이터**: 10초 주기로 자산 현재가 자동 갱신
5.  **다중 계좌 지원**: 여러 투자 계좌를 독립적으로 관리
6.  **자산 배분 시각화**: Donut Chart로 포트폴리오 구성 비율 표시
7.  **모의 체결**: 매수/매도 버튼으로 거래 시뮬레이션 (DB 반영)
8.  **미래 자산 전망**: 목표 비중대로 자산배분을 유지했을 때 10/20/30년 뒤 금액을 "그냥 두면 / 매달 넣으면 / 차이"로 표와 그래프에 표시 (수익률은 과거 시세로 계산하며 입력하지 않음. 과거 수익률은 미래 수익을 보장하지 않음)

### 미래 자산 전망: 수익률 계산과 대응표
수익률은 종목의 과거 월말 가격으로 계산합니다. 상장한 지 얼마 안 된 종목은 데이터가 짧아 수익률이 부풀려지므로, 같은 지수를 따라가는 오래된 해외 종목으로 과거를 보충합니다. 이 짝은 `backend/src/snowball/domain/proxy_table.py`의 대응표(`PROXY_TABLE`)에 적혀 있습니다. 종목코드가 정확히 일치할 때만 보충하며 이름이 비슷하다는 이유로 붙이지 않습니다.

대응표에 종목을 추가하려면 다음 순서를 따릅니다.
1. `proxy_table.py`에 `ProxyEntry` 한 줄을 추가합니다. `basis`(근거)에는 추종 지수, 환율 노출 여부(`fx_exposed`), 짝이 맞는지 확인한 방법을 적습니다.
2. 형식 검증 테스트를 실행합니다.
   ```bash
   cd backend && uv run pytest tests/unit/domain/test_proxy_table.py --no-cov -q
   ```
3. 커밋하고 배포합니다.

미래 자산 전망의 수익률 요청은 로그인 없이 쓸 수 있으므로 접속 주소별 요청 횟수를 제한합니다. 환경 변수 `PORTFOLIO_RETURN_RATE_LIMIT`(기본값 `20/minute`)로 바꿀 수 있습니다.

---

## 테스트 실행 방법 (TDD)

본 프로젝트는 TDD 원칙을 준수하며, 핵심 비즈니스 로직(리밸런싱 계산 등)은 백엔드 테스트를 통해 검증됩니다.

### 백엔드 테스트 실행 (`pytest`)
백엔드 디렉토리에서 아래 명령어를 통해 작성된 테스트를 실행할 수 있습니다.

```bash
cd backend

# 모든 테스트 실행
PYTHONPATH=. uv run pytest

# 상세 결과 확인 (-v 옵션)
PYTHONPATH=. uv run pytest -v
```

**검증 항목:**
*   계좌(Portfolio) 생성 및 관리 로직
*   자산별 목표 금액 및 리밸런싱 매수/매도 수량 계산 로직
*   실제 매매 체결 시 예수금 차감 및 평단가 갱신 로직
<!-- pre-commit hooks verified on 2026-05-23 -->

