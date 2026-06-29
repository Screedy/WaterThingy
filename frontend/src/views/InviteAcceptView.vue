<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { apiMessage } from '@/lib/errors'
import BrandMark from '@/components/BrandMark.vue'

const route = useRoute()
const router = useRouter()
const { t } = useI18n()

const token = route.params.token
const loading = ref(true)
const invite = ref(null)       // { email, garden_name, role }
const loadError = ref('')      // i18n key when the invite can't be used
const form = ref({ display_name: '', password: '', confirm: '' })
const busy = ref(false)

onMounted(async () => {
  try {
    invite.value = await api.get(`/invites/${token}`)
  } catch (e) {
    loadError.value = e.status === 410 ? 'invite.expired' : 'invite.invalid'
  } finally {
    loading.value = false
  }
})

async function accept() {
  if (form.value.password.length < 8) return toast(t('invite.pwTooShort'))
  if (form.value.password !== form.value.confirm) return toast(t('invite.pwMismatch'))
  busy.value = true
  try {
    await api.post(`/invites/${token}/accept`, {
      display_name: form.value.display_name.trim(),
      password: form.value.password,
    })
    toast(t('invite.accepted'), { type: 'success' })
    router.replace({ name: 'login' })
  } catch (e) {
    toast(apiMessage(e, { 400: 'invite.pwTooShort', 404: 'invite.invalid', 410: 'invite.expired' }, 'invite.error'))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="iv-root">
    <div class="iv-card">
      <span class="iv-mark"><BrandMark :size="26" /></span>

      <template v-if="loading">
        <div class="iv-loading">{{ t('common.loading') }}</div>
      </template>

      <template v-else-if="loadError">
        <div class="iv-title">{{ t(loadError) }}</div>
        <button type="button" class="wt-btn primary iv-btn" @click="router.replace({ name: 'login' })">{{ t('invite.signIn') }}</button>
      </template>

      <template v-else>
        <div class="iv-title">{{ t('invite.title') }}</div>
        <div class="iv-sub">{{ t('invite.sub') }}</div>

        <label class="iv-label">{{ t('usersAccess.emailLabel') }}</label>
        <input class="iv-input" :value="invite.email" disabled />

        <label class="iv-label">{{ t('invite.displayName') }}</label>
        <input v-model="form.display_name" class="iv-input" autocomplete="name" />

        <label class="iv-label">{{ t('invite.password') }}</label>
        <input v-model="form.password" class="iv-input" type="password" autocomplete="new-password" />

        <label class="iv-label">{{ t('invite.confirmPassword') }}</label>
        <input v-model="form.confirm" class="iv-input" type="password" autocomplete="new-password" @keyup.enter="accept" />

        <button type="button" class="wt-btn primary iv-btn" :disabled="busy" @click="accept">
          {{ busy ? t('invite.accepting') : t('invite.accept') }}
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped>
/* Standalone public page (outside .wt-app), so colors are explicit like the login page. */
.iv-root { min-height: 100vh; display: grid; place-items: center; padding: 24px;
  background: radial-gradient(1000px 600px at 80% -10%, #f3f8ec 0%, #e9efe3 55%);
  font-family: "Hanken Grotesk", ui-sans-serif, system-ui, sans-serif; }
.iv-card { width: min(400px, 100%); background: #fff; border: 1px solid #e2e9d8; border-radius: 20px;
  box-shadow: 0 8px 24px rgba(34,52,33,.10), 0 30px 60px rgba(34,52,33,.12); padding: 28px; }
.iv-mark { width: 44px; height: 44px; border-radius: 13px; display: grid; place-items: center; margin-bottom: 16px;
  background: linear-gradient(150deg, #10b981, #047857); }
.iv-title { font-size: 21px; font-weight: 800; letter-spacing: -.4px; color: #16231a; }
.iv-sub { font-size: 13.5px; font-weight: 500; color: #566557; margin-top: 6px; }
.iv-loading { font-size: 14px; font-weight: 600; color: #8a9889; padding: 20px 0; }
.iv-label { display: block; font-size: 10.5px; font-weight: 700; letter-spacing: .6px; text-transform: uppercase; color: #8a9889; margin: 16px 0 6px; }
.iv-input { width: 100%; padding: 10px 13px; border-radius: 10px; border: 1px solid #d8e3cc; background: #f4f8ef;
  font-family: inherit; font-size: 13.5px; font-weight: 600; color: #16231a; outline: none; box-sizing: border-box; }
.iv-input:focus { border-color: #10b981; background: #fff; }
.iv-input:disabled { opacity: .7; }
.iv-btn { width: 100%; margin-top: 22px; justify-content: center; }
</style>
