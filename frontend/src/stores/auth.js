import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { i18n } from '@/i18n'

// Maps fastapi-users error codes to user-facing copy. Always generic for bad
// credentials so we never reveal whether an email exists. Uses the global i18n
// instance since this runs outside a component.
function loginError(err) {
  const t = i18n.global.t
  if (err.status === 400 || err.status === 401) return t('login.errInvalid')
  if (err.status === 429) return t('login.errTooMany')
  return t('login.errGeneric')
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
    } catch (err) {
      // Only a 401 means "signed out"; anything else is the server failing, so say so.
      if (err.status === 401) user.value = null
      else toast(i18n.global.t('login.errServer'))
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
