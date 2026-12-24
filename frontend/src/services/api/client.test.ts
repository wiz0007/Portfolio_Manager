import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { apiClient, resetCsrfCache } from './client';

describe('apiClient CSRF lifecycle & deduplication', () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    resetCsrfCache();
    Object.defineProperty(document, 'cookie', {
      writable: true,
      value: '',
    });
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it('deduplicates concurrent CSRF token fetches across parallel writes', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.includes('/auth/csrf/')) {
        return new Response(JSON.stringify({ csrfToken: 'deduped-csrf-1' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    });
    vi.stubGlobal('fetch', fetchMock);

    await Promise.all([
      apiClient.post('/portfolios/', { name: 'P1' }),
      apiClient.post('/portfolios/', { name: 'P2' }),
    ]);

    const csrfCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes('/auth/csrf/'));
    expect(csrfCalls).toHaveLength(1);

    const postCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes('/portfolios/'));
    expect(postCalls).toHaveLength(2);
    for (const [, init] of postCalls) {
      const headers = new Headers((init as RequestInit).headers);
      expect(headers.get('X-CSRFToken')).toBe('deduped-csrf-1');
    }

    // Subsequent write reuses cached memory token without hitting /auth/csrf/ again
    await apiClient.post('/portfolios/', { name: 'P3' });
    const csrfCallsAfter = fetchMock.mock.calls.filter(([url]) =>
      String(url).includes('/auth/csrf/')
    );
    expect(csrfCallsAfter).toHaveLength(1);

    // Explicitly resetting CSRF cache forces a fresh fetch on the next write
    resetCsrfCache();
    await apiClient.post('/portfolios/', { name: 'P4' });
    const csrfCallsReset = fetchMock.mock.calls.filter(([url]) =>
      String(url).includes('/auth/csrf/')
    );
    expect(csrfCallsReset).toHaveLength(2);
  });

  it('refreshes CSRF token and retries once on a 403 CSRF failure', async () => {
    let csrfSequence = 0;
    let writeAttempt = 0;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.includes('/auth/csrf/')) {
        csrfSequence += 1;
        return new Response(JSON.stringify({ csrfToken: `csrf-token-${csrfSequence}` }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }

      writeAttempt += 1;
      if (writeAttempt === 1) {
        return new Response(JSON.stringify({ detail: 'CSRF failed: CSRF token missing or incorrect.' }), {
          status: 403,
          headers: { 'Content-Type': 'application/json' },
        });
      }

      return new Response(JSON.stringify({ saved: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    });
    vi.stubGlobal('fetch', fetchMock);

    const res = await apiClient.post<{ saved: boolean }>('/watchlists/', { instrument_id: '1' });
    expect(res).toEqual({ saved: true });

    const csrfCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes('/auth/csrf/'));
    expect(csrfCalls).toHaveLength(2);

    const writeCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes('/watchlists/'));
    expect(writeCalls).toHaveLength(2);
    expect(new Headers((writeCalls[1][1] as RequestInit).headers).get('X-CSRFToken')).toBe(
      'csrf-token-2'
    );
  });

  it('defaults production builds to relative /api/v1 without localhost fallback', async () => {
    vi.resetModules();
    vi.stubEnv('VITE_API_URL', '');
    vi.stubEnv('PROD', true);

    const fetchMock = vi.fn(async (_input: RequestInfo | URL) => {
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    });
    vi.stubGlobal('fetch', fetchMock);

    const { apiClient: prodClient } = await import('./client');
    await prodClient.get('/health/');

    const requestedUrl = String(fetchMock.mock.calls[0][0]);
    expect(requestedUrl).toBe('/api/v1/health/');
    expect(requestedUrl).not.toContain('localhost');
    vi.unstubAllEnvs();
  });
});
