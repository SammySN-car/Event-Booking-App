<script setup>
import { dateParts } from '@/session'

// A ticket with a tear-off stub; the seat code is the thing you look for at the door.
const props = defineProps({ ticket: { type: Object, required: true }, cancelled: { type: Boolean, default: false } })
const when = dateParts(props.ticket.date)
</script>

<template>
  <article class="ticket" :class="{ void: cancelled }">
    <div class="body">
      <p class="eyebrow">{{ when.long }}<template v-if="ticket.start_time"> · {{ ticket.start_time }}–{{ ticket.end_time }}</template></p>
      <h3 class="name">{{ ticket.event_name }}</h3>
      <p class="venue">{{ ticket.venue }}</p>
      <div class="foot"><slot /></div>
    </div>
    <div class="stub">
      <span class="stub-label">Seat</span>
      <span class="seat-code">{{ ticket.seat }}</span>
      <span class="code">{{ ticket.ticket_id }}</span>
    </div>
  </article>
</template>

<style scoped>
.ticket {
  --notch: 11px;
  display: grid; grid-template-columns: 1fr 112px;
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius);
  /* punch the two half-circles where the stub tears off */
  -webkit-mask: radial-gradient(circle var(--notch) at calc(100% - 112px) 0, #0000 98%, #000) top / 100% 51% no-repeat,
                radial-gradient(circle var(--notch) at calc(100% - 112px) 100%, #0000 98%, #000) bottom / 100% 51% no-repeat;
          mask: radial-gradient(circle var(--notch) at calc(100% - 112px) 0, #0000 98%, #000) top / 100% 51% no-repeat,
                radial-gradient(circle var(--notch) at calc(100% - 112px) 100%, #0000 98%, #000) bottom / 100% 51% no-repeat;
}
.body { padding: 18px 20px; min-width: 0; }
.name { font-family: var(--display); font-weight: 700; font-size: 20px; letter-spacing: -.01em; margin: 0; line-height: 1.15; }
.venue { color: var(--muted); margin: 2px 0 0; }
.foot { margin-top: 14px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.foot:empty { display: none; }
.stub {
  border-left: 2px dashed var(--line-strong);
  background: var(--curtain-soft); color: var(--curtain);
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; padding: 12px 8px;
}
.stub-label { font-family: var(--mono); font-size: 10px; text-transform: uppercase; letter-spacing: .12em; }
.seat-code { font-family: var(--display); font-weight: 800; font-size: 34px; line-height: 1; }
.code { font-family: var(--mono); font-size: 10px; color: var(--muted); margin-top: 6px; word-break: break-all; text-align: center; }
.void { opacity: .6; }
.void .stub { background: var(--surface-2); color: var(--muted); }
.void .seat-code { text-decoration: line-through; }
</style>
