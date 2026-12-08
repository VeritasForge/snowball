import React, { useCallback, useMemo } from 'react';
import {
  Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { formatKoreanAmount, type GrowthPoint } from '../lib/projection';

interface ProjectionChartProps {
  series: GrowthPoint[];
  showContribution: boolean;
  labelYears: number[];
}

const yearLabel = (year: number) => (year === 0 ? '지금' : `${year}년`);

interface LabelProps {
  x?: string | number;
  y?: string | number;
  value?: unknown;
  index?: number;
}

// About 7px per character at fontSize 11 plus room for the tick mark; never narrower than 72px.
const yAxisWidth = (series: GrowthPoint[]) => {
  const top = Math.max(0, ...series.map((p) => Math.max(p.lump, p.withContribution)));
  return Math.max(72, 12 + 7 * formatKoreanAmount(top).length);
};

export function ProjectionChart({ series, showContribution, labelYears }: ProjectionChartProps) {
  const lastYear = series[series.length - 1].year;
  // Stack the gap on top of the lump line so the band between the two lines is filled.
  const data = useMemo(
    () => series.map((p) => ({ ...p, gap: p.withContribution - p.lump })),
    [series],
  );
  const yWidth = useMemo(() => yAxisWidth(series), [series]);
  const ticks = useMemo(() => [0, ...labelYears], [labelYears]);
  // The last label grows leftward from its point so it is never cut off at the right edge.
  const renderHorizonLabel = useCallback(
    ({ x = 0, y = 0, value = 0, index = 0 }: LabelProps) =>
      labelYears.includes(index) ? (
        <text x={x} y={Number(y) - 8} textAnchor={index === lastYear ? 'end' : 'middle'} fontSize={11} fill="currentColor" className="font-mono">
          {formatKoreanAmount(Number(value))}
        </text>
      ) : null,
    [labelYears, lastYear],
  );

  return (
    <div role="img" aria-label={`${lastYear}년 자산 성장 그래프`} className="h-[280px] w-full text-foreground">
      <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 320, height: 280 }}>
        <ComposedChart data={data} margin={{ top: 24, right: 16, bottom: 4, left: 8 }}>
          <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
          <XAxis
            dataKey="year" ticks={ticks} tickFormatter={yearLabel}
            stroke="var(--muted)" tick={{ fill: 'var(--muted)', fontSize: 11 }}
          />
          <YAxis
            width={yWidth} tickFormatter={formatKoreanAmount}
            stroke="var(--muted)" tick={{ fill: 'var(--muted)', fontSize: 11 }}
          />
          <Tooltip
            formatter={(value) => formatKoreanAmount(Number(value))}
            labelFormatter={(year) => (Number(year) === 0 ? '지금' : `${year}년 뒤`)}
            contentStyle={{ backgroundColor: 'var(--card)', borderColor: 'var(--border)', borderRadius: '0.5rem' }}
            itemStyle={{ color: 'var(--foreground)' }}
          />
          {showContribution && (
            <>
              <Area dataKey="lump" stackId="gap" stroke="none" fill="none" isAnimationActive={false} legendType="none" tooltipType="none" />
              <Area dataKey="gap" stackId="gap" stroke="none" fill="var(--accent)" fillOpacity={0.15} isAnimationActive={false} legendType="none" tooltipType="none" />
              <Line
                dataKey="withContribution" name="매달 넣으면" type="monotone" stroke="var(--accent)" strokeWidth={2.5}
                dot={false} isAnimationActive={false} label={renderHorizonLabel}
              />
            </>
          )}
          <Line
            dataKey="lump" name="그냥 두면" type="monotone" stroke="var(--muted)" strokeWidth={2}
            strokeDasharray="6 4" dot={false} isAnimationActive={false}
            label={showContribution ? undefined : renderHorizonLabel}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
