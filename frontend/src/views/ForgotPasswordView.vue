<script setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import LoginShell from '@/components/LoginShell.vue'

const { t } = useI18n()

const email = ref('')
const busy = ref(false)
const error = ref('')
const sent = ref(false) // shown regardless of whether the email exists — never leak that

async function submit() {
  if (!email.value) return
  busy.value = true
  error.value = ''
  try {
    await api.post('/auth/forgot-password', { email: email.value.trim() })
    sent.value = true
  } catch (err) {
    if (err.status === 429) error.value = t('login.errTooMany')
    else sent.value = true
    /* fastapi-users returns 202 even for an unknown email; a real failure here (network,
       5xx) still shows the same message below rather than leaking account existence. */
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <LoginShell :title="t('forgotPassword.title')" :subtitle="sent ? '' : t('forgotPassword.subtitle')">
    <template v-if="sent">
      <div class="login-success">{{ t('forgotPassword.sent') }}</div>
      <RouterLink class="login-btn" style="text-decoration: none" :to="{ name: 'login' }">
        {{ t('invite.signIn') }}
      </RouterLink>
    </template>
    <form v-else @submit.prevent="submit" novalidate>
      <div class="login-field">
        <label class="login-label" for="wt-fp-email">{{ t('login.email') }}</label>
        <div class="login-input-wrap">
          <input id="wt-fp-email" type="email" class="login-input" placeholder="you@example.com"
            v-model="email" autocomplete="email" spellcheck="false" />
        </div>
      </div>

      <div v-if="error" class="login-error">{{ error }}</div>

      <button type="submit" class="login-btn" :disabled="busy">
        {{ busy ? t('forgotPassword.sending') : t('forgotPassword.send') }}
      </button>

      <div class="login-row" style="justify-content: center; margin-top: 18px; margin-bottom: 0;">
        <RouterLink class="login-forgot" :to="{ name: 'login' }">{{ t('forgotPassword.backToSignIn') }}</RouterLink>
      </div>
    </form>
  </LoginShell>
</template>

<style scoped src="../components/LoginShell.css"></style>
