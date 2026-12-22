// Boots the real app (router, stores, API client) against a fake server.
import { beforeAll, expect, test, vi } from 'vitest'

let signedIn = false
let gardens = []
const garden = { id: 'g1', name: 'Balcony', my_role: 'owner', timezone: '' }

const reply = (status, body) =>
  new Response(body === undefined ? null : JSON.stringify(body), {
    status, headers: { 'content-type': 'application/json' },
  })

async function server(url, { method = 'GET' } = {}) {
  const path = String(url).replace('/api', '')
  if (path === '/instance') return reply(200, { server_name: 'test', version: '0', stats: { water_today_liters: 0, active_zones: 0, avg_moisture_percent: null } })
  if (path === '/auth/login') { signedIn = true; return reply(204) }
  if (!signedIn) return reply(401, { detail: 'Unauthorized' })
  if (path === '/users/me') return reply(200, { id: 'u1', email: 'a@example.com', display_name: 'Ann', role: 'user' })
  if (path === '/gardens' && method === 'POST') { gardens = [garden]; return reply(201, garden) }
  if (path === '/gardens') return reply(200, gardens)
  if (path === '/plants/p1') return reply(404, { detail: 'Not found' })
  return reply(200, [])
}

const path = () => location.pathname + location.search
const button = (text) => [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === text)
function type(selector, value) {
  const el = document.querySelector(selector)
  el.value = value
  el.dispatchEvent(new Event('input'))
}
async function signIn() {
  await vi.waitFor(() => expect(document.querySelector('#wt-email')).toBeTruthy())
  type('#wt-email', 'a@example.com')
  type('#wt-pw', 'password')
  document.querySelector('form').dispatchEvent(new Event('submit', { cancelable: true }))
}

beforeAll(async () => {
  vi.stubGlobal('fetch', vi.fn(server))
  localStorage.setItem('wt-lang', 'en')
  document.body.innerHTML = '<div id="app"></div>'
  history.replaceState(null, '', '/plants?open=p1')
  await import('@/main')
})

test('a signed-out visitor signs in and returns to the page they opened', async () => {
  await vi.waitFor(() => expect(path()).toBe('/login?redirect=/plants?open=p1'))
  await signIn()
  await vi.waitFor(() => expect(path()).toBe('/plants?open=p1'))
})

test('a user without a garden can create one', async () => {
  await vi.waitFor(() => expect(document.body.textContent).toContain('No garden yet'))
  expect(fetch.mock.calls.some(([url]) => url === '/api/plants')).toBe(false)

  button('Create garden').click()
  await vi.waitFor(() => expect(document.querySelector('.ng-modal')).toBeTruthy())
  type('.ng-modal input', 'Balcony')
  await vi.waitFor(() => expect(document.querySelector('.ng-modal .primary').disabled).toBe(false))
  document.querySelector('.ng-modal .primary').click()

  await vi.waitFor(() => expect(button('Add plant')).toBeTruthy())
  expect(document.body.textContent).not.toContain('No garden yet')
})

test('an ended session leads to sign-in and back', async () => {
  signedIn = false
  const { api } = await import('@/lib/api')
  await expect(api.get('/plants')).rejects.toMatchObject({ status: 401 })
  await vi.waitFor(() => expect(path()).toMatch(/^\/login\?redirect=\/plants/))
  await signIn()
  await vi.waitFor(() => expect(location.pathname).toBe('/plants'))
})
