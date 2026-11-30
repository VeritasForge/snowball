import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Asset, PortfolioReturn } from '../../types';

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000/api/v1';
const DEBOUNCE_MS = 500;

export type ReturnPhase = 'idle' | 'loading' | 'ready' | 'error';

interface RequestItem {
  code: string | null;
  weight: number;
}

interface Settled {
  requestKey: string;
  phase: 'ready' | 'error';
  result: PortfolioReturn | null;
}

export function usePortfolioReturn(
  assets: Pick<Asset, 'code' | 'target_weight'>[],
): { phase: ReturnPhase; result: PortfolioReturn | null; retry: () => void } {
  // Only codes and target weights decide whether to re-request; prices and
  // quantities change every refresh and must not produce a new key.
  const itemsKey = useMemo(
    () =>
      JSON.stringify(
        assets.map((a): RequestItem => ({ code: a.code || null, weight: a.target_weight })),
      ),
    [assets],
  );
  const [attempt, setAttempt] = useState(0);
  const [settled, setSettled] = useState<Settled | null>(null);
  const lastSentKeyRef = useRef<string | null>(null);

  const requestKey = `${attempt}:${itemsKey}`;
  const isEmpty = itemsKey === '[]';

  useEffect(() => {
    if (isEmpty) {
      lastSentKeyRef.current = null;
      return;
    }
    const controller = new AbortController();
    const send = async () => {
      try {
        const res = await fetch(`${API_URL}/finance/portfolio-return`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ items: JSON.parse(itemsKey) as RequestItem[] }),
          signal: controller.signal,
        });
        if (!res.ok) throw new Error(`portfolio-return failed: ${res.status}`);
        const data: PortfolioReturn = await res.json();
        if (controller.signal.aborted) return;
        setSettled({ requestKey, phase: 'ready', result: data });
      } catch {
        if (controller.signal.aborted) return;
        setSettled({ requestKey, phase: 'error', result: null });
      }
    };

    // First request and retry go out at once; a changed list waits for a pause.
    const changed = lastSentKeyRef.current !== null && lastSentKeyRef.current !== itemsKey;
    lastSentKeyRef.current = itemsKey;
    if (!changed) {
      void send();
      return () => controller.abort();
    }
    const timer = setTimeout(() => void send(), DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [itemsKey, requestKey, isEmpty]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  if (isEmpty) return { phase: 'idle', result: null, retry };
  if (settled?.requestKey !== requestKey) return { phase: 'loading', result: null, retry };
  return { phase: settled.phase, result: settled.result, retry };
}
