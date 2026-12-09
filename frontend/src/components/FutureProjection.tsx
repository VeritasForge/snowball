import React, { useMemo, useState } from 'react';
import type { Account, PortfolioReturn, ProjectionRangePatch } from '../types';
import type { ProjectionInterval } from '../lib/projection';
import { NumberFormatInput } from './NumberFormatInput';
import { ProjectionChart } from './ProjectionChart';
import { usePortfolioReturn } from '../lib/hooks/usePortfolioReturn';
import {
  DEFAULT_END_YEARS, DEFAULT_INTERVAL_YEARS, HIGH_RETURN_THRESHOLD, INTERVAL_OPTIONS, SHORT_PERIOD_YEARS,
  buildGrowthSeries, buildHorizons, formatKoreanAmount, isValidEndYears, pickLabelYears, presentValue, projectValue,
} from '../lib/projection';

interface FutureProjectionProps {
  account: Account;
  onUpdateMonthlyContribution: (accountId: number, value: string | number) => void;
  onUpdateProjectionRange: (accountId: number, patch: ProjectionRangePatch) => void;
}

const CARD = 'bg-card rounded-lg shadow-sm p-5 border border-border';
const WARNING = 'text-xs text-warning border border-warning/50 rounded px-2 py-1';

function Message({ children }: { children: React.ReactNode }) {
  return <p role="status" className="text-muted text-sm py-6 text-center">{children}</p>;
}

/** "2005-01" → "2005년 1월" */
const monthLabel = (month: string) => {
  const [year, mon] = month.split('-').map(Number);
  return `${year}년 ${mon}월`;
};

type ReadyPeriod = { period_start: string; period_end: string };

type ReadyResult = PortfolioReturn & ReadyPeriod & { annual_return: number; years: number };

const TH = 'sticky top-0 z-10 bg-card font-medium pb-2';

