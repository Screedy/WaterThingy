// Thin fetch wrapper. `credentials: 'include'` ensures the httpOnly auth cookie
// rides along on every request (same-origin in prod via nginx, proxied in dev).

const BASE = '/api'

// Called on any 401 (session ended). Set in main.js, since the auth store imports this file.
let onUnauthorized = () => {}
export function setOnUnauthorized(fn) { onUnauthorized = fn }

async function request(path, { method = 'GET', body, form } = {}) {
  const opts = { method, credentials: 'include', headers: {} }

  // ponytail: active garden lives in localStorage (written by AppLayout's switcher).
  // Backend scopes/permission-checks every domain request by this header.
  const gardenId = localStorage.getItem('wt-garden')
  if (gardenId) opts.headers['X-Garden-Id'] = gardenId

  if (form) {
    // OAuth2 password flow (fastapi-users login) wants form-encoded data.
    opts.body = new URLSearchParams(form)
  } else if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json'
    opts.body = JSON.stringify(body)
  }

  const res = await fetch(BASE + path, opts)

  let data = null
  if (res.status !== 204 && res.headers.get('content-type')?.includes('json')) {
    data = await res.json()
  }

  if (!res.ok) {
    if (res.status === 401) onUnauthorized()
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail : 'Request failed'
    throw Object.assign(new Error(message), { status: res.status, detail })
  }

  return data
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: 'POST', body }),
  postForm: (path, form) => request(path, { method: 'POST', form }),
  patch: (path, body) => request(path, { method: 'PATCH', body }),
  del: (path) => request(path, { method: 'DELETE' }),
}
