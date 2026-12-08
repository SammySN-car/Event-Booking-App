<script setup>
import { onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { dateParts, eventStatus, money } from '@/session'
import SeatMap from './SeatMap.vue'

const blank = () => ({ id: null, name: '', venue: '', date: '', start_time: '', end_time: '', price: 0, total_seats: 50 })
const events = ref([])
const form = ref(null) // null when the form is closed
const error = ref('')
const formError = ref('')
const notice = ref('')
const busy = ref(false)
const loading = ref(true)
const confirmId = ref(null)

async function load() {
  try {
    const { data } = await api.get('/admin/home')
    events.value = data.all_events
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}
onMounted(load)

function openNew() {
  form.value = blank()
  formError.value = ''
}
function openEdit(e) {
  form.value = { id: e.id, name: e.name, venue: e.venue, date: e.date, start_time: e.start_time, end_time: e.end_time, price: e.price, total_seats: e.total_seats }
  formError.value = ''
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function save() {
  busy.value = true
  formError.value = ''
  try {
    const editing = form.value.id
    if (editing) await api.put(`/admin/edit_lot/${form.value.id}`, form.value)
    else await api.post('/admin/add_lot', form.value)
    notice.value = editing ? 'Event updated.' : 'Event published. Its seats are open for booking.'
    form.value = null
    await load()
  } catch (err) {
    formError.value = err.response?.status === 409
      ? 'Some of the seats you are removing are booked. Keep more seats, or cancel those bookings first.'
      : errorMessage(err)
  } finally {
    busy.value = false
  }
}

async function remove(id) {
  error.value = ''
  try {
    await api.delete(`/admin/delete_lot/${id}`)
    notice.value = 'Event deleted.'
    confirmId.value = null
    await load()
  } catch (err) {
    error.value = err.response?.status === 409 ? 'This event has confirmed bookings. Cancel them before deleting it.' : errorMessage(err)
    confirmId.value = null
  }
}
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Organizer</p>
        <h1 class="page-title">My events</h1>
        <p class="page-lead">Seats are laid out in rows of ten, A to Z, up to 260.</p>
      </div>
      <button v-if="!form" class="btn btn-primary" type="button" @click="openNew">New event</button>
    </div>

    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice notice-ok" role="status">{{ notice }}</p>

    <form v-if="form" class="panel event-form" @submit.prevent="save">
      <h2 class="section-title">{{ form.id ? `Edit ${form.name}` : 'New event' }}</h2>
      <p v-if="formError" class="notice notice-error" role="alert">{{ formError }}</p>
      <div class="form-grid">
        <label class="field wide"><span class="field-label">Event name</span><input v-model.trim="form.name" class="input" required /></label>
        <label class="field wide"><span class="field-label">Venue</span><input v-model.trim="form.venue" class="input" required /></label>
        <label class="field"><span class="field-label">Date</span><input v-model="form.date" class="input" type="date" required /></label>
        <label class="field"><span class="field-label">Starts</span><input v-model="form.start_time" class="input" type="time" required /></label>
        <label class="field"><span class="field-label">Ends</span><input v-model="form.end_time" class="input" type="time" required /></label>
        <label class="field"><span class="field-label">Ticket price ($)</span><input v-model.number="form.price" class="input" type="number" min="0" required /></label>
        <label class="field"><span class="field-label">Seats</span><input v-model.number="form.total_seats" class="input" type="number" min="1" max="260" required /></label>
      </div>
      <div class="actions form-actions">
        <button class="btn btn-primary" type="submit" :disabled="busy">{{ busy ? 'Saving…' : form.id ? 'Save changes' : 'Publish event' }}</button>
        <button class="btn btn-secondary" type="button" @click="form = null">Cancel</button>
      </div>
    </form>

    <p v-if="loading" class="muted">Loading events…</p>
    <div v-else-if="!events.length && !form" class="panel empty">
      <strong>No events yet</strong>Publish one and its seating plan is created for you.
    </div>

    <div class="grid">
      <article v-for="e in events" :key="e.id" class="panel event">
        <header>
          <p class="eyebrow">{{ dateParts(e.date).long }} · {{ e.start_time }}–{{ e.end_time }}</p>
          <h2 class="section-title">{{ e.name }}</h2>
          <p class="muted venue">{{ e.venue }}</p>
        </header>
        <div class="stats">
          <span><strong>{{ e.booked }}</strong>/{{ e.total_seats }} sold</span>
          <span><strong>{{ money(e.price * e.booked) }}</strong> taken</span>
          <span v-if="eventStatus(e) !== 'upcoming'" class="tag" :class="eventStatus(e) === 'live' ? 'tag-live' : 'tag-ended'">{{ eventStatus(e) === 'live' ? 'On now' : 'Ended' }}</span>
        </div>
        <div class="fill" role="img" :aria-label="`${e.booked} of ${e.total_seats} seats sold`">
          <span :style="{ width: `${e.total_seats ? (e.booked / e.total_seats) * 100 : 0}%` }" />
        </div>
        <SeatMap :seats="e.seats" readonly compact />
        <div class="actions event-actions">
          <button class="btn btn-secondary btn-sm" type="button" @click="openEdit(e)">Edit</button>
          <template v-if="confirmId === e.id">
            <button class="btn btn-primary btn-sm" type="button" @click="remove(e.id)">Delete for good</button>
            <button class="btn btn-quiet btn-sm" type="button" @click="confirmId = null">Keep</button>
          </template>
          <button v-else class="btn btn-quiet btn-sm" type="button" @click="confirmId = e.id">Delete</button>
        </div>
      </article>
    </div>
  </div>
</template>

<style scoped>
.event-form { margin-bottom: 20px; }
.form-actions { margin-top: 18px; }
.grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); }
.event { display: flex; flex-direction: column; gap: 12px; }
.event .section-title { margin: 0; }
.venue { margin: 0; }
.stats { display: flex; flex-wrap: wrap; align-items: center; gap: 16px; font-size: 14px; color: var(--muted); }
.stats strong { color: var(--ink); font-size: 16px; }
.fill { height: 6px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }
.fill span { display: block; height: 100%; background: var(--curtain); }
.event-actions { margin-top: auto; padding-top: 4px; }
</style>
