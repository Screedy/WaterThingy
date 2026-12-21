<script setup>
import { ref, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { tEnum } from '@/lib/format'
import { apiMessage } from '@/lib/errors'
import { useEscToClose } from '@/lib/useEscToClose'
import ConfirmDialog from './ConfirmDialog.vue'

const props = defineProps({ mix: { type: Object, default: null } })
const emit = defineEmits(['saved', 'deleted', 'close'])
const { t } = useI18n()

// showDelete is its own ConfirmDialog (handles its own Escape) — skip closing ourselves
// while it's open, or Escape would cascade-close both at once.
useEscToClose(() => { if (!saving.value && !showDelete.value) emit('close') })

// [value, color] for composition segments
const COLORS = ['var(--accent)', '#5b9bd5', '#e0a458', '#9b7fd4', '#5fb89a', '#d57f9b']
const CATEGORIES = [
  ['custom', 'M9 3h6M10 3v6L5.5 17A2 2 0 0 0 7.3 20h9.4a2 2 0 0 0 1.8-3L14 9V3'],
  ['store_bought', 'M6 2 4 6v13a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V6l-2-4zM4 6h16M9 10a3 3 0 0 0 6 0'],
  ['amended', 'M12 5v14M5 12h14'],
]
const DRAINAGE = ['low', 'medium', 'high', 'very_high']

const editingId = computed(() => props.mix?.id || null)
const m = props.mix || {}
const comp = (m.composition && m.composition.length) ? m.composition.map((c) => ({ name: c.name, percent: c.percent })) : [{ name: '', percent: 100 }]
const form = ref({
  name: m.name || '',
  category: m.category || 'custom',
  brand: m.brand || '',
  product_url: m.product_url || '',
  description: m.description || '',
  composition: comp,
  ph_min: m.ph_min ?? '',
  ph_max: m.ph_max ?? '',
  drainage: m.drainage || '',
  notes: m.notes || '',
})

const step = ref(1)
const saving = ref(false)
const error = ref('')
const showDelete = ref(false)
const isStore = computed(() => form.value.category !== 'custom')
const totalPct = computed(() => form.value.composition.reduce((s, c) => s + (Number(c.percent) || 0), 0))
const canContinue = computed(() => !!form.value.name.trim() && !!form.value.composition[0]?.name.trim())

function addAmendment() { form.value.composition.push({ name: '', percent: 0 }) }
function removeRow(i) { if (form.value.composition.length > 1) form.value.composition.splice(i, 1) }

const num = (v) => (v === '' || v == null ? null : Number(v))

async function save() {
  saving.value = true
  error.value = ''
  const f = form.value
  const body = {
    name: f.name.trim(),
    category: f.category || null,
    brand: isStore.value ? (f.brand.trim() || null) : null,
    product_url: isStore.value ? (f.product_url.trim() || null) : null,
    description: isStore.value ? (f.description.trim() || null) : null,
    composition: f.composition.filter((c) => c.name.trim()).map((c) => ({ name: c.name.trim(), percent: Number(c.percent) || 0 })),
    drainage: f.drainage || null,
    ph_min: num(f.ph_min),
    ph_max: num(f.ph_max),
    notes: f.notes.trim() || null,
  }
  try {
    const saved = editingId.value
      ? await api.patch(`/soil-mixes/${editingId.value}`, body)
      : await api.post('/soil-mixes', body)
    emit('saved', saved)
  } catch (e) {
    error.value = apiMessage(e, { 403: 'pots.noPermission', 409: 'soil.nameTaken' }, 'soil.saveError')
  } finally {
    saving.value = false
  }
}

async function remove() {
  showDelete.value = false
  saving.value = true
  try {
    await api.del(`/soil-mixes/${editingId.value}`)
    emit('deleted', editingId.value)
  } catch (e) {
    toast(apiMessage(e, { 403: 'pots.noPermission' }, 'soil.deleteError'))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="wt-modal-overlay" @click.self="!saving && $emit('close')">
    <div class="sm-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12l9 5 9-5M3 7l9 5 9-5M3 17l9 5 9-5" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ editingId ? t('soil.editTitle') : t('soil.newTitle') }}</div>
          <div class="imp-sub">{{ step === 1 ? t('soil.step1') : t('soil.step2') }}</div>
        </div>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="$emit('close')">×</button>
      </div>

      <div class="add-steps"><span class="is-on"></span><span :class="{ 'is-on': step === 2 }"></span></div>

      <!-- STEP 1 -->
      <div v-if="step === 1" class="sm-body">
        <div class="cf-field"><label>{{ t('soil.name') }}</label><input v-model="form.name" class="wt-input" :placeholder="t('soil.namePlaceholder')" /></div>

        <div class="cf-field">
          <div class="sm-seclabel">{{ t('soil.category') }}</div>
          <div class="sm-cats">
            <button v-for="[c, icon] in CATEGORIES" :key="c" type="button" class="sm-cat" :class="{ 'is-sel': form.category === c }" @click="form.category = c">
              <span class="sm-cat-ico"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="icon" /></svg></span>
              <span class="sm-cat-main">
                <span class="sm-cat-n">{{ tEnum('soilCategory', c) }}</span>
                <span class="sm-cat-d">{{ t('soil.catDesc.' + c) }}</span>
              </span>
              <svg v-if="form.category === c" class="sm-cat-check" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
            </button>
          </div>
        </div>

        <div class="cf-field">
          <div class="sm-seclabel">{{ t('soil.base') }}</div>
          <input v-model="form.composition[0].name" class="wt-input" :placeholder="t('soil.basePlaceholder')" />
        </div>

        <div v-if="isStore" class="sm-grid">
          <div class="cf-field"><label>{{ t('soil.brand') }}</label><input v-model="form.brand" class="wt-input" /></div>
          <div class="cf-field"><label>{{ t('soil.productUrl') }}</label><input v-model="form.product_url" class="wt-input" type="url" :placeholder="t('soil.urlPlaceholder')" /></div>
        </div>
      </div>

      <!-- STEP 2 -->
      <div v-else class="sm-body">
        <div class="cf-field">
          <div class="sm-seclabel">{{ t('soil.amendments') }} <span class="cf-opt">{{ t('plants.optional') }}</span></div>
          <div class="sm-rows">
            <div v-for="(c, i) in form.composition" :key="i" class="sm-row">
              <span class="sm-dot" :style="{ background: COLORS[i % COLORS.length] }"></span>
              <input v-model="c.name" class="wt-input" :placeholder="i === 0 ? t('soil.basePlaceholder') : t('soil.amendPlaceholder')" />
              <div class="sm-pct"><input v-model.number="c.percent" class="wt-input" type="number" min="0" max="100" /><span>%</span></div>
              <button v-if="form.composition.length > 1" type="button" class="sm-rowx" @click="removeRow(i)">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6L6 18" /></svg>
              </button>
            </div>
          </div>
          <button type="button" class="sm-addrow" @click="addAmendment">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
            {{ t('soil.addAmendment') }}
          </button>
        </div>

        <div class="cf-field">
          <div class="sm-seclabel">{{ t('soil.phRange') }} <span class="cf-opt">{{ t('plants.optional') }}</span></div>
          <div class="sm-phrow">
            <input v-model="form.ph_min" class="wt-input" type="number" step="0.1" min="0" max="14" placeholder="6.0" />
            <span class="sm-dash">–</span>
            <input v-model="form.ph_max" class="wt-input" type="number" step="0.1" min="0" max="14" placeholder="7.0" />
          </div>
          <div class="sm-help">{{ t('soil.phHelp') }}</div>
        </div>

        <div class="cf-field">
          <div class="sm-seclabel">{{ t('soil.drainage') }}</div>
          <div class="sm-seg">
            <button v-for="d in DRAINAGE" :key="d" type="button" :class="{ 'is-on': form.drainage === d }" @click="form.drainage = form.drainage === d ? '' : d">{{ tEnum('drainage', d) }}</button>
          </div>
        </div>

        <div class="cf-field">
          <div class="sm-seclabel">{{ t('soil.notes') }} <span class="cf-opt">{{ t('plants.optional') }}</span></div>
          <textarea v-model="form.notes" class="wt-input cf-textarea" rows="2" :placeholder="t('soil.notesPlaceholder')"></textarea>
        </div>

        <div v-if="form.composition.some((c) => c.name.trim())" class="cf-field">
          <div class="sm-seclabel">{{ t('soil.preview') }}<span v-if="totalPct !== 100" class="sm-warn">{{ totalPct }}%</span></div>
          <div class="sm-bar">
            <span v-for="(c, i) in form.composition.filter((x) => x.name.trim())" :key="i" class="sm-bar-seg"
              :style="{ width: (Number(c.percent) || 0) + '%', background: COLORS[i % COLORS.length] }"></span>
          </div>
          <div class="sm-legend">
            <span v-for="(c, i) in form.composition.filter((x) => x.name.trim())" :key="i" class="sm-leg">
              <span class="sm-dot" :style="{ background: COLORS[i % COLORS.length] }"></span>{{ c.name }} <b>{{ c.percent }}%</b>
            </span>
          </div>
        </div>

        <div v-if="error" class="imp-msg">{{ error }}</div>
      </div>

      <div class="imp-foot">
        <button v-if="step === 1 && editingId" type="button" class="sm-del" :disabled="saving" @click="showDelete = true">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6" /></svg>
          {{ t('soil.deleteSoil') }}
        </button>
        <button v-if="step === 2" type="button" class="wt-btn ghost" @click="step = 1">← {{ t('plants.back') }}</button>
        <div class="sm-spacer"></div>
        <button type="button" class="wt-btn ghost" @click="$emit('close')">{{ t('common.cancel') }}</button>
        <button v-if="step === 1" type="button" class="wt-btn primary" :disabled="!canContinue" @click="step = 2">{{ t('plants.continue') }} →</button>
        <button v-else type="button" class="wt-btn primary" :disabled="saving" @click="save">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ saving ? t('pots.saving') : t('soil.saveMix') }}
        </button>
      </div>
    </div>
  </div>

  <ConfirmDialog v-if="showDelete"
    :title="t('soil.deleteTitle')"
    :text="t('soil.deleteText', { name: form.name })"
    :confirm-label="t('common.delete')" :busy="saving"
    @confirm="remove" @cancel="showDelete = false" />
</template>

<style scoped src="./SoilMixModal.css"></style>
