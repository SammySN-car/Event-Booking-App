<script setup>
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { dateParts, eventStatus, money } from '@/session'
import SeatMap from './SeatMap.vue'
import TicketStub from './TicketStub.vue'

const events = ref([])
const query = ref('')
const showPast = ref(false)
const selectedId = ref(null)
const seat = ref(null)
const error = ref('')
const loading = ref(true)
const busy = ref(false)
const booked = ref(null)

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
onMounted(async () => {
  await load()
  // On wide screens, open the first event you can still book so the hall is visible at once.
  if (!selectedId.value && window.matchMedia('(min-width: 901px)').matches) {
    const first = shown.value.find((e) => eventStatus(e) === 'upcoming' && e.available > 0)
    if (first) selectedId.value = first.id
  }
})

const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return events.value.filter((e) =>
    (showPast.value || eventStatus(e) !== 'ended') &&
    (!q || e.name.toLowerCase().includes(q) || e.venue.toLowerCase().includes(q)))
})
const selected = computed(() => events.value.find((e) => e.id === selectedId.value) || null)

function open(event) {
  selectedId.value = event.id
  seat.value = null
  booked.value = null
  error.value = ''
  if (window.matchMedia('(max-width: 900px)').matches) {
    requestAnimationFrame(() => document.getElementById('seat-panel')?.scrollIntoView({ behavior: 'smooth' }))
  }
}

async function book() {
  if (!selected.value || !seat.value) return
  busy.value = true
  error.value = ''
  try {
    const { data } = await api.post(`/user/book/${selected.value.id}`, { event_id: selected.value.id, seat_id: seat.value.id })
    booked.value = {
      event_name: selected.value.name, venue: selected.value.venue, date: selected.value.date,
      start_time: selected.value.start_time, end_time: selected.value.end_time,
      seat: data.seat, ticket_id: data.ticket_id,
    }
    seat.value = null
    await load()
  } catch (err) {
    error.value = errorMessage(err)
    await load()
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">What's on</p>
        <h1 class="page-title">Events</h1>
        <p class="page-lead">Choose a show, then pick your seat in the hall.</p>
      </div>
      <div class="filters">
        <label class="sr-only" for="q">Search events</label>
        <input id="q" v-model="query" class="input" type="search" placeholder="Event or venue" />
        <label class="check"><input v-model="showPast" type="checkbox" /> Show past</label>
      </div>
    </div>

    <div class="layout">
      <section aria-label="Events">
        <p v-if="loading" class="muted">Loading events…</p>
        <div v-else-if="!shown.length" class="panel empty">
          <strong>{{ query ? 'No events match your search' : 'Nothing on right now' }}</strong>
          {{ query ? 'Try a different name or venue.' : 'Check back soon.' }}
        </div>
        <ul v-else class="event-list">
          <li v-for="e in shown" :key="e.id">
            <button type="button" class="event" :class="{ on: e.id === selectedId }" :aria-pressed="e.id === selectedId" @click="open(e)">
              <span class="date">
                <span class="mono">{{ dateParts(e.date).month }}</span>
                <strong>{{ dateParts(e.date).day }}</strong>
                <span class="mono">{{ dateParts(e.date).weekday }}</span>
              </span>
              <span class="info">
                <strong class="name">{{ e.name }}</strong>
                <span class="muted">{{ e.venue }} · {{ e.start_time }}–{{ e.end_time }}</span>
                <span class="meta">
                  <span class="price">{{ money(e.price) }}</span>
                  <span v-if="eventStatus(e) === 'ended'" class="tag tag-ended">Ended</span>
                  <span v-else-if="eventStatus(e) === 'live'" class="tag tag-live">On now · booking closed</span>
                  <span v-else-if="e.available === 0" class="tag tag-cancelled">Sold out</span>
                  <span v-else class="tag">{{ e.available }} of {{ e.total_seats }} left</span>
                </span>
              </span>
            </button>
          </li>
        </ul>
      </section>

      <section id="seat-panel" class="panel seat-panel" aria-live="polite">
        <template v-if="selected">
          <p class="eyebrow">{{ dateParts(selected.date).long }} · {{ selected.start_time }}</p>
          <h2 class="section-title">{{ selected.name }}</h2>
          <p class="muted venue">{{ selected.venue }}</p>

          <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>

          <div v-if="booked" class="done">
            <p class="notice notice-ok" role="status">Booked. Your ticket is also under My tickets.</p>
            <TicketStub :ticket="booked" />
            <button type="button" class="btn btn-secondary btn-sm again" @click="booked = null">Book another seat</button>
          </div>
          <p v-else-if="eventStatus(selected) !== 'upcoming'" class="notice">
            {{ eventStatus(selected) === 'ended' ? 'This event has ended.' : 'This event has started, so booking is closed.' }}
          </p>
          <template v-else>
            <SeatMap v-model="seat" :seats="selected.seats" />
            <div class="checkout">
              <div>
                <span class="muted">{{ seat ? `Seat ${seat.row}${seat.number}` : 'No seat picked' }}</span>
                <strong class="total">{{ money(selected.price) }}</strong>
              </div>
              <button type="button" class="btn btn-primary" :disabled="!seat || busy" @click="book">
                {{ busy ? 'Booking…' : seat ? `Book seat ${seat.row}${seat.number}` : 'Pick a seat' }}
              </button>
            </div>
          </template>
        </template>
        <div v-else class="empty">
          <strong>Pick an event</strong>Its seating plan opens here.
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.filters { display: flex; align-items: center; gap: 12px; flex: 0 1 380px; }
.check { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; color: var(--muted); white-space: nowrap; }
.layout { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 20px; align-items: start; }
.event-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.event {
  width: 100%; text-align: left; display: flex; gap: 16px; padding: 14px;
  background: var(--surface); border: 1.5px solid var(--line); border-radius: var(--radius); cursor: pointer;
}
.event:hover { border-color: var(--line-strong); }
.event.on { border-color: var(--curtain); box-shadow: inset 4px 0 0 var(--curtain); }
.date { flex: 0 0 58px; display: flex; flex-direction: column; align-items: center; justify-content: center; border-right: 1px dashed var(--line-strong); padding-right: 14px; }
.date strong { font-family: var(--display); font-size: 28px; line-height: 1; margin: 2px 0; }
.date .mono { font-size: 11px; text-transform: uppercase; color: var(--muted); }
.info { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.name { font-size: 16px; }
.meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 6px; }
.price { font-weight: 700; }
.seat-panel { position: sticky; top: 84px; }
.venue { margin: -8px 0 18px; }
.checkout { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 22px; padding-top: 16px; border-top: 1px solid var(--line); }
.checkout > div { display: flex; flex-direction: column; }
.total { font-family: var(--display); font-size: 24px; }
.again { margin-top: 14px; }
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; }
  .seat-panel { position: static; }
  .filters { flex-basis: 100%; }
}
</style>
