<script setup>
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

async function handleLogout() {
  await auth.logout()
  router.replace({ name: 'login' })
}
</script>

<template>
  <main style="max-width: 720px; margin: 0 auto; padding: 3rem 1.5rem; font-family: 'Hanken Grotesk', system-ui, sans-serif;">
    <h1 style="font-weight: 800; letter-spacing: -.4px;">WaterThing</h1>
    <p>Signed in as <strong>{{ auth.user?.display_name }}</strong> ({{ auth.user?.email }}) — role: {{ auth.user?.role }}.</p>
    <button type="button" @click="handleLogout">Log out</button>
  </main>
</template>
