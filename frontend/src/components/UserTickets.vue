<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { eventStatus } from '@/session'
import TicketStub from './TicketStub.vue'

const bookings = ref([])
const error = ref('')
const notice = ref('')
const loading = ref(true)
const confirmId = ref(null)
const exportState = ref('idle') // idle | working | ready | failed
const exportUrl = ref('')
let poll = null

async function load() {
  try {
    const { data } = await api.get('/user/home')
    bookings.value = data.all_bookings
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

async function cancel(id) {
  error.value = ''
  try {
    await api.put(`/user/release/${id}`, {})
    notice.value = 'Ticket cancelled. The seat is free for someone else.'
    confirmId.value = null
    await load()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

async function check() {
  const name = localStorage.getItem('file_name')
  if (!name) return
  try {
    const res = await api.get(`/user/export_csv/${name}`, { responseType: 'blob' })
    exportUrl.value = URL.createObjectURL(res.data)
    exportState.value = 'ready'
    stop()
  } catch {
    /* not ready yet */
  }
}
function stop() {
  if (poll) clearInterval(poll)
  poll = null
}
async function startExport() {
  exportState.value = 'working'
  try {
    const { data } = await api.get('/user/export_csv')
    localStorage.setItem('file_name', data.file_name)
    await check()
    if (exportState.value !== 'ready') poll = setInterval(check, 2000)
  } catch {
    exportState.value = 'failed'
  }
}
function doneExport() {
  localStorage.removeItem('file_name')
  if (exportUrl.value) URL.revokeObjectURL(exportUrl.value)
  exportState.value = 'idle'
}

onMounted(load)
onBeforeUnmount(stop)

const upcoming = computed(() => bookings.value.filter((b) => b.status === 'confirmed' && eventStatus(b) !== 'ended'))
const past = computed(() => bookings.value.filter((b) => b.status !== 'confirmed' || eventStatus(b) === 'ended'))
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Wallet</p>
        <h1 class="page-title">My tickets</h1>
        <p class="page-lead">Show the seat on the stub at the door.</p>
      </div>
      <div class="actions">
        <button v-if="exportState === 'idle' || exportState === 'failed'" class="btn btn-secondary" type="button" @click="startExport">Export history (CSV)</button>
        <span v-else-if="exportState === 'working'" class="muted">Preparing your CSV…</span>
        <template v-else>
          <a :href="exportUrl" download="booking-history.csv" class="btn btn-primary">Download CSV</a>
          <button class="btn btn-quiet" type="button" @click="doneExport">Done</button>
        </template>
      </div>
    </div>

    <p v-if="exportState === 'failed'" class="notice notice-error">The export could not start. Try again.</p>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice notice-ok" role="status">{{ notice }}</p>

    <h2 class="section-title">Upcoming</h2>
    <p v-if="loading" class="muted">Loading tickets…</p>
    <div v-else-if="!upcoming.length" class="panel empty">
      <strong>No upcoming tickets</strong>
      <router-link to="/dashboard" class="btn btn-primary" style="margin-top: 12px">Find an event</router-link>
    </div>
    <div v-else class="tickets">
      <TicketStub v-for="b in upcoming" :key="b.id" :ticket="b">
        <span class="tag tag-ok">Confirmed</span>
        <template v-if="confirmId === b.id">
          <span class="muted small">Cancel this ticket?</span>
          <button class="btn btn-primary btn-sm" type="button" @click="cancel(b.id)">Yes, cancel</button>
          <button class="btn btn-secondary btn-sm" type="button" @click="confirmId = null">Keep it</button>
        </template>
        <button v-else class="btn btn-quiet btn-sm" type="button" @click="confirmId = b.id">Cancel ticket</button>
      </TicketStub>
    </div>

    <template v-if="past.length">
      <h2 class="section-title past-title">Past and cancelled</h2>
      <div class="panel table-wrap">
        <table class="table">
          <thead><tr><th>Event</th><th>Date</th><th>Seat</th><th>Ticket</th><th>Status</th></tr></thead>
          <tbody>
            <tr v-for="b in past" :key="b.id">
              <td><strong>{{ b.event_name }}</strong><br /><span class="muted">{{ b.venue }}</span></td>
              <td class="mono">{{ b.date }}</td>
              <td class="mono">{{ b.seat }}</td>
              <td class="mono">{{ b.ticket_id }}</td>
              <td><span class="tag" :class="b.status === 'cancelled' ? 'tag-cancelled' : 'tag-ended'">{{ b.status === 'cancelled' ? 'Cancelled' : 'Past' }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>

<style scoped>
.tickets { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 420px), 1fr)); }
.past-title { margin-top: 32px; }
.small { font-size: 13px; }
</style>
