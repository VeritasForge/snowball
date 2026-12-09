import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act, waitFor } from '@testing-library/react';
import { useAccounts } from '../../src/lib/hooks/useAccounts';
import { usePortfolioData } from '../../src/lib/hooks/usePortfolioData';
import { usePortfolioStore } from '../../src/lib/store';
import { useAuthStore } from '../../src/lib/auth';
import type { Account } from '../../src/types';

const originalFetch = global.fetch;

function makeAccount(id: number, name: string): Account {
  return {
    id, name, cash: 0, monthly_contribution: 0, projection_interval_years: 10, projection_end_years: 30, assets: [],
    total_asset_value: 0, total_invested_value: 0,
    total_pl_amount: 0, total_pl_rate: 0,
  };
}

describe('useAccounts.replaceAccount + lastMutationRef race guard (B3.1)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    useAuthStore.setState({ user: null, token: null, refreshToken: null, isAuthenticated: false });
    usePortfolioStore.getState().reset();
    global.fetch = originalFetch;
    useAuthStore.setState({
      isAuthenticated: true, token: 'valid-token', refreshToken: 'valid-refresh',
      user: { id: '1', email: 'test@example.com' },
    });
    localStorage.setItem('access_token', 'valid-token');
  });

  test('[Happy] replaceAccount swaps the matching account by id, leaves others', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true, status: 200,
      json: async () => [makeAccount(1, 'A'), makeAccount(2, 'B')],
    });
    const { result } = renderHook(() => useAccounts(false));
    await act(async () => { await result.current.fetchAccounts(); });
    expect(result.current.accounts).toHaveLength(2);

    const fresh: Account = { ...makeAccount(1, 'A-applied'), cash: 999 };
    act(() => { result.current.replaceAccount(fresh); });

    expect(result.current.accounts.find(a => a.id === 1)?.name).toBe('A-applied');
    expect(result.current.accounts.find(a => a.id === 1)?.cash).toBe(999);
    expect(result.current.accounts.find(a => a.id === 2)?.name).toBe('B');  // untouched
  });

  test('[Boundary] replaceAccount with an unknown id leaves the list unchanged', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true, status: 200,
      json: async () => [makeAccount(1, 'A')],
    });
    const { result } = renderHook(() => useAccounts(false));
    await act(async () => { await result.current.fetchAccounts(); });

    act(() => { result.current.replaceAccount(makeAccount(99, 'ghost')); });

    expect(result.current.accounts).toHaveLength(1);
    expect(result.current.accounts[0].name).toBe('A');
  });

  test('[Error] a fetch in-flight that resolves AFTER replaceAccount does not clobber it', async () => {
    // Initial load: account 1 = "A"
    global.fetch = vi.fn().mockResolvedValue({
      ok: true, status: 200,
      json: async () => [makeAccount(1, 'A')],
    });
    const { result } = renderHook(() => useAccounts(false));
    await act(async () => { await result.current.fetchAccounts(); });

    // Now stage a SLOW poll that returns the stale "A" snapshot, but only
    // resolves after we apply a mutation mid-flight.
    let resolveStale: (v: unknown) => void = () => {};
    const stalePromise = new Promise((r) => { resolveStale = r; });
    global.fetch = vi.fn().mockReturnValue(stalePromise);

    await act(async () => {
      const polling = result.current.fetchAccounts();        // in-flight (stale snapshot)
      result.current.replaceAccount({ ...makeAccount(1, 'A-applied'), cash: 777 });  // mutation wins
      resolveStale({ ok: true, status: 200, json: async () => [makeAccount(1, 'A')] });
      await polling;
    });

    // The stale poll must NOT overwrite the applied account.
    await waitFor(() => {
      expect(result.current.accounts.find(a => a.id === 1)?.name).toBe('A-applied');
      expect(result.current.accounts.find(a => a.id === 1)?.cash).toBe(777);
    });
  });
});

describe('월 적립액 변경 중 진행 중인 폴링 (T9)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    usePortfolioStore.getState().reset();
    useAuthStore.setState({
      isAuthenticated: true, token: 'valid-token', refreshToken: 'valid-refresh',
      user: { id: '1', email: 'test@example.com' },
    });
    localStorage.setItem('access_token', 'valid-token');
  });

  afterEach(() => {
    global.fetch = originalFetch;
  });

  test('markMutation은 렌더 사이에 같은 함수다', async () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => [] });
    const { result, rerender } = renderHook(() => useAccounts(false));
    const first = result.current.markMutation;
    expect(typeof first).toBe('function');
    rerender();
    expect(result.current.markMutation).toBe(first);
    await act(async () => { await result.current.fetchAccounts(); });
  });

  test('먼저 시작한 폴링이 월 적립액 변경 뒤에 끝나도 낙관적 값을 덮어쓰지 않는다', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true, status: 200, json: async () => [makeAccount(1, 'A')],
    });
    const { result } = renderHook(() => usePortfolioData());
    await waitFor(() => expect(result.current.accounts).toHaveLength(1));

    let resolveStale: (v: unknown) => void = () => {};
    global.fetch = vi.fn((url: string, init?: RequestInit) =>
      init?.method === 'PATCH'
        ? Promise.resolve({ ok: true, status: 200, json: async () => ({}) })
        : new Promise((r) => { resolveStale = r; }),
    ) as unknown as typeof fetch;

    await act(async () => {
      const polling = result.current.fetchAccounts();            // started before the update
      await result.current.updateMonthlyContribution(1, '300,000');
      resolveStale({ ok: true, status: 200, json: async () => [makeAccount(1, 'A')] });
      await polling;
    });

    await waitFor(() => expect(result.current.accounts[0].monthly_contribution).toBe(300000));
  });

  test('스토어에 토큰이 없으면 저장된 access_token으로 PATCH를 보낸다', async () => {
    useAuthStore.setState({ token: null });
    localStorage.setItem('access_token', 'stored-token');
    global.fetch = vi.fn().mockResolvedValue({
      ok: true, status: 200, json: async () => [makeAccount(1, 'A')],
    });
    const { result } = renderHook(() => usePortfolioData());
    await waitFor(() => expect(result.current.accounts).toHaveLength(1));
    await act(async () => { await result.current.updateMonthlyContribution(1, 100); });
    expect(global.fetch).toHaveBeenLastCalledWith(
      expect.stringContaining('/accounts/1'),
      expect.objectContaining({ headers: expect.objectContaining({ Authorization: 'Bearer stored-token' }) }),
    );
  });
});