function ProjectionTable({ start, annualReturn, monthly, horizons }: {
  start: number; annualReturn: number; monthly: number; horizons: number[];
}) {
  const withContribution = monthly > 0;
  return (
    <table className="w-full text-sm font-mono tabular-nums">
      <thead>
        <tr className="text-muted text-xs">
          <th className={`text-left ${TH}`}><span className="sr-only">기간</span></th>
          <th className={`text-right ${TH}`}>그냥 두면</th>
          {withContribution && <th className={`text-right ${TH}`}>매달 넣으면</th>}
          {withContribution && <th className={`text-right ${TH}`}>차이</th>}
        </tr>
      </thead>
      <tbody>
        {horizons.map((years) => {
          const p = projectValue(start, annualReturn, monthly, years);
          const shown = withContribution ? p.withContribution : p.lump;
          return (
            <tr key={years} className="border-t border-border align-top">
              <th scope="row" className="text-left font-medium py-3 text-foreground whitespace-nowrap">{years}년 뒤</th>
              <td className="text-right py-3 whitespace-nowrap">
                <div>{formatKoreanAmount(p.lump)}</div>
                {!withContribution && <PresentValue amount={shown} years={years} />}
              </td>
              {withContribution && (
                <td className="text-right py-3 whitespace-nowrap">
                  <div className="text-base font-bold text-accent">{formatKoreanAmount(p.withContribution)}</div>
                  <PresentValue amount={p.withContribution} years={years} />
                </td>
              )}
              {withContribution && <td className="text-right py-3 whitespace-nowrap">+{formatKoreanAmount(p.difference)}</td>}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function PresentValue({ amount, years }: { amount: number; years: number }) {
  return <div className="text-xs text-muted">지금 가치로 약 {formatKoreanAmount(presentValue(amount, years))}</div>;
}

const RADIO = 'px-2 py-1 text-sm rounded border cursor-pointer has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-accent';

function IntervalSelect({ accountId, value, onSelect }: {
  accountId: number; value: number; onSelect: (years: ProjectionInterval) => void;
}) {
  const labelId = `interval-label-${accountId}`;
  return (
    <div className="flex items-center gap-2 text-sm text-muted">
      <span id={labelId}>간격</span>
      <div role="radiogroup" aria-labelledby={labelId} className="flex items-center gap-1">
        {INTERVAL_OPTIONS.map((years) => (
          <label
            key={years}
            className={`${RADIO} ${value === years ? 'border-accent text-accent font-bold' : 'border-border text-muted hover:bg-secondary'}`}
          >
            <input
              type="radio" name={`projection-interval-${accountId}`} className="sr-only"
              checked={value === years}
              onChange={() => value !== years && onSelect(years)}
            />
            {years}년
          </label>
        ))}
      </div>
    </div>
  );
}

/** Keeps the typed text locally; commits once on blur or Enter, reverting anything invalid. */
function EndYearInput({ value, onCommit }: { value: number; onCommit: (years: number) => void }) {
  const [draft, setDraft] = useState(String(value));
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    setSeen(value);
    setDraft(String(value));
  }
  const commit = () => {
    const text = draft.trim();
    const years = Number(text);
    if (/^\d+$/.test(text) && isValidEndYears(years) && years !== value) onCommit(years);
    else setDraft(String(value));
  };
  return (
    <div className="flex items-center gap-2 text-sm text-muted">
      <input
        aria-label="끝 시점 (년 뒤까지)" inputMode="numeric" value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === 'Enter' && commit()}
        className="w-12 text-right font-bold border-b-2 border-warning/50 focus:border-warning outline-none bg-transparent text-foreground font-mono tabular-nums"
      />
      년 뒤까지
    </div>
  );
}

export function FutureProjection({ account, onUpdateMonthlyContribution, onUpdateProjectionRange }: FutureProjectionProps) {
  // Only holdings feed the return request; the contribution must never trigger one.
  const { phase, result, retry } = usePortfolioReturn(account.assets);
  // The server returns trimmed, upper-cased codes.
  const nameOf = (code: string) => account.assets.find((a) => a.code?.trim().toUpperCase() === code)?.name ?? code;

  const ok = phase === 'ready' && result?.status === 'ok' ? (result as ReadyResult) : null;
  const monthly = account.monthly_contribution;
  // A server deployed before the range fields existed returns accounts without them.
  const interval = account.projection_interval_years ?? DEFAULT_INTERVAL_YEARS;
  const endYears = account.projection_end_years ?? DEFAULT_END_YEARS;
  const horizons = useMemo(() => buildHorizons(interval, endYears), [interval, endYears]);
  const labelYears = useMemo(() => pickLabelYears(horizons), [horizons]);
  const series = useMemo(
    () => (ok ? buildGrowthSeries(account.total_asset_value, ok.annual_return, monthly, endYears) : []),
    [ok, account.total_asset_value, monthly, endYears],
  );

  const body = () => {
    if (account.assets.length === 0 || account.total_asset_value <= 0) return <Message>자산을 추가하면 전망이 표시됩니다</Message>;
    if (phase === 'loading') return <Message>전망을 계산하는 중…</Message>;
    if (phase === 'error') {
      return (
        <div className="py-6 text-center">
          <p role="alert" className="text-muted text-sm mb-3">전망을 계산하지 못했습니다</p>
          <button onClick={retry} className="px-3 py-1.5 rounded border border-border text-sm hover:bg-secondary">다시 시도</button>
        </div>
      );
    }
    if (!ok) {
      switch (result?.status) {
        case 'no_target_weight': return <Message>목표 비중을 입력하면 전망이 표시됩니다</Message>;
        case 'price_not_found':
          return <Message>{result.missing_codes.map(nameOf).join(', ')}의 과거 시세를 찾지 못해 전망을 계산할 수 없습니다</Message>;
        default: return <Message>과거 데이터가 부족해 전망을 계산할 수 없습니다</Message>;
      }
    }
    return (
      <>
        <div className="flex flex-wrap items-center gap-2 mb-4">
          <span className="text-sm text-foreground">
            이 배분의 과거 연 수익률 {(ok.annual_return * 100).toFixed(1)}% (최근 {ok.years.toFixed(1)}년 기준)
          </span>
          {ok.years < SHORT_PERIOD_YEARS && <span role="note" className={WARNING}>기간이 짧아 실제와 크게 다를 수 있습니다</span>}
          {ok.annual_return > HIGH_RETURN_THRESHOLD && (
            <span role="note" className={WARNING}>{`과거 수익률이 매우 높습니다. 같은 속도가 ${endYears}년 동안 이어지기는 어렵습니다`}</span>
          )}
        </div>
        <div className="flex flex-col lg:flex-row gap-6">
          <div className="flex-1 min-w-0">
            <ProjectionChart series={series} showContribution={monthly > 0} labelYears={labelYears} />
            <p className="flex gap-4 text-xs text-muted mt-1 justify-center">
              {monthly > 0 && <span className="text-accent"><span aria-hidden="true">━</span> 매달 넣으면</span>}
              <span><span aria-hidden="true">┄</span> 그냥 두면</span>
            </p>
          </div>
          <div className="lg:w-[420px] shrink-0 overflow-x-auto overflow-y-auto max-h-[360px]">
            <ProjectionTable start={account.total_asset_value} annualReturn={ok.annual_return} monthly={monthly} horizons={horizons} />
          </div>
        </div>
        <div className="mt-4 text-xs text-muted space-y-1">
          <p>계산 기간: {monthLabel(ok.period_start)} ~ {monthLabel(ok.period_end)}</p>
          {ok.substitutions.map((s) => (
            <p key={s.code}>{nameOf(s.code)}의 {monthLabel(s.before_month)} 이전은 {s.proxy_code}로 보충했습니다</p>
          ))}
          <p>과거 수익률은 미래 수익을 보장하지 않습니다</p>
        </div>
      </>
    );
  };

  return (
    <section className={CARD} aria-labelledby="future-projection-title">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h3 id="future-projection-title" className="text-muted text-sm font-medium">미래 자산 전망</h3>
        <IntervalSelect
          accountId={account.id}
          value={interval}
          onSelect={(years) => onUpdateProjectionRange(account.id, { projection_interval_years: years })}
        />
        <EndYearInput
          value={endYears}
          onCommit={(years) => onUpdateProjectionRange(account.id, { projection_end_years: years })}
        />
        <label className="flex items-center gap-2 text-sm text-muted">
          월 적립액
          <NumberFormatInput
            aria-label="월 적립액"
            value={monthly}
            onChange={(val) => onUpdateMonthlyContribution(account.id, val)}
            className="w-32 text-right font-bold border-b-2 border-warning/50 focus:border-warning outline-none bg-transparent text-foreground font-mono tabular-nums"
          />
          원
        </label>
      </div>
      {body()}
    </section>
  );
}
