// A new server without accounts: /plants -> sign-in -> setup -> signed in.
import { expect, test, vi } from 'vitest'

let account = null
let signedIn = false
const reply = (status, body) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })

async function server(url, { body } = {}) {
  const path = String(url).replace('/api', '')
  if (path === '/instance') return reply(200, { server_name: 'test', version: '0', status: 'online', setup_needed: !account, stats: { water_today_liters: 0, active_zones: 0, avg_moisture_percent: null } })
  if (path === '/setup') { account = JSON.parse(body); return reply(204) }
  if (path === '/auth/login') { signedIn = true; return reply(204) }
  if (!signedIn) return reply(401, { detail: 'Unauthorized' })
  if (path === '/users/me') return reply(200, { id: 'u1', email: account.email, display_name: account.display_name, role: 'admin' })
  return reply(200, [])
}

function type(selector, value) {
  const el = document.querySelector(selector)
  el.value = value
  el.dispatchEvent(new Event('input'))
}

test('the first visitor of a new server creates the admin and is signed in', async () => {
  vi.stubGlobal('fetch', vi.fn(server))
  localStorage.setItem('wt-lang', 'en')
  document.body.innerHTML = '<div id="app"></div>'
  history.replaceState(null, '', '/plants')
  await import('@/main')
  await vi.waitFor(() => expect(location.pathname).toBe('/setup'))
  await vi.waitFor(() => expect(document.querySelector('#wt-su-email')).toBeTruthy())

  const submit = () => document.querySelector('form').dispatchEvent(new Event('submit', { cancelable: true }))
  type('#wt-su-display_name', 'Ann')
  type('#wt-su-email', 'ann@example.com')
  type('#wt-su-password', 'long-enough')
  type('#wt-su-confirm', 'different')
  submit()
  await vi.waitFor(() => expect(document.querySelector('.login-error')).toBeTruthy())
  expect(account).toBe(null)

  type('#wt-su-confirm', 'long-enough')
  submit()
  await vi.waitFor(() => expect(location.pathname).toBe('/'))
  expect(account).toMatchObject({ display_name: 'Ann', email: 'ann@example.com', password: 'long-enough' })
  await vi.waitFor(() => expect(document.body.textContent).toContain('No garden yet'))
})
