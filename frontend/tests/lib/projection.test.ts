import { describe, it, expect } from 'vitest';
import {
  projectValue,
  presentValue,
  buildGrowthSeries,
  buildHorizons,
  pickLabelYears,
  isValidInterval,
  isValidEndYears,
  formatKoreanAmount,
} from '../../src/lib/projection';

describe('projectValue', () => {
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
    expect(p.withContribution).toBe(p.lump);
    expect(p.difference).toBe(0);
  });
  it('stays finite at negative and total-loss returns', () => {
    expect(projectValue(1000, -0.05, 100, 30).lump).toBeCloseTo(1000 * 0.95 ** 30);
    const wiped = projectValue(1000, -1, 100, 10);
    expect(wiped.lump).toBe(0);
    expect(Number.isFinite(wiped.withContribution)).toBe(true);
  });
});

describe('presentValue', () => {
  it('discounts by 2.5% a year', () => {
    expect(Math.round(presentValue(660_848_852, 30))).toBe(315_054_856);
    expect(presentValue(100, 0)).toBe(100);
  });
});

describe('buildGrowthSeries', () => {
  it('builds 31 yearly points starting at the start amount', () => {
    const s = buildGrowthSeries(10_000_000, 0.07, 500_000);
    expect(s).toHaveLength(31);
    expect(s[0]).toEqual({ year: 0, lump: 10_000_000, withContribution: 10_000_000 });
    expect(Math.round(s[30].withContribution)).toBe(660_848_852);
  });
});

describe('formatKoreanAmount', () => {
  it.each([
    [105_197_379, '1.05억 원'],
    [660_848_852, '6.61억 원'],
    [300_000_000, '3억 원'],
    [85_525_866, '8,553만 원'],
    [19_671_514, '1,967만 원'],
    [9_500, '9,500원'],
    [0, '0원'],
    [99_995_000, '1억 원'],
    [9_999.6, '1만 원'],
    [-85_525_866, '-8,553만 원'],
    [-0.2, '0원'],
    [4_170_000_000_000, '4.17조 원'],
    [1_000_000_000_000, '1조 원'],
    [999_999_990_000, '1조 원'],
    [999_900_000_000, '9,999억 원'],
    [1_234_567_000_000_000, '1,234.57조 원'],
    [-4_170_000_000_000, '-4.17조 원'],
  ])('formats %d as %s', (n, s) => expect(formatKoreanAmount(n)).toBe(s));
});

describe('buildHorizons', () => {
  it.each([
    [10, 30, [10, 20, 30]],
    [2, 10, [2, 4, 6, 8, 10]],
    [5, 12, [5, 10, 12]],
    [10, 3, [3]],
    [10, 1, [1]],
    [5, 50, [5, 10, 15, 20, 25, 30, 35, 40, 45, 50]],
  ])('간격 %i년, 끝 %i년', (interval, end, expected) => {
    expect(buildHorizons(interval, end)).toEqual(expected);
  });

  it('2년 간격 50년은 25행이고 마지막이 50이다', () => {
    const rows = buildHorizons(2, 50);
    expect(rows).toHaveLength(25);
    expect(rows.at(-1)).toBe(50);
  });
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
  it('빈 목록은 빈 목록', () => {
    expect(pickLabelYears([])).toEqual([]);
  });
});

describe('isValidInterval / isValidEndYears', () => {
  it('간격은 2·5·10만 허용한다', () => {
    expect([2, 5, 10].every(isValidInterval)).toBe(true);
    expect([3, 0, '2', undefined].some(isValidInterval)).toBe(false);
  });
  it('끝 시점은 1~50 정수만 허용한다', () => {
    expect([1, 30, 50].every(isValidEndYears)).toBe(true);
    expect([0, 51, 12.5, NaN, '30', undefined].some(isValidEndYears)).toBe(false);
  });
});

describe('buildGrowthSeries 끝 시점', () => {
  it('끝 시점을 주면 0년부터 그 해까지 만든다', () => {
    const s = buildGrowthSeries(10_000_000, 0.07, 500_000, 12);
    expect(s).toHaveLength(13);
    expect(s.at(-1)?.year).toBe(12);
  });
  it('끝 시점 1년이면 점이 두 개다', () => {
    expect(buildGrowthSeries(10_000_000, 0.07, 500_000, 1)).toHaveLength(2);
  });
  it('끝 시점을 안 주면 30년까지다', () => {
    expect(buildGrowthSeries(10_000_000, 0.07, 500_000)).toHaveLength(31);
  });
});
