<script setup>
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'

const bookings = ref([])
const error = ref('')
const notice = ref('')
const loading = ref(true)
const status = ref('confirmed')
const query = ref('')
const confirmId = ref(null)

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
onMounted(load)

async function cancel(id) {
  try {
    await api.put(`/user/release/${id}`, {})
    notice.value = 'Booking cancelled and the seat released.'
    confirmId.value = null
    await load()
  } catch (err) {
    error.value = errorMessage(err)
  }
}

const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return bookings.value.filter((b) =>
    (status.value === 'all' || b.status === status.value) &&
    (!q || [b.event_name, b.user_name, b.ticket_id, b.seat].some((v) => String(v || '').toLowerCase().includes(q))))
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Organizer</p>
        <h1 class="page-title">Bookings</h1>
        <p class="page-lead">Every ticket sold for your events.</p>
      </div>
    </div>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice notice-ok" role="status">{{ notice }}</p>

    <div class="panel">
      <div class="toolbar">
        <div class="seg" role="group" aria-label="Status">
          <button v-for="s in ['confirmed', 'cancelled', 'all']" :key="s" type="button" :class="{ on: status === s }" :aria-pressed="status === s" @click="status = s">
            {{ s[0].toUpperCase() + s.slice(1) }}
          </button>
        </div>
        <label class="sr-only" for="bq">Search bookings</label>
        <input id="bq" v-model="query" class="input search" type="search" placeholder="Event, name, ticket or seat" />
      </div>
      <p v-if="loading" class="muted">Loading bookings…</p>
      <div v-else-if="!shown.length" class="empty"><strong>No bookings here</strong></div>
      <div v-else class="table-wrap">
        <table class="table">
          <thead><tr><th>Ticket</th><th>Guest</th><th>Event</th><th>Seat</th><th>Booked</th><th>Status</th><th /></tr></thead>
          <tbody>
            <tr v-for="b in shown" :key="b.id">
              <td class="mono">{{ b.ticket_id }}</td>
              <td>{{ b.user_name || `User ${b.user_id}` }}</td>
              <td><strong>{{ b.event_name }}</strong><br /><span class="muted mono">{{ b.date }}</span></td>
              <td class="mono">{{ b.seat }}</td>
              <td class="mono muted">{{ b.booking_timestamp }}</td>
              <td><span class="tag" :class="b.status === 'confirmed' ? 'tag-ok' : 'tag-cancelled'">{{ b.status }}</span></td>
              <td class="act">
                <template v-if="b.status === 'confirmed'">
                  <template v-if="confirmId === b.id">
                    <button class="btn btn-primary btn-sm" type="button" @click="cancel(b.id)">Cancel it</button>
                    <button class="btn btn-quiet btn-sm" type="button" @click="confirmId = null">Keep</button>
                  </template>
                  <button v-else class="btn btn-quiet btn-sm" type="button" @click="confirmId = b.id">Cancel</button>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.toolbar { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.search { max-width: 320px; }
.seg { display: inline-flex; border: 1px solid var(--line-strong); border-radius: 999px; padding: 3px; }
.seg button { border: 0; background: none; padding: 6px 14px; border-radius: 999px; cursor: pointer; font-weight: 600; font-size: 13px; color: var(--muted); }
.seg button.on { background: var(--ink); color: #fff; }
.act { white-space: nowrap; text-align: right; }
</style>
