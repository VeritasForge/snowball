import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { usePortfolioReturn } from '../../src/lib/hooks/usePortfolioReturn';
import type { PortfolioReturn } from '../../src/types';

const originalFetch = global.fetch;

const okResult = (annual: number): PortfolioReturn => ({
  status: 'ok',
  annual_return: annual,
  period_start: '2015-01',
  period_end: '2025-01',
  years: 10,
  substitutions: [],
  missing_codes: [],
});

const okResponse = (annual: number) => ({ ok: true, json: async () => okResult(annual) });

type Item = { code?: string; target_weight: number; current_price?: number; quantity?: number };
const assetsOf = (...items: Item[]) => items as never[];

describe('usePortfolioReturn', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    global.fetch = originalFetch;
  });

  it('자산 1개로 렌더 → 즉시 fetch, 본문 형태 확인, loading → ready', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.07));
    const { result } = renderHook(() =>
      usePortfolioReturn(assetsOf({ code: '005930', target_weight: 60 })),
    );

    expect(global.fetch).toHaveBeenCalledTimes(1);
    const [url, init] = vi.mocked(global.fetch).mock.calls[0];
    expect(url).toMatch(/\/finance\/portfolio-return$/);
    expect(init?.method).toBe('POST');
    expect(init?.headers).toEqual({ 'Content-Type': 'application/json' });
    expect(JSON.parse(init?.body as string)).toEqual({
      items: [{ code: '005930', weight: 60 }],
    });
    expect(result.current.phase).toBe('loading');
    expect(result.current.result).toBeNull();

    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(result.current.phase).toBe('ready');
    expect(result.current.result).toEqual(okResult(0.07));
  });

  it('코드가 없는 자산은 code null 로 보낸다', () => {
    global.fetch = vi.fn().mockReturnValue(new Promise(() => {}));
    renderHook(() => usePortfolioReturn(assetsOf({ target_weight: 10 })));
    const body = JSON.parse(vi.mocked(global.fetch).mock.calls[0][1]?.body as string);
    expect(body).toEqual({ items: [{ code: null, weight: 10 }] });
  });

  it('자산이 빈 배열 → fetch 0번, idle', async () => {
    global.fetch = vi.fn();
    const { result } = renderHook(() => usePortfolioReturn([]));
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(global.fetch).not.toHaveBeenCalled();
    expect(result.current.phase).toBe('idle');
    expect(result.current.result).toBeNull();
  });

  it('현재가·수량만 다른 새 배열로 다시 렌더 → 추가 fetch 없음', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.05));
    const { result, rerender } = renderHook(
      ({ assets }) => usePortfolioReturn(assets),
      { initialProps: { assets: assetsOf({ code: 'A', target_weight: 50, current_price: 100, quantity: 1 }) } },
    );
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    rerender({ assets: assetsOf({ code: 'A', target_weight: 50, current_price: 999, quantity: 7 }) });
    await act(async () => { await vi.advanceTimersByTimeAsync(2000); });

    expect(global.fetch).toHaveBeenCalledTimes(1);
    expect(result.current.phase).toBe('ready');
  });

  it('비중을 연달아 바꿈 → 500ms 전 추가 호출 0번, 뒤에 1번(마지막 값)', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.05));
    const { rerender } = renderHook(
      ({ w }) => usePortfolioReturn(assetsOf({ code: 'A', target_weight: w })),
      { initialProps: { w: 10 } },
    );
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(global.fetch).toHaveBeenCalledTimes(1);

    rerender({ w: 20 });
    await act(async () => { await vi.advanceTimersByTimeAsync(100); });
    rerender({ w: 30 });
    await act(async () => { await vi.advanceTimersByTimeAsync(100); });
    rerender({ w: 40 });
    await act(async () => { await vi.advanceTimersByTimeAsync(499); });
    expect(global.fetch).toHaveBeenCalledTimes(1);

    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(global.fetch).toHaveBeenCalledTimes(2);
    const body = JSON.parse(vi.mocked(global.fetch).mock.calls[1][1]?.body as string);
    expect(body).toEqual({ items: [{ code: 'A', weight: 40 }] });
  });

  it('첫 요청이 끝나기 전에 비중을 바꿈 → 첫 요청 취소, 나중 응답은 무시', async () => {
    let resolveFirst!: (v: unknown) => void;
    global.fetch = vi
      .fn()
      .mockImplementationOnce(() => new Promise((r) => { resolveFirst = r; }))
      .mockResolvedValueOnce(okResponse(0.2));
    const { result, rerender } = renderHook(
      ({ w }) => usePortfolioReturn(assetsOf({ code: 'A', target_weight: w })),
      { initialProps: { w: 10 } },
    );
    const firstSignal = vi.mocked(global.fetch).mock.calls[0][1]?.signal as AbortSignal;
    expect(firstSignal.aborted).toBe(false);

    rerender({ w: 20 });
    expect(firstSignal.aborted).toBe(true);
    await act(async () => { await vi.advanceTimersByTimeAsync(500); });
    expect(result.current.result).toEqual(okResult(0.2));

    await act(async () => {
      resolveFirst(okResponse(0.99));
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(result.current.result).toEqual(okResult(0.2));
    expect(result.current.phase).toBe('ready');
  });

  it('취소된 요청의 오류는 상태에 반영하지 않는다', async () => {
    let rejectFirst!: (e: unknown) => void;
    global.fetch = vi
      .fn()
      .mockImplementationOnce(() => new Promise((_, rej) => { rejectFirst = rej; }))
      .mockResolvedValueOnce(okResponse(0.2));
    const { result, rerender } = renderHook(
      ({ w }) => usePortfolioReturn(assetsOf({ code: 'A', target_weight: w })),
      { initialProps: { w: 10 } },
    );
    rerender({ w: 20 });
    await act(async () => { await vi.advanceTimersByTimeAsync(500); });
    await act(async () => {
      rejectFirst(new DOMException('aborted', 'AbortError'));
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(result.current.phase).toBe('ready');
  });

  it('응답 503 → error, retry() → 기다림 없이 fetch 한 번 더, 성공하면 ready', async () => {
    global.fetch = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, status: 503, json: async () => ({}) })
      .mockResolvedValueOnce(okResponse(0.08));
    const { result } = renderHook(() =>
      usePortfolioReturn(assetsOf({ code: 'A', target_weight: 100 })),
    );
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(result.current.phase).toBe('error');
    expect(result.current.result).toBeNull();

    act(() => { result.current.retry(); });
    expect(global.fetch).toHaveBeenCalledTimes(2);
    expect(result.current.phase).toBe('loading');
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(result.current.phase).toBe('ready');
    expect(result.current.result).toEqual(okResult(0.08));
  });

  it('fetch 가 네트워크 오류로 실패 → error', async () => {
    global.fetch = vi.fn().mockRejectedValue(new TypeError('network'));
    const { result } = renderHook(() =>
      usePortfolioReturn(assetsOf({ code: 'A', target_weight: 100 })),
    );
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(result.current.phase).toBe('error');
  });

  it('요청 중 언마운트 → 요청 취소, 경고 없음', async () => {
    const errorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    let rejectFirst!: (e: unknown) => void;
    global.fetch = vi.fn().mockImplementation(
      () => new Promise((_, rej) => { rejectFirst = rej; }),
    );
    const { unmount } = renderHook(() =>
      usePortfolioReturn(assetsOf({ code: 'A', target_weight: 100 })),
    );
    const signal = vi.mocked(global.fetch).mock.calls[0][1]?.signal as AbortSignal;
    unmount();
    expect(signal.aborted).toBe(true);
    await act(async () => {
      rejectFirst(new DOMException('aborted', 'AbortError'));
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(errorSpy).not.toHaveBeenCalled();
    errorSpy.mockRestore();
  });

  it('대기 중 언마운트 → 타이머가 정리되어 fetch 추가 없음', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.1));
    const { rerender, unmount } = renderHook(
      ({ w }) => usePortfolioReturn(assetsOf({ code: 'A', target_weight: w })),
      { initialProps: { w: 10 } },
    );
    rerender({ w: 20 });
    unmount();
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(global.fetch).toHaveBeenCalledTimes(1);
  });

  it('자산이 있다가 빈 배열이 됨 → idle, result null', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.1));
    const { result, rerender } = renderHook(
      ({ assets }) => usePortfolioReturn(assets),
      { initialProps: { assets: assetsOf({ code: 'A', target_weight: 100 }) } },
    );
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(result.current.phase).toBe('ready');

    rerender({ assets: [] });
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(result.current.phase).toBe('idle');
    expect(result.current.result).toBeNull();
    expect(global.fetch).toHaveBeenCalledTimes(1);
  });

  it('빈 배열 뒤 자산이 다시 생기면 기다림 없이 요청한다', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.1));
    const { rerender } = renderHook(
      ({ assets }) => usePortfolioReturn(assets),
      { initialProps: { assets: assetsOf({ code: 'A', target_weight: 100 }) } },
    );
    rerender({ assets: [] });
    rerender({ assets: assetsOf({ code: 'B', target_weight: 100 }) });
    expect(global.fetch).toHaveBeenCalledTimes(2);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
  });

  it('목표 비중이 0인 행은 본문과 요청 키에서 뺀다', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.05));
    const { rerender } = renderHook(
      ({ assets }) => usePortfolioReturn(assets),
      { initialProps: { assets: assetsOf({ code: 'A', target_weight: 60 }, { code: 'B', target_weight: 0 }) } },
    );
    const body = JSON.parse(vi.mocked(global.fetch).mock.calls[0][1]?.body as string);
    expect(body).toEqual({ items: [{ code: 'A', weight: 60 }] });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    rerender({ assets: assetsOf({ code: 'A', target_weight: 60 }, { code: 'C', target_weight: 0 }) });
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(global.fetch).toHaveBeenCalledTimes(1);
  });

  it('자산은 있는데 비중이 모두 0 → fetch 없이 no_target_weight 결과로 ready', async () => {
    global.fetch = vi.fn();
    const { result } = renderHook(() =>
      usePortfolioReturn(assetsOf({ code: 'A', target_weight: 0 }, { target_weight: 0 })),
    );
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(global.fetch).not.toHaveBeenCalled();
    expect(result.current.phase).toBe('ready');
    expect(result.current.result).toEqual({
      status: 'no_target_weight', annual_return: null, period_start: null, period_end: null,
      years: null, substitutions: [], missing_codes: [],
    });
  });

  it('비중을 모두 0으로 바꾸면 진행 중 요청을 취소하고 no_target_weight, 다시 넣으면 잠시 뒤 요청', async () => {
    global.fetch = vi.fn().mockReturnValueOnce(new Promise(() => {})).mockResolvedValue(okResponse(0.05));
    const { result, rerender } = renderHook(
      ({ w }) => usePortfolioReturn(assetsOf({ code: 'A', target_weight: w })),
      { initialProps: { w: 10 } },
    );
    const firstSignal = vi.mocked(global.fetch).mock.calls[0][1]?.signal as AbortSignal;
    rerender({ w: 0 });
    expect(firstSignal.aborted).toBe(true);
    expect(result.current.phase).toBe('ready');
    expect(result.current.result?.status).toBe('no_target_weight');

    rerender({ w: 5 });
    await act(async () => { await vi.advanceTimersByTimeAsync(499); });
    expect(global.fetch).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(global.fetch).toHaveBeenCalledTimes(2);
  });

  it('ready 뒤 비중을 바꾸면 500ms 기다리는 동안 result는 null, phase는 loading', async () => {
    global.fetch = vi.fn().mockResolvedValue(okResponse(0.05));
    const { result, rerender } = renderHook(
      ({ w }) => usePortfolioReturn(assetsOf({ code: 'A', target_weight: w })),
      { initialProps: { w: 10 } },
    );
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(result.current.phase).toBe('ready');

    rerender({ w: 20 });
    await act(async () => { await vi.advanceTimersByTimeAsync(250); });
    expect(result.current.phase).toBe('loading');
    expect(result.current.result).toBeNull();
    expect(global.fetch).toHaveBeenCalledTimes(1);
  });
});
