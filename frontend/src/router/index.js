import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true },
  },
  {
    path: '/setup',
    name: 'setup',
    component: () => import('@/views/SetupView.vue'),
    meta: { public: true },
  },
  {
    path: '/invite/:token',
    name: 'invite',
    component: () => import('@/views/InviteAcceptView.vue'),
    meta: { public: true },
  },
  {
    path: '/forgot-password',
    name: 'forgot-password',
    component: () => import('@/views/ForgotPasswordView.vue'),
    meta: { public: true },
  },
  {
    path: '/reset-password',
    name: 'reset-password',
    component: () => import('@/views/ResetPasswordView.vue'),
    meta: { public: true },
  },
  {
    // Shared shell (sidebar + top bar) for all authed pages.
    path: '/',
    component: () => import('@/components/AppLayout.vue'),
    children: [
      { path: '', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { title: 'nav.dashboard' } },
      // ponytail: stub views point at DashboardView; swap each as its page is built.
      { path: 'plants', name: 'plants', component: () => import('@/views/PlantsView.vue'), meta: { title: 'nav.plants' } },
      { path: 'pots', name: 'pots', component: () => import('@/views/PotsView.vue'), meta: { title: 'nav.pots' } },
      { path: 'soil', name: 'soil', component: () => import('@/views/SoilMixesView.vue'), meta: { title: 'nav.soil' } },
      { path: 'settings', name: 'settings', component: () => import('@/views/DashboardView.vue'), meta: { title: 'nav.settings' } },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// Single source of truth for access control. Waits for the one-time session
// check, then redirects based on auth state.
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.ready) {
    await auth.fetchMe()
  }

  // Public pages (login, invite accept) always get the static title — the authed app
  // shell (AppLayout) takes over with the active garden's name once logged in.
  if (to.meta.public) document.title = 'WaterThing — Sign in'

  if (!to.meta.public && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if ((to.name === 'login' || to.name === 'setup') && auth.isAuthenticated) {
    return { name: 'dashboard' }
  }
  return true
})

export default router
