export const HORIZONS = [10, 20, 30] as const;
export const INFLATION_RATE = 0.025;
export const SHORT_PERIOD_YEARS = 10;
export const HIGH_RETURN_THRESHOLD = 0.15;

export const INTERVAL_OPTIONS = [2, 5, 10] as const;
export type ProjectionInterval = (typeof INTERVAL_OPTIONS)[number];
export const DEFAULT_INTERVAL_YEARS = 10;
export const DEFAULT_END_YEARS = 30;
export const MIN_END_YEARS = 1;
export const MAX_END_YEARS = 50;
export const MAX_CHART_LABELS = 6;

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

/** 간격마다 한 행, 배수가 아닌 끝 시점은 마지막 행으로 둔 표의 연도 목록. */
export function buildHorizons(intervalYears: number, endYears: number): number[] {
  const years: number[] = [];
  for (let year = intervalYears; year < endYears; year += intervalYears) years.push(year);
  years.push(endYears);
  return years;
}

/** 그래프에 글자를 붙일 연도: 최대 6개, 끝 시점부터 거꾸로 같은 칸 수마다 고른다. */
export function pickLabelYears(horizons: number[]): number[] {
  if (horizons.length <= MAX_CHART_LABELS) return horizons;
  const step = Math.ceil(horizons.length / MAX_CHART_LABELS);
  return horizons.filter((_, i) => (horizons.length - 1 - i) % step === 0);
}

export function isValidInterval(value: unknown): value is ProjectionInterval {
  return INTERVAL_OPTIONS.some((option) => option === value);
}

export function isValidEndYears(value: unknown): value is number {
  return (
    typeof value === 'number' &&
    Number.isInteger(value) &&
    value >= MIN_END_YEARS &&
    value <= MAX_END_YEARS
  );
}

/** 0년부터 끝 시점까지 연도별 금액 (0년차는 두 선 모두 시작 금액). */
export function buildGrowthSeries(
  start: number,
  annualReturn: number,
  monthly: number,
  endYears: number = DEFAULT_END_YEARS,
): GrowthPoint[] {
  return Array.from({ length: endYears + 1 }, (_, year) => {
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
