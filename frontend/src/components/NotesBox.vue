<script setup>
import { ref, computed, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps({
  text: { type: String, default: '' },
  editable: { type: Boolean, default: true },
  placeholder: { type: String, default: '' },
})
const emit = defineEmits(['save'])
const { t } = useI18n()

const ph = computed(() => props.placeholder || t('common.addNote'))
const editing = ref(false)
const draft = ref('')
const ta = ref(null)

async function startEdit() {
  draft.value = props.text || ''
  editing.value = true
  await nextTick()
  ta.value?.focus()
}
function commit() {
  if (!editing.value) return
  editing.value = false
  const next = draft.value.trim()
  if (next !== (props.text || '').trim()) emit('save', next)
}
function cancel() { editing.value = false }
</script>

<template>
  <div class="wt-notes" :class="{ 'is-editing': editing }">
    <span class="wt-notes-label">{{ t('common.notes') }}</span>

    <div v-if="editing" class="wt-notes-edit-area">
      <!-- Esc cancels, Cmd/Ctrl+Enter saves; Enter stays free for new lines. -->
      <textarea ref="ta" v-model="draft" class="wt-notes-edit" rows="3" :placeholder="ph"
        @keydown.escape.prevent="cancel" @keydown.enter.meta.prevent="commit" @keydown.enter.ctrl.prevent="commit"></textarea>
      <div class="wt-notes-actions">
        <button type="button" class="wt-notes-btn" @click="cancel">{{ t('common.cancel') }}</button>
        <button type="button" class="wt-notes-btn save" @click="commit">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ t('common.save') }}
        </button>
      </div>
    </div>

    <span v-else class="wt-notes-text" :class="{ 'is-empty': !text }">{{ text || ph }}</span>
    <button v-if="editable && !editing" type="button" class="wt-notes-pen" :title="t('common.edit')" @click="startEdit">
      <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
    </button>
  </div>
</template>

<style scoped src="./NotesBox.css"></style>
