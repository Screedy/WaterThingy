<script setup>
import { useI18n } from 'vue-i18n'
import { useEscToClose } from '@/lib/useEscToClose'

defineProps({
  title: { type: String, required: true },
  text: { type: String, default: '' },
  confirmLabel: { type: String, required: true },
  icon: { type: String, default: 'trash' }, // 'trash' | 'x' | 'user'
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['confirm', 'cancel'])
const { t } = useI18n()

useEscToClose(() => emit('cancel'))

const ICONS = {
  trash: 'M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6',
  x: 'M6 6l12 12M18 6L6 18',
  user: 'M20 21a8 8 0 0 0-16 0M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
}
</script>

<template>
  <div class="wt-modal-overlay is-confirm" @click.self="$emit('cancel')">
    <div class="confirm-card">
      <span class="confirm-ico">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path :d="ICONS[icon]" /></svg>
      </span>
      <div class="confirm-title">{{ title }}</div>
      <div v-if="text" class="confirm-text">{{ text }}</div>
      <div class="confirm-actions">
        <button type="button" class="wt-btn ghost" @click="$emit('cancel')">{{ t('common.cancel') }}</button>
        <button type="button" class="wt-btn danger" :disabled="busy" @click="$emit('confirm')">{{ confirmLabel }}</button>
      </div>
    </div>
  </div>
</template>
