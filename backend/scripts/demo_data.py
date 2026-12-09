"""로컬 확인용 데모 데이터.

`uv run python scripts/manage.py seed-demo` 가 이 내용을 로컬 DB에 넣는다.
미래 자산 전망 화면을 확인할 때 쓰는 세 가지 경우를 담고 있다:
기본 설정(10년 간격 · 30년), 5년 간격 · 25년, 2년 간격 · 10년.
가격과 수량은 화면 확인용으로 정한 값이며 실제 시세가 아니다.
"""
from dataclasses import dataclass

from src.snowball.domain.enums import AssetCategory, ProjectionInterval

# 로컬 DB 전용 로그인. seed-demo 는 로컬이 아닌 DB에서는 실행을 거부한다.
DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Demo-pass-123!"


@dataclass(frozen=True)
class DemoAsset:
    name: str
    code: str
    category: AssetCategory
    target_weight: float
    current_price: float
    avg_price: float
    quantity: float


@dataclass(frozen=True)
class DemoAccount:
    name: str
    cash: float
    monthly_contribution: float
    projection_interval_years: ProjectionInterval
    projection_end_years: int
    assets: tuple[DemoAsset, ...]


DEMO_ACCOUNTS: tuple[DemoAccount, ...] = (
    DemoAccount(
        name="데모 계좌",
        cash=0,
        monthly_contribution=500_000,
        projection_interval_years=ProjectionInterval.YEARS_10,
        projection_end_years=30,
        assets=(
            DemoAsset("SPY", "SPY", AssetCategory.STOCK, 60, 800_000, 700_000, 10),
            DemoAsset("KODEX 200", "069500", AssetCategory.STOCK, 40, 40_000, 35_000, 50),
        ),
    ),
    # 360750 은 대응표에 있어 "SPY로 보충했습니다" 안내가 함께 보인다.
    DemoAccount(
        name="연금 계좌 (국내 상장 해외지수)",
        cash=3_000_000,
        monthly_contribution=300_000,
        projection_interval_years=ProjectionInterval.YEARS_5,
        projection_end_years=25,
        assets=(
            DemoAsset("TIGER 미국S&P500", "360750", AssetCategory.STOCK, 50, 21_000, 17_500, 400),
            DemoAsset("TIGER 미국나스닥100", "133690", AssetCategory.STOCK, 20, 140_000, 110_000, 25),
            DemoAsset("KOSEF 국고채10년", "148070", AssetCategory.BOND, 20, 110_000, 115_000, 30),
            DemoAsset("KODEX 골드선물(H)", "132030", AssetCategory.COMMODITY, 10, 19_000, 15_000, 100),
        ),
    ),
    DemoAccount(
        name="가까운 목표 (2년 간격)",
        cash=500_000,
        monthly_contribution=1_000_000,
        projection_interval_years=ProjectionInterval.YEARS_2,
        projection_end_years=10,
        assets=(
            DemoAsset("KODEX 200", "069500", AssetCategory.STOCK, 40, 40_000, 36_000, 100),
            DemoAsset("SPY", "SPY", AssetCategory.STOCK, 40, 800_000, 720_000, 5),
            DemoAsset("TLT", "TLT", AssetCategory.BOND, 20, 125_000, 135_000, 16),
        ),
    ),
)
