import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { FutureProjection } from '../../src/components/FutureProjection';
import type { Account, PortfolioReturn } from '../../src/types';

const mockUsePortfolioReturn = vi.fn();
vi.mock('../../src/lib/hooks/usePortfolioReturn', () => ({
  usePortfolioReturn: (assets: unknown) => mockUsePortfolioReturn(assets),
}));

const chartProps = vi.fn();
vi.mock('../../src/components/ProjectionChart', () => ({
  ProjectionChart: (props: { showContribution: boolean; series: unknown[] }) => {
    chartProps(props);
    return <div data-testid="projection-chart" />;
  },
}));

const asset = {
  id: 1, account_id: 1, name: 'TIGER 미국S&P500', code: '360750', category: '주식',
  target_weight: 100, current_price: 1, avg_price: 1, quantity: 1, current_value: 1,
  invested_amount: 1, pl_amount: 0, pl_rate: 0, current_weight: 100, target_value: 1,
  diff_value: 0, action: 'HOLD' as const, action_quantity: 0,
};

const makeAccount = (over: Partial<Account> = {}): Account => ({
  id: 1, name: 'A', cash: 0, monthly_contribution: 500_000, projection_interval_years: 10, projection_end_years: 30, assets: [asset],
  total_asset_value: 10_000_000, total_invested_value: 1, total_pl_amount: 0, total_pl_rate: 0,
  ...over,
});

const okResult = (over: Partial<PortfolioReturn> = {}): PortfolioReturn => ({
  status: 'ok', annual_return: 0.07, period_start: '2005-01', period_end: '2025-01',
  years: 20.1, substitutions: [], missing_codes: [], ...over,
});

const ready = (result: PortfolioReturn) =>
  mockUsePortfolioReturn.mockReturnValue({ phase: 'ready', result, retry: vi.fn() });

const SHORT = '기간이 짧아 실제와 크게 다를 수 있습니다';
const HIGH = '과거 수익률이 매우 높습니다. 같은 속도가 30년 동안 이어지기는 어렵습니다';

