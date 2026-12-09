import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { ProjectionChart } from '../../src/components/ProjectionChart';
import { buildGrowthSeries } from '../../src/lib/projection';

type Fmt = (v: number) => string;
type Kids = { children?: React.ReactNode };
type LineLabel = (p: { x: number; y: number; value: number; index: number }) => React.ReactNode;

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: Kids) => <div data-testid="responsive-container">{children}</div>,
  ComposedChart: ({ children }: Kids) => <div data-testid="chart">{children}</div>,
  CartesianGrid: () => null,
  XAxis: ({ tickFormatter, ticks }: { tickFormatter: Fmt; ticks?: number[] }) => <div data-testid="x-axis" data-ticks={ticks?.join(',')}>{tickFormatter(0)}|{tickFormatter(10)}</div>,
  YAxis: ({ tickFormatter, width }: { tickFormatter: Fmt; width: number }) => (
    <div data-testid="y-axis" data-width={width}>{tickFormatter(100_000_000)}|{tickFormatter(85_000_000)}</div>
  ),
  Tooltip: ({ formatter, labelFormatter }: { formatter: Fmt; labelFormatter: Fmt }) => (
    <div data-testid="tooltip">{formatter(5_000_000)}|{labelFormatter(0)}|{labelFormatter(3)}</div>
  ),
  Area: ({ dataKey, stackId }: { dataKey: string; stackId: string }) => <div data-testid="area" data-key={dataKey} data-stack={stackId} />,
  Line: ({ dataKey, strokeDasharray, label }: { dataKey: string; strokeDasharray?: string; label?: LineLabel }) => (
    <div data-testid="line" data-key={dataKey} data-dash={strokeDasharray ?? ''}>
      {label && Array.from({ length: 51 }, (_, year) => year).map((year) => (
        <svg key={year} data-testid={`${dataKey}-label-${year}`}>
          {label({ x: 1, y: 2, value: 12_345_678, index: year })}
        </svg>
      ))}
    </div>
  ),
}));

const series = buildGrowthSeries(10_000_000, 0.07, 500_000);

describe('ProjectionChart', () => {
  it('접근 가능한 이름이 있는 그림으로 노출된다', () => {
    render(<ProjectionChart series={series} showContribution labelYears={[10, 20, 30]} />);
    expect(screen.getByRole('img', { name: '30년 자산 성장 그래프' })).toBeInTheDocument();
  });

  it('showContribution이 true면 선 2개와 사이 면을 그린다', () => {
    render(<ProjectionChart series={series} showContribution labelYears={[10, 20, 30]} />);
    const lines = screen.getAllByTestId('line');
    expect(lines.map((l) => l.getAttribute('data-key'))).toEqual(['withContribution', 'lump']);
    expect(lines[1].getAttribute('data-dash')).not.toBe('');
    expect(screen.getAllByTestId('area')).toHaveLength(2);
  });

  it('showContribution이 false면 선 1개만 그린다', () => {
    render(<ProjectionChart series={series} showContribution={false} labelYears={[10, 20, 30]} />);
    const lines = screen.getAllByTestId('line');
    expect(lines).toHaveLength(1);
    expect(lines[0].getAttribute('data-key')).toBe('lump');
    expect(screen.queryAllByTestId('area')).toHaveLength(0);
  });

  it('10·20·30년 지점에만 금액을 적는다', () => {
    render(<ProjectionChart series={series} showContribution labelYears={[10, 20, 30]} />);
    expect(screen.getByTestId('withContribution-label-10')).toHaveTextContent('1,235만 원');
    expect(screen.getByTestId('withContribution-label-30')).toHaveTextContent('1,235만 원');
    expect(screen.getByTestId('withContribution-label-0')).toBeEmptyDOMElement();
  });

  it('마지막(30년) 금액은 오른쪽 끝에 맞춰 잘리지 않게 하고 나머지는 가운데에 둔다', () => {
    render(<ProjectionChart series={series} showContribution labelYears={[10, 20, 30]} />);
    const anchor = (year: number) =>
      screen.getByTestId(`withContribution-label-${year}`).querySelector('text')!.getAttribute('text-anchor');
    expect(anchor(30)).toBe('end');
    expect(anchor(10)).toBe('middle');
    expect(anchor(20)).toBe('middle');
  });

  it('축과 툴팁은 한국어 표기를 쓴다', () => {
    render(<ProjectionChart series={series} showContribution labelYears={[10, 20, 30]} />);
    expect(screen.getByTestId('x-axis')).toHaveTextContent('지금|10년');
    expect(screen.getByTestId('y-axis')).toHaveTextContent('1억 원|8,500만 원');
    expect(screen.getByTestId('tooltip')).toHaveTextContent('500만 원|지금|3년 뒤');
  });

  it('세로축 폭은 가장 큰 금액 표기가 들어가도록 넓어진다', () => {
    const yWidth = (start: number) => {
      const { unmount } = render(
        <ProjectionChart series={buildGrowthSeries(start, 0.07, 0)} showContribution={false} labelYears={[10, 20, 30]} />,
      );
      const width = Number(screen.getByTestId('y-axis').getAttribute('data-width'));
      unmount();
      return width;
    };
    expect(yWidth(10_000_000)).toBe(72);
    // 30년 뒤 약 1,522조 원 → "1,522.34조 원"(11자)
    expect(yWidth(200_000_000_000_000)).toBeGreaterThanOrEqual(12 + 7 * 11);
  });

  it('대체 설명에 끝 시점을 적는다', () => {
    const short = buildGrowthSeries(10_000_000, 0.07, 500_000, 12);
    render(<ProjectionChart series={short} showContribution labelYears={[5, 10, 12]} />);
    expect(screen.getByRole('img', { name: '12년 자산 성장 그래프' })).toBeInTheDocument();
    expect(screen.getByTestId('x-axis')).toHaveAttribute('data-ticks', '0,5,10,12');
  });

  it('labelYears 지점에만 금액을 적는다', () => {
    const long = buildGrowthSeries(10_000_000, 0.07, 0, 50);
    const { container } = render(
      <ProjectionChart series={long} showContribution={false} labelYears={[10, 20, 30, 40, 50]} />,
    );
    expect(container.querySelectorAll('text')).toHaveLength(5);
    expect(screen.getByTestId('lump-label-40')).toHaveTextContent('1,235만 원');
    expect(screen.getByTestId('lump-label-15')).toBeEmptyDOMElement();
  });

  it('마지막 지점의 금액은 오른쪽 끝에 맞추고 나머지는 가운데에 둔다', () => {
    const short = buildGrowthSeries(10_000_000, 0.07, 500_000, 12);
    render(<ProjectionChart series={short} showContribution labelYears={[5, 10, 12]} />);
    const anchor = (year: number) =>
      screen.getByTestId(`withContribution-label-${year}`).querySelector('text')!.getAttribute('text-anchor');
    expect(anchor(12)).toBe('end');
    expect(anchor(5)).toBe('middle');
    expect(anchor(10)).toBe('middle');
  });

  it('끝 시점 1년이면 금액을 한 곳에만 적는다', () => {
    const one = buildGrowthSeries(10_000_000, 0.07, 0, 1);
    const { container } = render(<ProjectionChart series={one} showContribution={false} labelYears={[1]} />);
    expect(one).toHaveLength(2);
    expect(container.querySelectorAll('text')).toHaveLength(1);
    expect(screen.getByRole('img', { name: '1년 자산 성장 그래프' })).toBeInTheDocument();
  });
});
