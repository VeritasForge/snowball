import { describe, test, expect, beforeEach, vi } from 'vitest';
import { renderHook, act, waitFor } from '@testing-library/react';
import { usePortfolioData } from '../../src/lib/hooks/usePortfolioData';
import { useAuthStore } from '../../src/lib/auth';
import { usePortfolioStore } from '../../src/lib/store';

const STORED = {
  state: {
    assets: [{ id: 1, name: 'SPY', code: 'SPY', category: '주식', targetWeight: 60, currentPrice: 100, avgPrice: 90, quantity: 10 }],
    cash: 5000,
    monthlyContribution: 300000,
    projectionIntervalYears: 2,
    projectionEndYears: 12,
  },
  version: 0,
};

describe('usePortfolioData - 게스트 저장 데이터 복원', () => {
  beforeEach(() => {
    localStorage.clear();
    useAuthStore.setState({ user: null, token: null, refreshToken: null, isAuthenticated: false });
    usePortfolioStore.getState().reset();
    localStorage.clear();
  });

  test('[Happy] 게스트: 저장된 자산·현금·월 적립액·전망 설정을 페이지를 열 때 다시 읽는다', async () => {
    // Given: 저장된 게스트 데이터, 메모리 저장소는 초기(빈) 상태
    localStorage.setItem('portfolio-storage', JSON.stringify(STORED));

    // When
    const { result } = renderHook(() => usePortfolioData());

    // Then
    await waitFor(() => expect(result.current.accounts[0]?.assets).toHaveLength(1));
    const account = result.current.accounts[0];
    expect(account.assets[0].name).toBe('SPY');
    expect(account.cash).toBe(5000);
    expect(account.monthly_contribution).toBe(300000);
    expect(account.projection_interval_years).toBe(2);
    expect(account.projection_end_years).toBe(12);
  });

  test('[Regression] 게스트: 다시 읽은 뒤 값을 바꿔도 저장돼 있던 자산이 지워지지 않는다', async () => {
    // Given
    localStorage.setItem('portfolio-storage', JSON.stringify(STORED));
    const { result } = renderHook(() => usePortfolioData());
    await waitFor(() => expect(result.current.accounts[0]?.assets).toHaveLength(1));

    // When
    await act(async () => { await result.current.updateProjectionRange(-1, { projection_interval_years: 5 }); });

    // Then
    const saved = JSON.parse(localStorage.getItem('portfolio-storage') as string);
    expect(saved.state.assets).toHaveLength(1);
    expect(saved.state.projectionIntervalYears).toBe(5);
  });

  test('[Boundary] 저장된 것이 없으면 빈 게스트 계좌와 기본 전망 설정(10, 30)을 보인다', async () => {
    // Given: 저장된 데이터 없음
    // When
    const { result } = renderHook(() => usePortfolioData());

    // Then
    await waitFor(() => expect(result.current.accounts).toHaveLength(1));
    const account = result.current.accounts[0];
    expect(account.assets).toHaveLength(0);
    expect(account.projection_interval_years).toBe(10);
    expect(account.projection_end_years).toBe(30);
  });

  test('[Regression] 로그인 상태에서 다시 읽은 게스트 데이터가 로그아웃 뒤 게스트 계좌에 다시 나타나지 않는다', async () => {
    // Given: 저장된 게스트 데이터 + 로그인 상태 (서버 계좌 목록은 비어 있음)
    const originalFetch = global.fetch;
    global.fetch = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => [] });
    localStorage.setItem('portfolio-storage', JSON.stringify(STORED));
    useAuthStore.setState({ isAuthenticated: true, token: 't', refreshToken: 'r', user: { id: '1', email: 'a@b.c' } });
    const { result } = renderHook(() => usePortfolioData());
    await waitFor(() => expect(usePortfolioStore.getState().assets).toHaveLength(1));

    // When
    act(() => { useAuthStore.getState().logout(); });

    // Then
    await waitFor(() => expect(result.current.accounts[0]?.id).toBe(-1));
    const account = result.current.accounts[0];
    expect(account.assets).toHaveLength(0);
    expect(account.cash).toBe(0);
    expect(account.projection_interval_years).toBe(10);
    expect(account.projection_end_years).toBe(30);
    global.fetch = originalFetch;
  });
});
