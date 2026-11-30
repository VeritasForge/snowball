"""Proxy table (대응표): maps short-history tickers to a long-history USD ticker."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ProxyEntry:
    code: str  # 보충받는 종목
    name: str
    proxy_code: str  # 과거를 채워 줄 종목(달러 종목)
    fx_exposed: bool  # True = 보충 종목 가격을 원화로 환산, False = 달러 가격 그대로
    basis: str  # 이 짝이 맞다고 본 근거


PROXY_TABLE: dict[str, ProxyEntry] = {
    "360750": ProxyEntry(
        code="360750",
        name="TIGER 미국S&P500",
        proxy_code="SPY",
        fx_exposed=True,
        basis="S&P500 추종, 환율 노출. 주간 수익률 상관계수 0.75(원화 환산 SPY)",
    ),
    "133690": ProxyEntry(
        code="133690",
        name="TIGER 미국나스닥100",
        proxy_code="QQQ",
        fx_exposed=True,
        basis="나스닥100 추종, 환율 노출. 주간 수익률 상관계수 0.76(원화 환산 QQQ)",
    ),
}
