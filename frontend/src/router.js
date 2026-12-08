import { createRouter, createWebHistory } from 'vue-router'
import { homeFor, session } from '@/session'
import Login from '@/views/Login.vue'
import Signup from '@/views/Signup.vue'

// Each tab is now its own address, so a refresh or a shared link keeps your place.
const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'login', component: Login, meta: { guest: true } },
    { path: '/register', name: 'register', component: Signup, meta: { guest: true } },
    {
      path: '/admin',
      component: () => import('@/views/OrganizerDashboard.vue'),
      meta: { role: 'organizer' },
      children: [
        { path: '', name: 'organizer_dashboard', component: () => import('@/components/OrganizerEvents.vue') },
        { path: 'bookings', name: 'organizer_bookings', component: () => import('@/components/OrganizerBookings.vue') },
        { path: 'summary', name: 'organizer_summary', component: () => import('@/components/OrganizerSummary.vue') },
      ],
    },
    {
      path: '/dashboard',
      component: () => import('@/views/UserDashboard.vue'),
      meta: { role: 'user' },
      children: [
        { path: '', name: 'user_dashboard', component: () => import('@/components/UserBrowse.vue') },
        { path: 'tickets', name: 'user_tickets', component: () => import('@/components/UserTickets.vue') },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  const { token, role } = session()
  const signedIn = token && (role === 'organizer' || role === 'user')
  if (to.meta.guest) return signedIn ? homeFor(role) : true
  const needed = to.matched.find((r) => r.meta.role)?.meta.role
  if (needed) {
    if (!signedIn) return { name: 'login' }
    if (needed !== role) return homeFor(role)
  }
  return true
})

export default router
