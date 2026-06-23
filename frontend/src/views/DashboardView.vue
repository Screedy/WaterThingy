<script setup>
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
</script>

<template>
  <!-- Placeholder content; chrome (sidebar + top bar) comes from AppLayout. -->
  <p style="font-family: 'Hanken Grotesk', system-ui, sans-serif; color: var(--text-2);">
    {{ t('dashboard.signedInAs') }} <strong>{{ auth.user?.display_name }}</strong> ({{ auth.user?.email }}) — {{ t('dashboard.roleLabel') }}: {{ auth.user?.role }}.
  </p>
</template>
