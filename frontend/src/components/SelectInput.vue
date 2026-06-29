<script setup>
// Thin wrapper over a native <select> — keeps free keyboard/a11y/mobile behaviour,
// just resets the OS arrow and draws a consistently-spaced chevron. Options via slot.
// Consumer's own class styles the box (lands on the <select> via $attrs); v-model passthrough.
defineOptions({ inheritAttrs: false })
defineProps({ modelValue: { type: [String, Number, Boolean], default: '' } })
defineEmits(['update:modelValue'])
</script>

<template>
  <div class="wt-select">
    <select v-bind="$attrs" :value="modelValue" @change="$emit('update:modelValue', $event.target.value)">
      <slot />
    </select>
    <svg class="wt-select-arrow" viewBox="0 0 24 24" width="14" height="14" fill="none"
      stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
      <path d="M6 9l6 6 6-6" />
    </svg>
  </div>
</template>

<style scoped>
/* min-width:0 so the wrapper never grows to its widest <option> (e.g. a long timezone)
   and overflow-shoves the chevron off the right edge — without it a select only behaves
   when its container already forces min-width:0 (as .cf-soilrow does). */
.wt-select { position: relative; display: inline-grid; min-width: 0; }
.wt-select select {
  width: 100%; min-width: 0; font: inherit;
  appearance: none; -webkit-appearance: none;
  text-overflow: ellipsis;
  /* clearance for the chevron — !important so a consumer's box padding (e.g. login's
     `padding: 0 10px` shorthand, higher specificity via :deep) can't reclaim it */
  padding-right: 40px !important; cursor: pointer;
}
.wt-select-arrow {
  position: absolute; right: 14px; top: 50%; transform: translateY(-50%);
  pointer-events: none; opacity: .7;
}
</style>
