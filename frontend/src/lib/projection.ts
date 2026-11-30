export const HORIZONS = [10, 20, 30] as const;
export const INFLATION_RATE = 0.025;
export const SHORT_PERIOD_YEARS = 10;
export const HIGH_RETURN_THRESHOLD = 0.15;

const MAX_YEARS = 30;

export interface Projection {
  lump: number;
  withContribution: number;
  difference: number;
}

export interface GrowthPoint {
  year: number;
  lump: number;
  withContribution: number;
}

/** 시작 금액만 둔 경우와 매월 말 적립을 더한 경우의 미래 금액. */
export function projectValue(
  start: number,
  annualReturn: number,
  monthly: number,
  years: number,
): Projection {
  const lump = start * (1 + annualReturn) ** years;
  const monthlyRate = (1 + annualReturn) ** (1 / 12) - 1;
  const contributed =
    monthlyRate === 0
      ? monthly * 12 * years
      : (monthly * ((1 + monthlyRate) ** (12 * years) - 1)) / monthlyRate;
  const withContribution = lump + contributed;
  return { lump, withContribution, difference: withContribution - lump };
}

/** 연 물가상승률로 할인한 현재 가치. */
export function presentValue(amount: number, years: number): number {
  return amount / (1 + INFLATION_RATE) ** years;
}

/** 0~30년 연도별 금액 (0년차는 두 선 모두 시작 금액). */
export function buildGrowthSeries(
  start: number,
  annualReturn: number,
  monthly: number,
): GrowthPoint[] {
  return Array.from({ length: MAX_YEARS + 1 }, (_, year) => {
    const { lump, withContribution } = projectValue(start, annualReturn, monthly, year);
    return { year, lump, withContribution };
  });
}

const withSeparators = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 2 });

/** 원 / 만 원 / 억 원 / 조 원 단위로 줄여 쓴 금액 표기 (억·조는 소수 둘째 자리까지). */
export function formatKoreanAmount(amount: number): string {
  const won = Math.round(Math.abs(amount));
  const sign = amount < 0 && won > 0 ? '-' : '';
  if (won < 10_000) return `${sign}${won.toLocaleString('en-US')}원`;
  const man = Math.round(won / 10_000);
  if (man < 10_000) return `${sign}${man.toLocaleString('en-US')}만 원`;
  // A value that rounds up to 10,000억 is shown as 1조, never as 10,000억.
  const eok = Number((won / 100_000_000).toFixed(2));
  if (eok < 10_000) return `${sign}${withSeparators(eok)}억 원`;
  const jo = Number((won / 1_000_000_000_000).toFixed(2));
  return `${sign}${withSeparators(jo)}조 원`;
}
