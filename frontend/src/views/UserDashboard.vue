<script setup>
import AppShell from '@/components/AppShell.vue'

const links = [
  { to: '/dashboard', label: 'Events' },
  { to: '/dashboard/tickets', label: 'My tickets' },
]
</script>

<template>
  <AppShell :links="links"><RouterView /></AppShell>
</template>
