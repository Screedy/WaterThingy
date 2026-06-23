<script setup>
import { healthClass, tEnum } from '@/lib/format'

defineProps({ status: { type: String, default: 'unknown' } })
</script>

<template>
  <span class="wt-cond" :class="healthClass(status)"><span class="dot"></span>{{ tEnum('health', status) }}</span>
</template>
