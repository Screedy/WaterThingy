import { createI18n } from 'vue-i18n'

// Auto-load every locale file. Drop a locales/<code>.json and it registers itself.
const files = import.meta.glob('./locales/*.json', { eager: true })

const messages = {}
export const languages = [] // [{ code, name }]

for (const path in files) {
  const code = path.match(/\/([\w-]+)\.json$/)[1]
  const data = files[path].default || files[path]
  messages[code] = data
  languages.push({ code, name: data._meta?.name || code })
}
languages.sort((a, b) => a.name.localeCompare(b.name))

function initialLocale() {
  const stored = localStorage.getItem('wt-lang')
  if (stored && messages[stored]) return stored
  const nav = (navigator.language || 'en').slice(0, 2).toLowerCase()
  return messages[nav] ? nav : 'en'
}

export const i18n = createI18n({
  legacy: false,
  globalInjection: true,
  locale: initialLocale(),
  fallbackLocale: 'en',
  messages,
  pluralRules: {
    // Czech: 1 → one, 2–4 → few, else → many
    cs(choice) {
      if (choice === 1) return 0
      if (choice >= 2 && choice <= 4) return 1
      return 2
    },
  },
})

document.documentElement.lang = i18n.global.locale.value

export function setLocale(code) {
  if (!messages[code]) return
  i18n.global.locale.value = code
  localStorage.setItem('wt-lang', code)
  document.documentElement.lang = code
}
