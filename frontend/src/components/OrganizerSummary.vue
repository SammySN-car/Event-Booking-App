<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { BarController, BarElement, CategoryScale, Chart, Legend, LinearScale, Tooltip } from 'chart.js'
import api, { errorMessage } from '@/api/client'
import { money } from '@/session'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Legend, Tooltip)

const occupancyRef = ref(null)
const revenueRef = ref(null)
const data = ref(null)
const error = ref('')
const charts = []
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim()

function draw() {
  const ink = css('--muted')
  const grid = css('--line')
  const font = { family: css('--body'), size: 12 }
  const base = (horizontal, fmt = (v) => v) => ({
    indexAxis: horizontal ? 'y' : 'x',
    responsive: true,
    maintainAspectRatio: false,
    animation: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? false : { duration: 300 },
    plugins: { legend: { labels: { color: ink, font, boxWidth: 12 } }, tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${fmt(c.raw)}` } } },
    scales: {
      [horizontal ? 'x' : 'y']: { beginAtZero: true, stacked: !horizontal, ticks: { precision: 0, color: ink, font, callback: fmt }, grid: { color: grid } },
      [horizontal ? 'y' : 'x']: { stacked: !horizontal, ticks: { color: ink, font }, grid: { display: false } },
    },
  })
  const occ = data.value.occupancy_data
  charts.push(new Chart(occupancyRef.value, {
    type: 'bar',
    data: {
      labels: occ.map((o) => o.name),
      datasets: [
        { label: 'Sold', data: occ.map((o) => o.booked), backgroundColor: css('--curtain'), borderRadius: 4, maxBarThickness: 40 },
        { label: 'Unsold', data: occ.map((o) => o.total_seats - o.booked), backgroundColor: css('--line-strong'), borderRadius: 4, maxBarThickness: 40 },
      ],
    },
    options: base(false),
  }))
  const rev = data.value.revenue_data
  const revOptions = base(true, money)
  revOptions.plugins.legend.display = false
  charts.push(new Chart(revenueRef.value, {
    type: 'bar',
    data: { labels: rev.map((r) => r.name), datasets: [{ label: 'Revenue', data: rev.map((r) => r.revenue), backgroundColor: css('--gold'), borderRadius: 4, maxBarThickness: 28 }] },
    options: revOptions,
  }))
}

onMounted(async () => {
  try {
    const res = await api.get('/admin/summary')
    data.value = res.data
    if (res.data.occupancy_data.length) {
      await nextTick()
      draw()
    }
  } catch (err) {
    error.value = errorMessage(err)
  }
})
onBeforeUnmount(() => charts.forEach((c) => c.destroy()))

const totals = computed(() => {
  if (!data.value) return null
  const sold = data.value.occupancy_data.reduce((n, o) => n + o.booked, 0)
  const seats = data.value.occupancy_data.reduce((n, o) => n + o.total_seats, 0)
  const revenue = data.value.revenue_data.reduce((n, r) => n + r.revenue, 0)
  return { sold, seats, revenue, fill: seats ? Math.round((sold / seats) * 100) : 0 }
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Organizer</p>
        <h1 class="page-title">Sales</h1>
        <p class="page-lead">Confirmed tickets only; cancelled ones are not counted.</p>
      </div>
    </div>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <template v-if="data">
      <div v-if="!data.occupancy_data.length" class="panel empty"><strong>No events yet</strong>Sales appear once you publish an event.</div>
      <template v-else>
        <dl class="tally">
          <div><dt>Tickets sold</dt><dd>{{ totals.sold }}</dd></div>
          <div><dt>Seats filled</dt><dd>{{ totals.fill }}%</dd></div>
          <div><dt>Revenue</dt><dd>{{ money(totals.revenue) }}</dd></div>
        </dl>
        <div class="charts">
          <section class="panel"><h2 class="section-title">Seats by event</h2><div class="chart"><canvas ref="occupancyRef" role="img" aria-label="Sold and unsold seats per event" /></div></section>
          <section class="panel"><h2 class="section-title">Revenue by event</h2><div class="chart"><canvas ref="revenueRef" role="img" aria-label="Revenue per event" /></div></section>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.charts { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr)); }
.chart { position: relative; height: 300px; }
</style>
