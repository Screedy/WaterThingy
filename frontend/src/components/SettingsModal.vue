<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { apiMessage } from '@/lib/errors'
import { initials as toInitials } from '@/lib/format'
import { useAuthStore } from '@/stores/auth'
import { useGardenStore } from '@/stores/garden'
import { languages, setLocale } from '@/i18n'
import ConfirmDialog from './ConfirmDialog.vue'
import SelectInput from './SelectInput.vue'
import BrandMark from './BrandMark.vue'
import NewGardenModal from './NewGardenModal.vue'
import { useEscToClose } from '@/lib/useEscToClose'

const emit = defineEmits(['close', 'saved'])

const { t, locale } = useI18n()
const router = useRouter()
const auth = useAuthStore()
const gardenStore = useGardenStore()
const isAppAdmin = computed(() => auth.user?.role === 'admin')

// Every nested popup below (ConfirmDialogs, NewGardenModal) is its own component and
// handles its own Escape — skip closing Settings itself while one is open, or Escape
// would cascade-close both at once.
useEscToClose(() => {
  if (delTarget.value || gmRemoveTarget.value || transferTarget.value || showNewGarden.value ||
      dangerConfirm.value || umRemoveTarget.value || revokeTarget.value) return
  emit('close')
})

// [key, labelKey, icon-path(s)]. 'general' + 'gardens' implemented; rest are placeholders.
const sections = [
  ['general', 'settings.general', 'M21 4H14M10 4H3M21 12H12M8 12H3M21 20H16M12 20H3M14 2v4M8 10v4M16 18v4'],
  ['gardens', 'settings.navGardens', 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z'],
  ['profile', 'settings.navProfile', 'M20 21a8 8 0 0 0-16 0M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z'],
  ['notifications', 'settings.navNotifications', 'M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0'],
  ['users', 'settings.navUsers', 'M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8'],
  ['danger', 'settings.navDanger', 'M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01'],
]
// 'users' (app user management) is admin-only — hidden from the rail for everyone else.
const visibleSections = computed(() => sections.filter((s) => s[0] !== 'users' || auth.user?.role === 'admin'))
const section = ref('general')
const sectionLabel = computed(() => sections.find((s) => s[0] === section.value)?.[1] || 'settings.general')

const timezones = (() => {
  try { return Intl.supportedValuesOf('timeZone') } catch { return ['UTC'] }
})()

const form = ref({ server_name: '', garden_name: '', timezone: 'UTC', weather_location: '', language: locale.value })
const loading = ref(true)
const saving = ref(false)
// Mirrors the backend: the server name is for admins, garden fields for its owner (or an admin).
const canEditGarden = computed(() => isAppAdmin.value || gardenStore.activeGarden?.my_role === 'owner')

onMounted(async () => {
  try {
    const data = await api.get('/settings/general')
    form.value = {
      server_name: data.server_name || '',
      garden_name: data.garden_name || '',
      timezone: data.timezone || 'UTC',
      weather_location: data.weather_location || '',
      language: locale.value,
    }
  } catch { /* keep defaults */ } finally {
    loading.value = false
  }
})

async function save() {
  saving.value = true
  try {
    if (canEditGarden.value) await api.patch('/settings/general', {
      ...(isAppAdmin.value && { server_name: form.value.server_name || null }),
      garden_name: form.value.garden_name || null,
      timezone: form.value.timezone || null,
      weather_location: form.value.weather_location.trim() || null,
    })
    if (form.value.language !== locale.value) setLocale(form.value.language)
    emit('saved')
    toast(t('settings.saved'), { type: 'success' })
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'settings.saveError'))
  } finally {
    saving.value = false
  }
}

async function logout() {
  await auth.logout()
  router.replace({ name: 'login' })
}

// --- gardens management ---
const gardensList = ref([])
const gardensLoading = ref(false)
const delTarget = ref(null)
const memberDraft = ref({})      // garden_id -> { email, role }
const gmRemoveTarget = ref(null) // { g, m } pending member removal
const transferTarget = ref(null) // { g, m } pending ownership transfer
const showNewGarden = ref(false)

