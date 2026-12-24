export class ApiClientError extends Error {
  status: number;
  data: any;

  constructor(message: string, status: number, data?: any) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.data = data;
  }
}

function getCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp('(^|;\\s*)(' + name + ')=([^;]*)'));
  return match ? decodeURIComponent(match[3]) : null;
}

export const BASE_URL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.PROD ? '/api/v1' : 'http://localhost:8000/api/v1');

export function getApiUrl(endpoint: string): string {
  return `${BASE_URL}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;
}

export function getApiErrorStatus(err: unknown): number | undefined {
  if (!err || typeof err !== 'object') return undefined;
  const e = err as { status?: number; response?: { status?: number } };
  return e.status ?? e.response?.status;
}

export function getApiErrorData<T = Record<string, any>>(err: unknown): T | undefined {
  if (!err || typeof err !== 'object') return undefined;
  const e = err as { data?: T; response?: { data?: T } };
  return e.data ?? e.response?.data;
}

let cachedCsrfToken: string | null = null;
let csrfInFlightPromise: Promise<string | null> | null = null;

export function resetCsrfCache(): void {
  cachedCsrfToken = null;
  csrfInFlightPromise = null;
}

async function fetchCsrfTokenOnce(): Promise<string | null> {
  if (!csrfInFlightPromise) {
    csrfInFlightPromise = (async () => {
      try {
        const res = await fetch(`${BASE_URL}/auth/csrf/`, {
          credentials: 'include',
        });
        if (res.ok) {
          const json = await res.json();
          const token = json.csrfToken || getCookie('csrftoken') || null;
          cachedCsrfToken = token;
          return token;
        }
      } catch {
        // Ignore network errors here; fallback to empty token
      } finally {
        csrfInFlightPromise = null;
      }
      return null;
    })();
  }
  return csrfInFlightPromise;
}

async function ensureCsrfToken(forceRefresh = false): Promise<string | null> {
  if (forceRefresh) {
    cachedCsrfToken = null;
    return fetchCsrfTokenOnce();
  }
  const cookieToken = getCookie('csrftoken');
  if (cookieToken) {
    cachedCsrfToken = cookieToken;
    return cookieToken;
  }
  if (cachedCsrfToken) {
    return cachedCsrfToken;
  }
  return fetchCsrfTokenOnce();
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {},
  _csrfRetried = false
): Promise<T> {
  const url = `${BASE_URL}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;

  const headers = new Headers(options.headers || {});
  if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }

  const method = (options.method || 'GET').toUpperCase();
  const isUnsafe = ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method);
  if (isUnsafe) {
    const csrfToken = await ensureCsrfToken(_csrfRetried);
    if (csrfToken) {
      headers.set('X-CSRFToken', csrfToken);
    }
  }

  const response = await fetch(url, {
    ...options,
    headers,
    credentials: 'include',
  });

  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const data = isJson ? await response.json() : await response.text();

  if (
    response.status === 403 &&
    isUnsafe &&
    !_csrfRetried &&
    typeof data === 'object' &&
    data !== null &&
    typeof (data as { detail?: unknown }).detail === 'string' &&
    (data as { detail: string }).detail.toLowerCase().includes('csrf')
  ) {
    return request<T>(endpoint, options, true);
  }

  if (!response.ok) {
    let errorMessage = `Server error (${response.status})`;
    if (data && typeof data === 'object') {
      if (data.detail) {
        errorMessage = Array.isArray(data.detail) ? data.detail.join(' ') : String(data.detail);
      } else if (data.message) {
        errorMessage = String(data.message);
      } else if (data.error) {
        errorMessage = String(data.error);
      } else {
        const entries = Object.entries(data);
        if (entries.length > 0) {
          const [key, val] = entries[0];
          if (Array.isArray(val)) {
            errorMessage = `${key}: ${val.join(', ')}`;
          } else if (typeof val === 'object' && val !== null) {
            const subEntries = Object.entries(val);
            if (subEntries.length > 0) {
              const [subKey, subVal] = subEntries[0];
              errorMessage = `${key}.${subKey}: ${Array.isArray(subVal) ? subVal.join(', ') : subVal}`;
            } else {
              errorMessage = `${key}: Invalid value`;
            }
          } else {
            errorMessage = `${key}: ${val}`;
          }
        }
      }
    } else if (typeof data === 'string' && data.trim()) {
      if (data.includes('<html') || data.includes('<!DOCTYPE')) {
        errorMessage = `Internal Server Error (${response.status}). Check backend server logs.`;
      } else {
        errorMessage = data.slice(0, 300);
      }
    }
    throw new ApiClientError(errorMessage, response.status, data);
  }

  return data as T;
}

export const apiClient = {
  get: <T>(endpoint: string, options?: RequestInit) =>
    request<T>(endpoint, { ...options, method: 'GET' }),
  post: <T>(endpoint: string, body?: unknown, options?: RequestInit) =>
    request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: body ? JSON.stringify(body) : undefined,
    }),
  put: <T>(endpoint: string, body?: unknown, options?: RequestInit) =>
    request<T>(endpoint, {
      ...options,
      method: 'PUT',
      body: body ? JSON.stringify(body) : undefined,
    }),
  patch: <T>(endpoint: string, body?: unknown, options?: RequestInit) =>
    request<T>(endpoint, {
      ...options,
      method: 'PATCH',
      body: body ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(endpoint: string, options?: RequestInit) =>
    request<T>(endpoint, { ...options, method: 'DELETE' }),
};

