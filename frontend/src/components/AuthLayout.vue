<script setup>
import SeatMap from './SeatMap.vue'

defineProps({ title: { type: String, required: true }, lead: { type: String, default: '' } })
const taken = new Set([3, 4, 13, 14, 15, 17, 22, 23, 26, 27, 28, 34, 35, 36, 37, 44, 45])
const demo = Array.from({ length: 50 }, (_, i) => ({ id: i, row: 'ABCDE'[Math.floor(i / 10)], number: (i % 10) + 1, status: taken.has(i) ? 'B' : 'A' }))
</script>

<template>
  <div class="auth">
    <aside class="art" aria-hidden="true">
      <div class="brand">
        <svg viewBox="0 0 32 32"><path d="M3 8h26v5a3 3 0 0 0 0 6v5H3v-5a3 3 0 0 0 0-6z" /></svg>
        Event Tickets
      </div>
      <div>
        <p class="big">Pick your seat<br />before the<br />lights go down.</p>
        <div class="mini"><SeatMap :seats="demo" readonly compact /></div>
      </div>
    </aside>
    <main class="form-side">
      <div class="card">
        <h1 class="page-title">{{ title }}</h1>
        <p v-if="lead" class="page-lead">{{ lead }}</p>
        <slot />
      </div>
    </main>
  </div>
</template>

<style scoped>
.auth { min-height: 100vh; display: grid; grid-template-columns: 5fr 6fr; }
.art { background: var(--curtain); color: #fff; padding: 32px clamp(24px, 4vw, 56px); display: flex; flex-direction: column; justify-content: space-between; gap: 32px; }
.brand { display: flex; align-items: center; gap: 10px; font-family: var(--display); font-weight: 800; font-size: 19px; }
.brand svg { width: 28px; height: 28px; fill: #fff; }
.big { font-family: var(--display); font-weight: 800; font-size: clamp(34px, 4.2vw, 54px); line-height: 1; letter-spacing: -.03em; margin: 0 0 28px; }
.mini { background: rgba(0, 0, 0, .18); border-radius: 14px; padding: 18px; max-width: 360px; }
.mini :deep(.stage) { background: #fff; }
.mini :deep(.seat) { background: transparent; border-color: rgba(255, 255, 255, .55); }
.mini :deep(.seat.taken) { background: #fff; border-color: #fff; }
.form-side { display: grid; place-items: center; padding: 40px 16px; }
.card { width: 100%; max-width: 420px; }
.card :deep(form) { margin-top: 24px; }
@media (max-width: 820px) {
  .auth { grid-template-columns: 1fr; }
  .art { padding: 18px 16px; }
  .art > div:last-child { display: none; }
  .form-side { place-items: start center; padding-top: 28px; }
}
</style>