async function loadGardens() {
  gardensLoading.value = true
  try {
    const gs = await api.get('/gardens')
    gardensList.value = await Promise.all(gs.map(async (g) => ({ ...g, members: await api.get(`/gardens/${g.id}/members`) })))
  } catch { /* leave empty */ } finally {
    gardensLoading.value = false
  }
}
async function onGardenCreated(g) {
  showNewGarden.value = false
  toast(t('garden.created'), { type: 'success' })
  await loadGardens() // pulls the new garden + its members (creator as owner)
  emit('saved') // AppLayout refreshes its switcher too
}
onMounted(loadGardens)

function canManageGarden(g) {
  return auth.user?.role === 'admin' || g.members?.find((m) => m.user_id === auth.user?.id)?.role === 'owner'
}
function draftFor(id) {
  if (!memberDraft.value[id]) memberDraft.value[id] = { email: '', role: 'viewer' }
  return memberDraft.value[id]
}
async function addGardenMember(g) {
  const d = draftFor(g.id)
  const email = (d.email || '').trim()
  if (!email) return
  try {
    g.members.push(await api.post(`/gardens/${g.id}/members`, { email, role: d.role }))
    d.email = ''
  } catch (e) {
    toast(apiMessage(e, { 404: 'gardens.noAccount', 409: 'gardens.alreadyMember', 403: 'edit.errNoPermission' }, 'gardens.memberError'))
  }
}
async function setGardenMemberRole(g, m, role) {
  if (m.role === role) return
  try {
    await api.patch(`/gardens/${g.id}/members/${m.user_id}`, { role })
    m.role = role
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'gardens.memberError'))
  }
}
async function confirmTransfer() {
  const { g, m } = transferTarget.value
  transferTarget.value = null
  try {
    await api.patch(`/gardens/${g.id}/members/${m.user_id}`, { role: 'owner' })
    await loadGardens()
    emit('saved') // my own role changed — AppLayout refreshes the garden store
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'gardens.memberError'))
  }
}
async function confirmRemoveGardenMember() {
  const { g, m } = gmRemoveTarget.value
  gmRemoveTarget.value = null
  try {
    await api.del(`/gardens/${g.id}/members/${m.user_id}`)
    g.members = g.members.filter((x) => x.user_id !== m.user_id)
  } catch (e) {
    toast(apiMessage(e, { 400: 'gardens.lastMember', 403: 'edit.errNoPermission' }, 'gardens.memberError'))
  }
}

// --- profile (self). PATCH /users/me handles display_name / email / password. ---
const profile = ref({ display_name: '', email: '' })
const profileSaving = ref(false)
const initials = computed(() => toInitials(auth.user?.display_name || auth.user?.email))
const activeGardenName = computed(() => {
  const id = localStorage.getItem('wt-garden')
  return gardensList.value.find((g) => g.id === id)?.name || gardensList.value[0]?.name || ''
})

if (auth.user) profile.value = { display_name: auth.user.display_name || '', email: auth.user.email || '' }

async function saveProfile() {
  profileSaving.value = true
  try {
    // Only send email when it actually changed — the seeded `.local` admin address
    // fails EmailStr validation, so re-sending an unchanged value would 422.
    const body = { display_name: profile.value.display_name }
    if (profile.value.email !== auth.user?.email) body.email = profile.value.email
    await api.patch('/users/me', body)
    await auth.fetchMe()
    toast(t('settings.saved'), { type: 'success' })
  } catch (e) {
    toast(apiMessage(e, { 400: 'profile.emailTaken', 422: 'profile.emailInvalid' }, 'settings.saveError'))
  } finally {
    profileSaving.value = false
  }
}

const showPw = ref(false)
const pw = ref({ new: '', confirm: '' })
const pwSaving = ref(false)
async function changePassword() {
  if (pw.value.new.length < 8) return toast(t('profile.pwTooShort'))
  if (pw.value.new !== pw.value.confirm) return toast(t('profile.pwMismatch'))
  pwSaving.value = true
  try {
    await api.patch('/users/me', { password: pw.value.new })
    showPw.value = false
    pw.value = { new: '', confirm: '' }
    toast(t('profile.pwChanged'), { type: 'success' })
  } catch (e) {
    toast(apiMessage(e, { 422: 'profile.pwTooShort' }, 'profile.pwError'))
  } finally {
    pwSaving.value = false
  }
}