describe('FutureProjection', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    ready(okResult());
  });

  describe('금액이 보이지 않는 상태', () => {
    it('자산이 없으면 안내 문구', () => {
      render(<FutureProjection account={makeAccount({ assets: [] })} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('자산을 추가하면 전망이 표시됩니다')).toBeInTheDocument();
      expect(screen.queryByText('10년 뒤')).not.toBeInTheDocument();
    });

    it('총 자산이 0 이하면 안내 문구', () => {
      render(<FutureProjection account={makeAccount({ total_asset_value: 0 })} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('자산을 추가하면 전망이 표시됩니다')).toBeInTheDocument();
      expect(screen.queryByText('10년 뒤')).not.toBeInTheDocument();
    });

    it('계산 중이면 금액 없이 안내', () => {
      mockUsePortfolioReturn.mockReturnValue({ phase: 'loading', result: null, retry: vi.fn() });
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('전망을 계산하는 중…')).toBeInTheDocument();
      expect(screen.queryByText('10년 뒤')).not.toBeInTheDocument();
    });

    it('오류면 안내와 다시 시도 버튼, 누르면 retry', () => {
      const retry = vi.fn();
      mockUsePortfolioReturn.mockReturnValue({ phase: 'error', result: null, retry });
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('전망을 계산하지 못했습니다')).toBeInTheDocument();
      expect(screen.queryByText('10년 뒤')).not.toBeInTheDocument();
      fireEvent.click(screen.getByRole('button', { name: '다시 시도' }));
      expect(retry).toHaveBeenCalledTimes(1);
    });

    it('목표 비중이 없으면 안내', () => {
      ready(okResult({ status: 'no_target_weight', annual_return: null, years: null }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('목표 비중을 입력하면 전망이 표시됩니다')).toBeInTheDocument();
      expect(screen.queryByText('10년 뒤')).not.toBeInTheDocument();
    });

    it('시세를 못 찾으면 종목 이름을 쉼표로 잇고, 모르는 코드는 그대로 쓴다', () => {
      ready(okResult({ status: 'price_not_found', annual_return: null, years: null, missing_codes: ['360750', '999999'] }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('TIGER 미국S&P500, 999999의 과거 시세를 찾지 못해 전망을 계산할 수 없습니다')).toBeInTheDocument();
      expect(screen.queryByText('10년 뒤')).not.toBeInTheDocument();
    });

    it('계좌에 없는 코드만 있으면 코드를 그대로 쓴다', () => {
      ready(okResult({ status: 'price_not_found', annual_return: null, years: null, missing_codes: ['999999'] }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('999999의 과거 시세를 찾지 못해 전망을 계산할 수 없습니다')).toBeInTheDocument();
    });

    it('과거 데이터가 부족하면 안내', () => {
      ready(okResult({ status: 'insufficient_history', annual_return: null, years: null }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('과거 데이터가 부족해 전망을 계산할 수 없습니다')).toBeInTheDocument();
      expect(screen.queryByText('10년 뒤')).not.toBeInTheDocument();
    });
  });

  describe('ok', () => {
    it('머리줄과 적립 있는 표를 보인다', () => {
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByRole('heading', { name: '미래 자산 전망' })).toBeInTheDocument();
      expect(screen.getByText(/7\.0%/)).toBeInTheDocument();
      expect(screen.getByText(/최근 20\.1년 기준/)).toBeInTheDocument();
      expect(screen.getByRole('columnheader', { name: '그냥 두면' })).toBeInTheDocument();
      expect(screen.getByRole('columnheader', { name: '매달 넣으면' })).toBeInTheDocument();
      expect(screen.getByRole('columnheader', { name: '차이' })).toBeInTheDocument();
      expect(screen.getByText('10년 뒤')).toBeInTheDocument();
      expect(screen.getByText('20년 뒤')).toBeInTheDocument();
      expect(screen.getByText('30년 뒤')).toBeInTheDocument();
      expect(screen.getByText('1,967만 원')).toBeInTheDocument();
      expect(screen.getByText('1.05억 원')).toBeInTheDocument();
      expect(screen.getByText('+8,553만 원')).toBeInTheDocument();
      expect(screen.getByText('지금 가치로 약 8,218만 원')).toBeInTheDocument();
      expect(screen.getByText('6.61억 원')).toBeInTheDocument();
      expect(screen.getByText('7,612만 원')).toBeInTheDocument();
      expect(chartProps).toHaveBeenLastCalledWith(expect.objectContaining({ showContribution: true }));
    });

    it('월 적립액이 0이면 그냥 두면 열만 보인다', () => {
      render(<FutureProjection account={makeAccount({ monthly_contribution: 0 })} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.queryByText('매달 넣으면')).not.toBeInTheDocument();
      expect(screen.queryByText('차이')).not.toBeInTheDocument();
      expect(screen.getByRole('columnheader', { name: '그냥 두면' })).toBeInTheDocument();
      expect(screen.getByText('7,612만 원')).toBeInTheDocument();
      expect(screen.getAllByText(/지금 가치로 약/)).toHaveLength(3);
      expect(chartProps).toHaveBeenLastCalledWith(expect.objectContaining({ showContribution: false }));
    });

    it('기간 경고는 10년 미만일 때만 note로 보인다', () => {
      ready(okResult({ years: 6.3 }));
      const { unmount } = render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText(SHORT)).toHaveAttribute('role', 'note');
      unmount();
      ready(okResult({ years: 10 }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.queryByText(SHORT)).not.toBeInTheDocument();
    });

    it('높은 수익률 경고는 15% 초과일 때만 note로 보인다', () => {
      ready(okResult({ annual_return: 0.151 }));
      const { unmount } = render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText(HIGH)).toHaveAttribute('role', 'note');
      unmount();
      ready(okResult({ annual_return: 0.15 }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.queryByText(HIGH)).not.toBeInTheDocument();
    });

    it('음수 수익률도 금액과 함께 보인다', () => {
      ready(okResult({ annual_return: -0.032 }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText(/-3\.2%/)).toBeInTheDocument();
      expect(screen.getByText('10년 뒤')).toBeInTheDocument();
    });

    it('보충 안내와 면책 문구', () => {
      ready(okResult({ substitutions: [{ code: '360750', proxy_code: 'SPY', before_month: '2020-09' }] }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('TIGER 미국S&P500의 2020년 9월 이전은 SPY로 보충했습니다')).toBeInTheDocument();
      expect(screen.getByText('과거 수익률은 미래 수익을 보장하지 않습니다')).toBeInTheDocument();
    });

    it('월 적립액을 바꾸면 콜백이 불리고 수익률 조회 입력은 그대로다', () => {
      const onUpdate = vi.fn();
      const account = makeAccount();
      const { rerender } = render(<FutureProjection account={account} onUpdateMonthlyContribution={onUpdate} />);
      const firstArg = mockUsePortfolioReturn.mock.calls[0][0];
      fireEvent.change(screen.getByLabelText('월 적립액'), { target: { value: '300000' } });
      expect(onUpdate).toHaveBeenCalledWith(1, '300000');
      rerender(<FutureProjection account={{ ...account, monthly_contribution: 300_000 }} onUpdateMonthlyContribution={onUpdate} />);
      expect(mockUsePortfolioReturn.mock.calls.at(-1)![0]).toBe(firstArg);
      expect(firstArg).toBe(account.assets);
    });
  });

  describe('계산 기간과 종목 이름', () => {
    it('아랫줄 첫 줄에 계산 기간을 앞자리 0 없이 보이고, 보충 안내보다 앞에 둔다', () => {
      ready(okResult({
        period_start: '2005-01', period_end: '2025-11',
        substitutions: [{ code: '360750', proxy_code: 'SPY', before_month: '2020-09' }],
      }));
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      const period = screen.getByText('계산 기간: 2005년 1월 ~ 2025년 11월');
      const substitution = screen.getByText('TIGER 미국S&P500의 2020년 9월 이전은 SPY로 보충했습니다');
      expect(period.compareDocumentPosition(substitution) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      expect(screen.getByText(/최근 20\.1년 기준/)).toBeInTheDocument();
    });

    it('계좌의 종목코드에 공백·소문자가 있어도 서버 코드로 이름을 찾는다', () => {
      const spy = { ...asset, id: 2, name: 'SPDR S&P500', code: ' spy ' };
      ready(okResult({ status: 'price_not_found', annual_return: null, years: null, missing_codes: ['SPY'] }));
      const { unmount } = render(
        <FutureProjection account={makeAccount({ assets: [spy] })} onUpdateMonthlyContribution={vi.fn()} />,
      );
      expect(screen.getByText('SPDR S&P500의 과거 시세를 찾지 못해 전망을 계산할 수 없습니다')).toBeInTheDocument();
      unmount();
      ready(okResult({ substitutions: [{ code: '360750', proxy_code: 'SPY', before_month: '2020-09' }] }));
      render(
        <FutureProjection account={makeAccount({ assets: [{ ...asset, code: '360750 ' }] })} onUpdateMonthlyContribution={vi.fn()} />,
      );
      expect(screen.getByText('TIGER 미국S&P500의 2020년 9월 이전은 SPY로 보충했습니다')).toBeInTheDocument();
    });

    it('종목코드가 없는 자산이 섞여 있어도 이름을 찾는다', () => {
      const noCode = { ...asset, id: 3, name: '현금성', code: undefined };
      ready(okResult({ status: 'price_not_found', annual_return: null, years: null, missing_codes: ['360750'] }));
      render(
        <FutureProjection account={makeAccount({ assets: [noCode, asset] })} onUpdateMonthlyContribution={vi.fn()} />,
      );
      expect(screen.getByText('TIGER 미국S&P500의 과거 시세를 찾지 못해 전망을 계산할 수 없습니다')).toBeInTheDocument();
    });
  });

  describe('접근성', () => {
    it.each([
      ['계산 중', () => mockUsePortfolioReturn.mockReturnValue({ phase: 'loading', result: null, retry: vi.fn() }), '전망을 계산하는 중…'],
      ['목표 비중 없음', () => ready(okResult({ status: 'no_target_weight', annual_return: null, years: null })), '목표 비중을 입력하면 전망이 표시됩니다'],
      ['시세 없음', () => ready(okResult({ status: 'price_not_found', annual_return: null, years: null, missing_codes: ['999999'] })), '999999의 과거 시세를 찾지 못해 전망을 계산할 수 없습니다'],
      ['기간 부족', () => ready(okResult({ status: 'insufficient_history', annual_return: null, years: null })), '과거 데이터가 부족해 전망을 계산할 수 없습니다'],
    ])('%s 안내는 status 영역에 있다', (_, arrange, text) => {
      arrange();
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByRole('status')).toHaveTextContent(text);
    });

    it('자산이 없을 때의 안내도 status 영역에 있다', () => {
      render(<FutureProjection account={makeAccount({ assets: [] })} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByRole('status')).toHaveTextContent('자산을 추가하면 전망이 표시됩니다');
    });

    it('오류 안내는 alert 영역에 있다', () => {
      mockUsePortfolioReturn.mockReturnValue({ phase: 'error', result: null, retry: vi.fn() });
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByRole('alert')).toHaveTextContent('전망을 계산하지 못했습니다');
    });

    it('행 이름 열의 머리칸에 화면 낭독기용 "기간"이 있다', () => {
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      const first = screen.getAllByRole('columnheader')[0];
      expect(first).toHaveTextContent('기간');
      expect(screen.getByText('기간')).toHaveClass('sr-only');
    });

    it('범례 기호는 낭독하지 않고 낱말은 읽힌다', () => {
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByText('━')).toHaveAttribute('aria-hidden', 'true');
      expect(screen.getByText('┄')).toHaveAttribute('aria-hidden', 'true');
      expect(screen.getByText('━').parentElement).toHaveTextContent('매달 넣으면');
      expect(screen.getByText('┄').parentElement).toHaveTextContent('그냥 두면');
    });

    it('표 칸은 값 중간에서 줄바꿈하지 않고, 표만 가로로 스크롤된다', () => {
      render(<FutureProjection account={makeAccount()} onUpdateMonthlyContribution={vi.fn()} />);
      expect(screen.getByRole('rowheader', { name: '10년 뒤' })).toHaveClass('whitespace-nowrap');
      expect(screen.getByText('1,967만 원').closest('td')).toHaveClass('whitespace-nowrap');
      expect(screen.getByText('1.05억 원').closest('td')).toHaveClass('whitespace-nowrap');
      expect(screen.getByText('+8,553만 원').closest('td')).toHaveClass('whitespace-nowrap');
      expect(screen.getByRole('table').parentElement).toHaveClass('overflow-x-auto');
    });
  });
});
