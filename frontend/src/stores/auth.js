import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/lib/api'

// Maps fastapi-users error codes to user-facing copy. Always generic for bad
// credentials so we never reveal whether an email exists.
function loginError(err) {
  if (err.status === 400 || err.status === 401) {
    return 'Invalid email or password.'
  }
  if (err.status === 429) {
    return 'Too many attempts. Please wait a minute and try again.'
  }
  return 'Something went wrong. Please try again.'
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const ready = ref(false) // true once the initial session check has resolved

  const isAuthenticated = computed(() => user.value !== null)

  // Restore session on app boot. The httpOnly cookie does the persisting;
  // this just asks the server who we are.
  async function fetchMe() {
    try {
      user.value = await api.get('/users/me')
    } catch {
      user.value = null
    } finally {
      ready.value = true
    }
  }

  async function login(email, password, remember = false) {
    try {
      await api.postForm('/auth/login', {
        username: email,
        password,
        remember: remember ? 'true' : 'false',
      })
    } catch (err) {
      throw new Error(loginError(err))
    }
    await fetchMe()
  }

  async function logout() {
    try {
      await api.post('/auth/logout')
    } finally {
      user.value = null
    }
  }

  return { user, ready, isAuthenticated, fetchMe, login, logout }
})