// --- danger zone ---
const dangerBusy = ref(false)
const dangerConfirm = ref(null) // { title, text, label, run }

async function runDanger() {
  dangerBusy.value = true
  try { await dangerConfirm.value.run() } finally { dangerBusy.value = false; dangerConfirm.value = null }
}
function askDeleteAccount() {
  dangerConfirm.value = {
    title: t('danger.deleteAccount'),
    text: t('danger.deleteAccountText'),
    label: t('danger.deleteAccount'),
    run: deleteAccount,
  }
}
async function deleteAccount() {
  try {
    await api.del('/auth/account')
    auth.user = null
    router.replace({ name: 'login' })
  } catch (e) {
    toast(apiMessage(e, { 400: 'usersMgmt.roleGuard', 409: 'danger.transferFirst' }, 'danger.accountError'))
  }
}

async function confirmDeleteGarden() {
  const g = delTarget.value
  delTarget.value = null
  try {
    await api.del(`/gardens/${g.id}`)
    gardensList.value = gardensList.value.filter((x) => x.id !== g.id)
    emit('saved') // AppLayout reloads gardens + active selection
    toast(t('gardens.deleted'), { type: 'success' })
  } catch (e) {
    toast(apiMessage(e, { 400: 'gardens.lastGarden', 403: 'edit.errNoPermission' }, 'gardens.deleteError'))
  }
}

function joinedAgo(iso) {
  if (!iso) return ''
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000)
  const rtf = new Intl.RelativeTimeFormat(locale.value, { numeric: 'auto' })
  if (mins < 1) return t('usersMgmt.now')
  if (mins < 60) return rtf.format(-mins, 'minute')
  if (mins < 1440) return rtf.format(-Math.round(mins / 60), 'hour')
  return rtf.format(-Math.round(mins / 1440), 'day')
}

// --- users management (app-level — admin only) ---
const appUsers = ref([])
const appInvites = ref([])
const umLoading = ref(false)
const umRemoveTarget = ref(null)
const revokeTarget = ref(null)
const inviteEmail = ref('')
const inviteRole = ref('user')
const inviteBusy = ref(false)
// Basic shape check (server validates too) — gates the button + submit.
const inviteEmailValid = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(inviteEmail.value.trim()))

async function loadUsersMgmt() {
  if (!isAppAdmin.value) return
  umLoading.value = true
  try {
    appUsers.value = await api.get('/admin/users')
    appInvites.value = await api.get('/invites')
  } catch { appUsers.value = []; appInvites.value = [] } finally {
    umLoading.value = false
  }
}

async function setAppRole(u, role) {
  if (u.role === role) return
  try {
    await api.patch(`/admin/users/${u.id}/role`, { role })
    u.role = role
  } catch (e) {
    toast(apiMessage(e, { 400: 'usersMgmt.roleGuard', 403: 'edit.errNoPermission' }, 'usersMgmt.roleError'))
  }
}
async function confirmRemoveUser() {
  const u = umRemoveTarget.value
  umRemoveTarget.value = null
  try {
    await api.del(`/admin/users/${u.id}`)
    appUsers.value = appUsers.value.filter((x) => x.id !== u.id)
  } catch (e) {
    toast(apiMessage(e, { 400: 'usersMgmt.roleGuard', 403: 'edit.errNoPermission' }, 'usersMgmt.roleError'))
  }
}
async function sendInvite() {
  if (!inviteEmailValid.value) return
  const email = inviteEmail.value.trim()
  inviteBusy.value = true
  try {
    const inv = await api.post('/invites', { email, role: inviteRole.value })
    // a new invite replaces an expired one for the same address
    appInvites.value = [inv, ...appInvites.value.filter((x) => x.email !== inv.email)]
    inviteEmail.value = ''
    inviteRole.value = 'user'
    toast(t('usersMgmt.inviteSent'), { type: 'success' })
  } catch (e) {
    // 502 = the email couldn't be sent, so no invite was created — show the real SMTP reason.
    if (e.status === 502) toast(e.detail, { timeout: 14000 })
    else toast(apiMessage(e, { 409: 'usersMgmt.inviteExists', 400: 'usersMgmt.inviteError', 403: 'edit.errNoPermission' }, 'usersMgmt.inviteError'))
  } finally {
    inviteBusy.value = false
  }
}

