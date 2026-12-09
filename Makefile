.PHONY: run be fe help list-users reset-password update-prices seed-demo

# Default target
help:
	@echo "Available commands:"
	@echo "  make be                              - Run the backend server (첫 실행 때 로컬 DB에 데모 데이터를 넣음)"
	@echo "  make fe                              - Run the frontend server"
	@echo ""
	@echo "  make list-users                      - 가입된 사용자 목록 조회"
	@echo "  make reset-password EMAIL=? PWD=?    - 비밀번호 재설정"
	@echo "  make update-prices                   - 모든 자산 현재가 갱신 (배치)"
	@echo "  make seed-demo                       - 로컬 DB에 데모 계정과 계좌 넣기 (없는 계좌만 추가)"

# 'run' is a dummy target to allow 'make run be' syntax (compatibility)
run:
	@:

# 데모 계정이 아직 없는 로컬 DB에는 확인용 데이터를 먼저 넣는다.
# 앞의 '-' 는 이 단계가 실패해도(예: DB가 꺼져 있음) 서버 실행을 막지 않게 한다.
be:
	-@cd backend && uv run python scripts/manage.py seed-demo --on-first-run
	@echo "Starting Backend..."
	cd backend && uv run uvicorn main:app --reload

fe:
	@echo "Starting Frontend..."
	cd frontend && npm run dev

list-users:
	cd backend && uv run python scripts/manage.py list-users

reset-password:
	@test -n "$(EMAIL)" || (echo "Error: EMAIL is required. Usage: make reset-password EMAIL=user@example.com PWD=newpassword" && exit 1)
	@test -n "$(PWD)" || (echo "Error: PWD is required. Usage: make reset-password EMAIL=user@example.com PWD=newpassword" && exit 1)
	cd backend && uv run python scripts/manage.py reset-password $(EMAIL) $(PWD)

update-prices:
	cd backend && uv run python scripts/manage.py update-prices

seed-demo:
	cd backend && uv run python scripts/manage.py seed-demo
