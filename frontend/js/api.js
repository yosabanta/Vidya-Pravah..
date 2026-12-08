/* VidyaPravah — FastAPI Fetch API Client Adapter
 * Handles JWT Bearer injection, error normalization, and 401 session expiration.
 */
(function (global) {
  'use strict';

  const TOKEN_KEY = 'vp_access_token';
  const DEFAULT_LOCAL_API = 'http://127.0.0.1:8000/api/v1';

  function resolveApiBase() {
    if (global.VP_API_BASE) return String(global.VP_API_BASE).replace(/\/+$/, '');
    try {
      const override = localStorage.getItem('vp_api_base');
      if (override) return override.replace(/\/+$/, '');
    } catch (e) { /* ignore storage errors */ }

    const loc = global.location;
    if (
      loc &&
      loc.protocol.startsWith('http') &&
      !['3000', '4173', '5173', '5500', '5501'].includes(String(loc.port || ''))
    ) {
      return `${loc.origin}/api/v1`;
    }
    return DEFAULT_LOCAL_API;
  }

  const API_BASE = resolveApiBase();

  class ApiError extends Error {
    constructor(message, status, code, payload) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
      this.code = code || 'API_ERROR';
      this.payload = payload || null;
    }
  }

  function getToken() {
    try {
      return localStorage.getItem(TOKEN_KEY) || '';
    } catch (e) {
      return '';
    }
  }

  function setToken(token) {
    try {
      if (!token) {
        localStorage.removeItem(TOKEN_KEY);
      } else {
        localStorage.setItem(TOKEN_KEY, token);
      }
    } catch (e) { /* ignore */ }
  }

  function clearSessionToken() {
    setToken('');
    try {
      localStorage.removeItem('vp_proto_session');
    } catch (e) { /* ignore */ }
  }

  async function request(method, path, body, options = {}) {
    const { auth = true, responseType = 'json' } = options;
    const headers = {};
    if (body !== undefined && body !== null) {
      headers['Content-Type'] = 'application/json';
    }
    const token = getToken();
    if (auth && token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    let response;
    try {
      response = await fetch(`${API_BASE}${path}`, {
        method,
        headers,
        body: body !== undefined && body !== null ? JSON.stringify(body) : undefined
      });
    } catch (networkErr) {
      throw new ApiError(
        `Cannot reach VidyaPravah backend at ${API_BASE}. Make sure FastAPI (uvicorn) is running.`,
        0,
        'NETWORK_ERROR',
        null
      );
    }

    if (response.status === 204) {
      return null;
    }

    if (responseType === 'text') {
      const text = await response.text();
      if (!response.ok) {
        throw new ApiError(text || `Request failed (${response.status})`, response.status, 'HTTP_ERROR');
      }
      return text;
    }

    let data = null;
    try {
      const rawText = await response.text();
      data = rawText ? JSON.parse(rawText) : null;
    } catch (parseErr) {
      data = null;
    }

    if (!response.ok) {
      const errObj = data && data.error ? data.error : null;
      const msg =
        (errObj && errObj.message) ||
        (data && typeof data.detail === 'string' && data.detail) ||
        (data && Array.isArray(data.detail) && data.detail.map(d => d.msg).join('; ')) ||
        `Request failed with status ${response.status}`;
      const code = (errObj && errObj.code) || 'HTTP_ERROR';

      if (response.status === 401 && auth && !path.startsWith('/auth/login')) {
        clearSessionToken();
        if (global.VP && global.VP.router && !global.location.pathname.endsWith('/login.html')) {
          global.VP.router.goTo('pages/auth/login.html');
        }
      }
      throw new ApiError(msg, response.status, code, data);
    }

    return data;
  }

  global.VP = global.VP || {};
  global.VP.api = {
    API_BASE,
    mode: 'FASTAPI_MONGODB_ATLAS',
    ApiError,
    getToken,
    setToken,
    clearSessionToken,
    request,
    get: (path, opts) => request('GET', path, null, opts),
    post: (path, body, opts) => request('POST', path, body, opts),
    put: (path, body, opts) => request('PUT', path, body, opts),
    patch: (path, body, opts) => request('PATCH', path, body, opts),
    del: (path, opts) => request('DELETE', path, null, opts),
    downloadText: (path) => request('GET', path, null, { responseType: 'text' })
  };
})(window);