const smtpTesting = ref(false)
async function testSmtp() {
  smtpTesting.value = true
  try {
    // send to the address typed above if it's valid, else the admin's own email
    const body = inviteEmailValid.value ? { email: inviteEmail.value.trim() } : {}
    const res = await api.post('/admin/smtp-test', body)
    toast(res.detail, { type: res.ok ? 'success' : 'error', timeout: res.ok ? 6000 : 14000 })
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'usersMgmt.testError'))
  } finally {
    smtpTesting.value = false
  }
}
async function confirmRevokeInvite() {
  const inv = revokeTarget.value
  revokeTarget.value = null
  try {
    await api.del(`/invites/${inv.id}`)
    appInvites.value = appInvites.value.filter((x) => x.id !== inv.id)
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'usersMgmt.roleError'))
  }
}

onMounted(loadUsersMgmt)
</script>

<template>
  <div class="wt-modal-overlay" @click.self="$emit('close')">
    <div class="set-modal">
      <!-- Left rail -->
      <aside class="set-side">
        <div class="set-brand">
          <span class="set-brand-mark"><BrandMark :size="20" /></span>
          <span class="set-brand-name">{{ t('settings.title') }}</span>
        </div>

        <nav class="set-nav">
          <button v-for="[key, labelKey, icon] in visibleSections" :key="key" type="button"
            class="wt-settings-navitem" :class="{ 'is-active': section === key }" @click="section = key">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="icon" /></svg>
            {{ t(labelKey) }}
          </button>
        </nav>

        <div class="set-side-foot">
          <button type="button" class="wt-settings-signout" @click="logout">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 17l5-5-5-5M21 12H9M12 19H5V5h7" /></svg>
            {{ t('account.signOut') }}
          </button>
        </div>
      </aside>

      <!-- Right pane -->
      <div class="set-main">
        <div class="set-head">
          <div class="set-head-title">{{ t(sectionLabel) }}</div>
          <button type="button" class="wt-modal-x" :title="t('common.close')" @click="$emit('close')">×</button>
        </div>

        <div class="set-body">
          <template v-if="section === 'general'">
            <div class="wt-grid">
              <div class="set-field">
                <label class="set-label">{{ t('settings.serverName') }}</label>
                <input v-model="form.server_name" class="wt-input" :disabled="!isAppAdmin" />
                <div class="set-help">{{ t('settings.serverNameHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('settings.gardenName') }}</label>
                <input v-model="form.garden_name" class="wt-input" :disabled="!canEditGarden" />
                <div class="set-help">{{ t('settings.gardenNameHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('settings.timezone') }}</label>
                <SelectInput v-model="form.timezone" class="wt-input" :disabled="!canEditGarden">
                  <option v-for="tz in timezones" :key="tz" :value="tz">{{ tz }}</option>
                </SelectInput>
                <div class="set-help">{{ t('settings.timezoneHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('settings.weatherLocation') }}</label>
                <input v-model="form.weather_location" class="wt-input" :disabled="!canEditGarden" :placeholder="t('settings.weatherLocationPlaceholder')" />
                <div class="set-help">{{ t('settings.weatherLocationHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('account.language') }}</label>
                <SelectInput v-model="form.language" class="wt-input">
                  <option v-for="l in languages" :key="l.code" :value="l.code">{{ l.name }}</option>
                </SelectInput>
                <div class="set-help">{{ t('settings.languageHelp') }}</div>
              </div>
            </div>

            <button type="button" class="wt-btn primary set-save" :disabled="saving || loading" @click="save">
              {{ saving ? t('edit.saving') : t('settings.save') }}
            </button>
          </template>

          <template v-else-if="section === 'profile'">
            <div class="pf-card">
              <span class="pf-avatar">{{ initials }}</span>
              <div class="pf-id">
                <div class="pf-name">{{ auth.user?.display_name }}</div>
                <div class="pf-meta">
                  <span v-if="auth.user?.role" class="pf-badge">{{ t('profile.roles.' + auth.user.role) }}</span>
                  <span v-if="activeGardenName" class="pf-garden">{{ activeGardenName }}</span>
                </div>
              </div>
            </div>

            <div class="wt-grid">
              <div class="set-field">
                <label class="set-label">{{ t('profile.displayName') }}</label>
                <input v-model="profile.display_name" class="wt-input" />
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('profile.email') }}</label>
                <input v-model="profile.email" class="wt-input" type="email" />
              </div>
            </div>

            <div class="pf-pw">
              <svg class="pf-pw-ico" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></svg>
              <div class="pf-pw-info">
                <div class="pf-pw-title">{{ t('profile.password') }}</div>
                <div class="pf-pw-sub">{{ t('profile.passwordSub') }}</div>
              </div>
              <button type="button" class="wt-btn ghost" @click="showPw = !showPw">{{ t('profile.changePassword') }}</button>
            </div>

            <div v-if="showPw" class="pf-pwform">
              <div class="set-field">
                <label class="set-label">{{ t('profile.newPassword') }}</label>
                <input v-model="pw.new" class="wt-input" type="password" autocomplete="new-password" />
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('profile.confirmPassword') }}</label>
                <input v-model="pw.confirm" class="wt-input" type="password" autocomplete="new-password" @keyup.enter="changePassword" />
              </div>
              <div class="pf-pwform-actions">
                <button type="button" class="wt-btn ghost" @click="showPw = false">{{ t('common.cancel') }}</button>
                <button type="button" class="wt-btn primary" :disabled="pwSaving" @click="changePassword">{{ pwSaving ? t('edit.saving') : t('common.save') }}</button>
              </div>
            </div>

            <button type="button" class="wt-btn primary set-save" :disabled="profileSaving" @click="saveProfile">
              {{ profileSaving ? t('edit.saving') : t('settings.save') }}
            </button>
          </template>

          <template v-else-if="section === 'gardens'">
            <div class="gd-toolbar">
              <button type="button" class="wt-btn ghost" @click="showNewGarden = true">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
                {{ t('gardens.addGarden') }}
              </button>
            </div>

            <div v-if="gardensLoading" class="set-placeholder">{{ t('common.loading') }}</div>
            <div v-else class="gd-list">
              <div v-for="g in gardensList" :key="g.id" class="gd-card">
                <div class="gd-head">
                  <div class="gd-title">
                    <span class="gd-name">{{ g.name }}</span>
                    <span v-if="g.garden_type" class="gd-type">{{ t('garden.types.' + g.garden_type) }}</span>
                  </div>
                  <button v-if="canManageGarden(g)" type="button" class="gd-del" :disabled="gardensList.length <= 1"
                    :title="gardensList.length <= 1 ? t('gardens.lastGarden') : ''" @click="delTarget = g">
                    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6" /></svg>
                    {{ t('gardens.delete') }}
                  </button>
                </div>

                <div class="ua-list gd-members">
                  <div v-for="m in g.members" :key="m.user_id" class="ua-row">
                    <span class="ua-avatar">{{ toInitials(m.display_name || m.email) }}</span>
                    <div class="ua-id">
                      <div class="ua-name">{{ m.display_name || m.email }}<span v-if="m.user_id === auth.user?.id" class="ua-you">{{ t('usersMgmt.you') }}</span></div>
                      <div class="ua-meta">{{ m.email }}</div>
                    </div>
                    <span v-if="m.role === 'owner'" class="ua-ownerbadge">{{ t('gardens.roleOwner') }}</span>
                    <div v-else-if="canManageGarden(g)" class="ua-roles wt-seg">
                      <button type="button" :class="{ 'is-on': m.role === 'viewer' }" @click="setGardenMemberRole(g, m, 'viewer')">{{ t('gardens.roleViewer') }}</button>
                      <button type="button" :class="{ 'is-on': m.role === 'editor' }" @click="setGardenMemberRole(g, m, 'editor')">{{ t('gardens.roleEditor') }}</button>
                      <button type="button" @click="transferTarget = { g, m }">{{ t('gardens.roleOwner') }}</button>
                    </div>
                    <span v-else class="ua-rolepill">{{ t('gardens.role' + (m.role.charAt(0).toUpperCase() + m.role.slice(1))) }}</span>
                    <button v-if="canManageGarden(g) && m.role !== 'owner'" type="button" class="ua-remove" @click="gmRemoveTarget = { g, m }">{{ t('gardens.remove') }}</button>
                  </div>
                </div>

                <div v-if="canManageGarden(g)" class="gd-add">
                  <input v-model="draftFor(g.id).email" class="wt-input" type="email" :placeholder="t('gardens.addPlaceholder')" @keyup.enter="addGardenMember(g)" />
                  <SelectInput v-model="draftFor(g.id).role" class="wt-input gd-add-role">
                    <option value="viewer">{{ t('gardens.roleViewer') }}</option>
                    <option value="editor">{{ t('gardens.roleEditor') }}</option>
                  </SelectInput>
                  <button type="button" class="wt-btn ghost" @click="addGardenMember(g)">{{ t('gardens.add') }}</button>
                </div>
              </div>
            </div>
          </template>

          <template v-else-if="section === 'danger'">
            <div class="dz-list">
              <div class="dz-card">
                <div class="dz-info">
                  <div class="dz-title">{{ t('danger.clearSensors') }}</div>
                  <div class="dz-desc">{{ t('danger.clearSensorsDesc') }}</div>
                </div>
                <button type="button" class="dz-btn" disabled :title="t('danger.soon')">{{ t('danger.clearSensors') }}</button>
              </div>

              <div class="dz-card is-danger">
                <div class="dz-info">
                  <div class="dz-title">{{ t('danger.deleteAccount') }}</div>
                  <div class="dz-desc">{{ t('danger.deleteAccountDesc') }}</div>
                </div>
                <button type="button" class="dz-btn" @click="askDeleteAccount">{{ t('danger.deleteAccount') }}</button>
              </div>
            </div>
          </template>

          <template v-else-if="section === 'users'">
            <div v-if="!isAppAdmin" class="set-placeholder">{{ t('usersMgmt.adminOnly') }}</div>
            <template v-else>
              <div class="um-invite">
                <input v-model="inviteEmail" class="wt-input um-email" type="email" :placeholder="t('usersMgmt.emailPlaceholder')" @keyup.enter="sendInvite" />
                <div class="wt-seg um-roletabs">
                  <button type="button" :class="{ 'is-on': inviteRole === 'user' }" @click="inviteRole = 'user'">{{ t('usersMgmt.user') }}</button>
                  <button type="button" :class="{ 'is-on': inviteRole === 'admin' }" @click="inviteRole = 'admin'">{{ t('usersMgmt.admin') }}</button>
                </div>
                <button type="button" class="wt-btn primary um-invitebtn" :disabled="inviteBusy || !inviteEmailValid" @click="sendInvite">
                  <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM19 8v6M22 11h-6" /></svg>
                  {{ t('usersMgmt.invite') }}
                </button>
              </div>
              <div class="um-smtp">
                <span>{{ t('usersMgmt.smtpHint') }}</span>
                <button type="button" class="um-smtp-btn" :disabled="smtpTesting" @click="testSmtp">{{ smtpTesting ? t('usersMgmt.testing') : t('usersMgmt.testEmail') }}</button>
              </div>

              <div v-if="umLoading" class="set-placeholder">{{ t('common.loading') }}</div>
              <template v-else>
                <div class="ua-label">{{ t('usersMgmt.accounts') }} · {{ appUsers.length }}</div>
                <div class="ua-list">
                  <div v-for="u in appUsers" :key="u.id" class="ua-row">
                    <span class="ua-avatar">{{ toInitials(u.display_name || u.email) }}</span>
                    <div class="ua-id">
                      <div class="ua-name">{{ u.display_name || u.email }}<span v-if="u.id === auth.user?.id" class="ua-you">{{ t('usersMgmt.you') }}</span></div>
                      <div class="ua-meta">{{ u.email }}<template v-if="u.last_login_at"> · {{ joinedAgo(u.last_login_at) }}</template></div>
                    </div>
                    <div v-if="u.id !== auth.user?.id" class="ua-roles wt-seg">
                      <button type="button" :class="{ 'is-on': u.role === 'user' }" @click="setAppRole(u, 'user')">{{ t('usersMgmt.user') }}</button>
                      <button type="button" :class="{ 'is-on': u.role === 'admin' }" @click="setAppRole(u, 'admin')">{{ t('usersMgmt.admin') }}</button>
                    </div>
                    <span v-else class="ua-rolepill">{{ t('usersMgmt.' + u.role) }}</span>
                    <button v-if="u.id !== auth.user?.id" type="button" class="ua-remove" @click="umRemoveTarget = u">{{ t('usersMgmt.remove') }}</button>
                  </div>
                </div>

                <template v-if="appInvites.length">
                  <div class="ua-label">{{ t('usersMgmt.pending') }} · {{ appInvites.length }}</div>
                  <div class="ua-list">
                    <div v-for="inv in appInvites" :key="inv.id" class="ua-row">
                      <span class="ua-avatar ua-avatar-pending">
                        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16v12H4zM4 7l8 6 8-6" /></svg>
                      </span>
                      <div class="ua-id">
                        <div class="ua-name">{{ inv.email }}</div>
                        <div class="ua-meta">{{ t('usersMgmt.sent') }} {{ joinedAgo(inv.created_at) }} · {{ t('usersMgmt.' + inv.role) }}</div>
                      </div>
                      <button type="button" class="ua-remove" @click="revokeTarget = inv">{{ t('usersMgmt.revoke') }}</button>
                    </div>
                  </div>
                </template>
              </template>
            </template>
          </template>

          <div v-else class="set-placeholder">{{ t('settings.comingSoon') }}</div>
        </div>
      </div>
    </div>
  </div>

  <ConfirmDialog v-if="dangerConfirm"
    :title="dangerConfirm.title"
    :text="dangerConfirm.text"
    :confirm-label="dangerConfirm.label"
    :busy="dangerBusy"
    @confirm="runDanger" @cancel="dangerConfirm = null" />

  <ConfirmDialog v-if="delTarget"
    :title="t('gardens.deleteTitle')"
    :text="t('gardens.deleteText', { name: delTarget.name })"
    :confirm-label="t('gardens.delete')"
    @confirm="confirmDeleteGarden" @cancel="delTarget = null" />

  <NewGardenModal v-if="showNewGarden" @created="onGardenCreated" @close="showNewGarden = false" />

  <ConfirmDialog v-if="transferTarget" icon="user"
    :title="t('gardens.transferTitle')"
    :text="t('gardens.transferText', { name: transferTarget.m.display_name || transferTarget.m.email, garden: transferTarget.g.name })"
    :confirm-label="t('gardens.transfer')"
    @confirm="confirmTransfer" @cancel="transferTarget = null" />

  <ConfirmDialog v-if="gmRemoveTarget"
    :title="t('gardens.removeTitle')"
    :text="t('gardens.removeText', { name: gmRemoveTarget.m.display_name || gmRemoveTarget.m.email })"
    :confirm-label="t('gardens.remove')"
    @confirm="confirmRemoveGardenMember" @cancel="gmRemoveTarget = null" />

  <ConfirmDialog v-if="umRemoveTarget"
    :title="t('usersMgmt.removeTitle')"
    :text="t('usersMgmt.removeText', { name: umRemoveTarget.display_name || umRemoveTarget.email })"
    :confirm-label="t('usersMgmt.remove')"
    @confirm="confirmRemoveUser" @cancel="umRemoveTarget = null" />

  <ConfirmDialog v-if="revokeTarget"
    :title="t('usersMgmt.revokeTitle')"
    :text="t('usersMgmt.revokeText', { email: revokeTarget.email })"
    :confirm-label="t('usersMgmt.revoke')"
    @confirm="confirmRevokeInvite" @cancel="revokeTarget = null" />
</template>

<style scoped src="./SettingsModal.css"></style>
