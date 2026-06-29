<script setup>
// The WaterThing water-drop logo (matches public/favicon.svg). The colored rounded-square
// background lives on each consumer's wrapper (.wt-brand-mark / .set-brand-mark / .login-brand-mark),
// so this renders only the white drop + accent stroke. Pass `size` to match the context.
defineProps({ size: { type: [Number, String], default: 24 } })
</script>

<template>
  <svg viewBox="0 0 24 24" :width="size" :height="size" fill="none">
    <path d="M12 3.2C12 3.2 6.4 9 6.4 13.4a5.6 5.6 0 0 0 11.2 0C17.6 9 12 3.2 12 3.2z" fill="rgba(255,255,255,.95)" />
    <path d="M12 18.2c0-3 .9-5.4 3.4-7" stroke="#047857" stroke-width="1.5" stroke-linecap="round" />
  </svg>
</template>
