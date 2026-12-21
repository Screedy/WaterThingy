<script setup>
import { RouterView } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { toasts, dismiss } from '@/lib/toast'

const { t } = useI18n()
</script>

<template>
  <RouterView />

  <!-- Toast notifications (top-center) -->
  <div class="wt-toasts">
    <div v-for="toastItem in toasts" :key="toastItem.id" class="wt-toast" :class="toastItem.type">
      <span class="wt-toast-msg">{{ toastItem.message }}</span>
      <button type="button" class="wt-toast-x" :title="t('common.dismiss')" @click="dismiss(toastItem.id)">×</button>
    </div>
  </div>
</template>

<style scoped>
/* Colors are explicit: public pages sit outside .wt-app, where the tokens are defined. */
.wt-toasts {
  position: fixed; top: 16px; left: 50%; transform: translateX(-50%);
  z-index: 200; display: flex; flex-direction: column; gap: 8px;
  width: max-content; max-width: 90vw; pointer-events: none;
}
.wt-toast {
  pointer-events: auto;
  display: flex; align-items: center; gap: 12px;
  padding: 11px 11px 11px 16px; border-radius: 14px;
  box-shadow: 0 8px 24px rgba(34, 52, 33, .25); font: 700 13px "Hanken Grotesk", system-ui, sans-serif;
  animation: wt-toast-in .2s ease;
}
.wt-toast.error { background: #dc4d44; color: #fff; }
.wt-toast.success { background: #10b981; color: #04130d; }
.wt-toast-x {
  flex: 0 0 auto; width: 24px; height: 24px; border: none; border-radius: 7px;
  background: rgba(255, 255, 255, .2); color: inherit;
  font-size: 16px; line-height: 1; cursor: pointer; display: grid; place-items: center;
}
.wt-toast-x:hover { background: rgba(255, 255, 255, .35); }
@keyframes wt-toast-in { from { opacity: 0; transform: translateY(-10px); } }
</style>
