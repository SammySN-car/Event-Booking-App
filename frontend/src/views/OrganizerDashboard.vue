<script setup>
import AppShell from '@/components/AppShell.vue'

const links = [
  { to: '/admin', label: 'My events' },
  { to: '/admin/bookings', label: 'Bookings' },
  { to: '/admin/summary', label: 'Sales' },
]
</script>

<template>
  <AppShell :links="links"><RouterView /></AppShell>
</template>
