<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { wmo, iconPaths, advisory } from '@/lib/weather'

const props = defineProps({
  weather: { type: Object, required: true },
  gardenName: { type: String, default: '' },
  refreshing: { type: Boolean, default: false },
  updatedAt: { type: Number, default: 0 }, // epoch ms of the shown data
})
defineEmits(['close', 'refresh'])
const { t, locale } = useI18n()

// Real "updated X ago" from the cache timestamp (panel remounts each open, so it's fresh).
const updatedAgo = computed(() => {
  if (!props.updatedAt) return ''
  const mins = Math.round((Date.now() - props.updatedAt) / 60000)
  if (mins < 1) return t('weather.justNow')
  return new Intl.RelativeTimeFormat(locale.value, { numeric: 'auto' }).format(-mins, 'minute')
})

const cur = computed(() => props.weather.current)
const isDay = computed(() => cur.value.is_day === 1)
const cond = computed(() => wmo(cur.value.weather_code)) // [iconKey, labelKey]
const adv = computed(() => advisory(cur.value))
const round = (n) => Math.round(n)
const timePart = (iso) => (iso ? iso.slice(11, 16) : '')

const hours = computed(() => {
  const h = props.weather.hourly
  if (!h) return []
  const nowH = (cur.value.time || '').slice(0, 13)
  let start = h.time.findIndex((x) => x.slice(0, 13) === nowH)
  if (start < 0) start = 0
  return h.time.slice(start, start + 8).map((time, i) => {
    const code = h.weather_code[start + i]
    const d = new Date(time)
    const hr = d.getHours()
    return {
      label: i === 0 ? t('weather.now') : `${hr % 12 || 12}${hr < 12 ? 'a' : 'p'}`,
      temp: round(h.temperature_2m[start + i]),
      icon: iconPaths(wmo(code)[0], hr >= 6 && hr < 21),
    }
  })
})

const days = computed(() => {
  const d = props.weather.daily
  if (!d) return []
  return d.time.slice(0, 4).map((time, i) => ({
    label: i === 0 ? t('weather.today') : new Date(time).toLocaleDateString(locale.value, { weekday: 'short' }),
    icon: iconPaths(wmo(d.weather_code[i])[0], true),
    min: round(d.temperature_2m_min[i]),
    max: round(d.temperature_2m_max[i]),
  }))
})
</script>

<template>
  <div class="wx-panel">
    <div class="wx-head">
      <span class="wx-loc">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z" /><circle cx="12" cy="10" r="2.4" /></svg>
        {{ gardenName }}<template v-if="weather.city"> · {{ weather.city }}</template>
      </span>
      <button type="button" class="wx-x" :title="t('common.close')" @click="$emit('close')">×</button>
    </div>

    <div class="wx-now">
      <svg class="wx-now-ico" viewBox="0 0 24 24" width="56" height="56" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path v-for="(d, i) in iconPaths(cond[0], isDay)" :key="i" :d="d" /></svg>
      <div>
        <div class="wx-temp">{{ round(cur.temperature_2m) }}<span>°C</span></div>
        <div class="wx-cond">{{ t('weather.cond.' + cond[1]) }}</div>
        <div class="wx-feels">{{ t('weather.feelsLike', { t: round(cur.apparent_temperature) }) }}</div>
      </div>
    </div>

    <div v-if="adv" class="wx-adv" :class="adv.tone">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3s5.5 5.3 5.5 9.2A5.5 5.5 0 0 1 12 18a5.5 5.5 0 0 1-5.5-5.8C6.5 8.3 12 3 12 3z" /></svg>
      <span>{{ t('weather.adv.' + adv.key) }}</span>
    </div>

    <div class="wx-cards">
      <div class="wx-card"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3s5.5 5.3 5.5 9.2A5.5 5.5 0 0 1 12 18a5.5 5.5 0 0 1-5.5-5.8C6.5 8.3 12 3 12 3z" /></svg><div><b>{{ cur.relative_humidity_2m }}%</b><span>{{ t('weather.humidity') }}</span></div></div>
      <div class="wx-card"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8h11a2.5 2.5 0 1 0-2.5-2.5M3 16h14a2.5 2.5 0 1 1-2.5 2.5M3 12h17a2.5 2.5 0 1 0-2.5-2.5" /></svg><div><b>{{ round(cur.wind_speed_10m) }} km/h</b><span>{{ t('weather.wind') }}</span></div></div>
      <div class="wx-card"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9" /><path d="M12 12l3 2" /></svg><div><b>{{ cur.precipitation }} mm</b><span>{{ t('weather.rainNow') }}</span></div></div>
      <div class="wx-card"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M17 18a5 5 0 0 0-10 0M12 9V3M9 6l3 3 3-3M3 18h2M19 18h2M3 22h18" /></svg><div><b>{{ timePart(weather.daily.sunset[0]) }}</b><span>{{ t('weather.sunset') }}</span></div></div>
    </div>

    <div class="wx-sec">{{ t('weather.nextHours') }}</div>
    <div class="wx-hours">
      <div v-for="(h, i) in hours" :key="i" class="wx-hour">
        <span class="wx-hour-l">{{ h.label }}</span>
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path v-for="(d, j) in h.icon" :key="j" :d="d" /></svg>
        <span class="wx-hour-t">{{ h.temp }}°</span>
      </div>
    </div>

    <div class="wx-sec">{{ t('weather.outlook') }}</div>
    <div class="wx-days">
      <div v-for="(d, i) in days" :key="i" class="wx-day">
        <span class="wx-day-l">{{ d.label }}</span>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path v-for="(p, j) in d.icon" :key="j" :d="p" /></svg>
        <span class="wx-spacer"></span>
        <span class="wx-day-min">{{ d.min }}°</span>
        <span class="wx-day-max">{{ d.max }}°</span>
      </div>
    </div>

    <div class="wx-foot">
      <span class="wx-updated">{{ t('weather.updated') }} {{ updatedAgo }} · Open-Meteo</span>
      <button type="button" class="wx-refresh" :disabled="refreshing" @click="$emit('refresh')">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" :class="{ 'wx-spin': refreshing }"><path d="M21 12a9 9 0 1 1-3-6.7L21 8M21 4v4h-4" /></svg>
        {{ t('weather.refresh') }}
      </button>
    </div>
  </div>
</template>

<style scoped src="./WeatherPanel.css"></style>
