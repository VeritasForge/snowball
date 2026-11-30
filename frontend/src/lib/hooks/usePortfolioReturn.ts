import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Asset, PortfolioReturn } from '../../types';

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000/api/v1';
const DEBOUNCE_MS = 500;

export type ReturnPhase = 'idle' | 'loading' | 'ready' | 'error';

interface RequestItem {
  code: string | null;
  weight: number;
}

// Built locally: with no weighted row there is nothing to ask the server.
const NO_TARGET_WEIGHT: PortfolioReturn = {
  status: 'no_target_weight', annual_return: null, period_start: null, period_end: null,
  years: null, substitutions: [], missing_codes: [],
};

interface Settled {
  requestKey: string;
  phase: 'ready' | 'error';
  result: PortfolioReturn | null;
}

export function usePortfolioReturn(
  assets: Pick<Asset, 'code' | 'target_weight'>[],
): { phase: ReturnPhase; result: PortfolioReturn | null; retry: () => void } {
  // Only codes and target weights of weighted rows decide whether to re-request;
  // prices and quantities change every refresh and must not produce a new key.
  const itemsKey = useMemo(
    () =>
      JSON.stringify(
        assets
          .filter((a) => a.target_weight > 0)
          .map((a): RequestItem => ({ code: a.code || null, weight: a.target_weight })),
      ),
    [assets],
  );
  const [attempt, setAttempt] = useState(0);
  const [settled, setSettled] = useState<Settled | null>(null);
  const lastSentKeyRef = useRef<string | null>(null);

  const requestKey = `${attempt}:${itemsKey}`;
  const hasAssets = assets.length > 0;
  const nothingToSend = itemsKey === '[]';

  useEffect(() => {
    if (nothingToSend) {
      // Only an emptied list makes the next request immediate; clearing every
      // weight keeps the pause so typing a new weight is sent once.
      if (!hasAssets) lastSentKeyRef.current = null;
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
  }, [itemsKey, requestKey, nothingToSend, hasAssets]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  if (!hasAssets) return { phase: 'idle', result: null, retry };
  if (nothingToSend) return { phase: 'ready', result: NO_TARGET_WEIGHT, retry };
  if (settled?.requestKey !== requestKey) return { phase: 'loading', result: null, retry };
  return { phase: settled.phase, result: settled.result, retry };
}
