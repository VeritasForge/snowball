import sys
from pathlib import Path

# Ensure backend root and src are on the path when run directly
_root = Path(__file__).parent.parent
for _p in [str(_root), str(_root / "src")]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from datetime import datetime

import typer
from sqlalchemy.engine import URL
from sqlmodel import Session, SQLModel, select

from scripts.demo_data import DEMO_ACCOUNTS, DEMO_EMAIL, DEMO_PASSWORD, DemoAccount
from src.snowball.adapters.db.models import AccountModel, AssetModel, UserModel
from src.snowball.adapters.db.repositories import SqlAlchemyAuthRepository, SqlAlchemyAssetRepository
from src.snowball.adapters.external.market_data import RealMarketDataProvider
from src.snowball.infrastructure.db import engine
from src.snowball.infrastructure.security import PasswordHasher
from src.snowball.use_cases.assets import UpdateAssetPricesUseCase

app = typer.Typer(help="Snowball 관리 CLI")


@app.command()
def list_users():
    """가입된 사용자 목록 조회 (아이디 찾기)"""
    with Session(engine) as session:
        users = session.exec(select(UserModel)).all()
        if not users:
            typer.echo("등록된 사용자가 없습니다.")
            return
        typer.echo("등록된 사용자:")
        for i, user in enumerate(users, 1):
            typer.echo(f"  {i}. {user.email}  (가입일: {user.created_at.strftime('%Y-%m-%d')})")
        typer.echo(f"\n총 {len(users)}명")


@app.command()
def reset_password(
    email: str = typer.Argument(..., help="사용자 이메일"),
    new_password: str = typer.Argument(..., help="새 비밀번호"),
):
    """비밀번호 재설정"""
    with Session(engine) as session:
        repo = SqlAlchemyAuthRepository(session)
        user = repo.get_by_email(email)
        if not user:
            typer.echo(f"❌ 사용자를 찾을 수 없습니다: {email}", err=True)
            raise typer.Exit(1)

        user.password_hash = PasswordHasher.get_password_hash(new_password)
        user.updated_at = datetime.utcnow()
        repo.save(user)
        typer.echo(f"✅ 비밀번호가 변경되었습니다: {email}")


@app.command()
def update_prices():
    """모든 사용자 자산의 현재가를 시장 데이터로 갱신 (배치 전용)"""
    with Session(engine) as session:
        asset_repo = SqlAlchemyAssetRepository(session)
        market_data = RealMarketDataProvider()
        use_case = UpdateAssetPricesUseCase(asset_repo, market_data)
        count = use_case.execute()
        typer.echo(f"✅ {count}개 자산 현재가 갱신 완료")


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def is_local_database(url: URL) -> bool:
    """SQLite 파일이거나 이 컴퓨터의 DB 서버인지."""
    return url.get_backend_name() == "sqlite" or url.host in _LOCAL_HOSTS


def _add_demo_account(session: Session, user: UserModel, demo: DemoAccount) -> None:
    account = AccountModel(
        name=demo.name,
        cash=demo.cash,
        monthly_contribution=demo.monthly_contribution,
        projection_interval_years=int(demo.projection_interval_years),
        projection_end_years=demo.projection_end_years,
        user_id=user.id,
    )
    account.assets = [
        AssetModel(
            name=a.name, code=a.code, category=a.category,
            target_weight=a.target_weight, current_price=a.current_price,
            avg_price=a.avg_price, quantity=a.quantity,
        )
        for a in demo.assets
    ]
    session.add(account)


@app.command()
def seed_demo(
    on_first_run: bool = typer.Option(
        False, "--on-first-run",
        help="데모 계정이 아직 없을 때만 넣고, 로컬 DB가 아니면 건너뛴다 (서버 실행 명령용)",
    ),
):
    """로컬 DB에 확인용 데모 계정과 계좌를 넣는다 (여러 번 실행해도 안전)"""
    if not is_local_database(engine.url):
        if on_first_run:
            typer.echo("ℹ️  로컬 DB가 아니어서 데모 데이터를 건너뜁니다.")
            return
        typer.echo(
            "❌ 로컬 DB(SQLite 또는 localhost)에서만 실행할 수 있습니다. "
            "데모 계정은 비밀번호가 공개돼 있어 공용 DB에 넣지 않습니다.",
            err=True,
        )
        raise typer.Exit(1)

    # 서버를 한 번도 띄우지 않은 새 DB에서도 바로 쓸 수 있게 표를 먼저 만든다 (서버 시작 때와 같은 동작).
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        user = session.exec(select(UserModel).where(UserModel.email == DEMO_EMAIL)).first()
        if user and on_first_run:
            # 이미 한 번 넣었다. 그 뒤에 지우거나 고친 계좌를 되살리지 않는다.
            return
        if not user:
            user = UserModel(
                email=DEMO_EMAIL,
                password_hash=PasswordHasher.get_password_hash(DEMO_PASSWORD),
            )
            session.add(user)
            session.commit()
            session.refresh(user)

        existing = set(
            session.exec(select(AccountModel.name).where(AccountModel.user_id == user.id)).all()
        )
        added = [demo for demo in DEMO_ACCOUNTS if demo.name not in existing]
        for demo in added:
            _add_demo_account(session, user, demo)
        session.commit()

    typer.echo(f"✅ 데모 계좌 {len(added)}개 추가 (이미 있던 계좌 {len(DEMO_ACCOUNTS) - len(added)}개는 그대로 둠)")
    typer.echo(f"   로그인: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    app()
