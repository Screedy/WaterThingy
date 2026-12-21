import './assets/main.css'
import './assets/ui.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { i18n } from './i18n'
import { setOnUnauthorized } from './lib/api'
import { useAuthStore } from './stores/auth'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(i18n)

// Session ended while signed in: go to sign-in and come back to the same page afterwards.
setOnUnauthorized(() => {
  const auth = useAuthStore()
  if (!auth.user) return
  auth.user = null
  router.replace({ name: 'login', query: { redirect: router.currentRoute.value.fullPath } })
})

app.mount('#app')
