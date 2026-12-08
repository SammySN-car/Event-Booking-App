<script setup>
import { computed } from 'vue'

// The hall from the back: rows curve toward the stage, with an aisle after seat 5.
const props = defineProps({
  seats: { type: Array, required: true },
  modelValue: { type: Object, default: null },
  readonly: { type: Boolean, default: false },
  compact: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])

const rows = computed(() => {
  const byRow = new Map()
  for (const s of props.seats) {
    if (!byRow.has(s.row)) byRow.set(s.row, [])
    byRow.get(s.row).push(s)
  }
  return [...byRow.entries()].map(([row, seats]) => [row, seats.sort((a, b) => a.number - b.number)])
})

// Rows arc around the stage: the ends of a row sit closer to it than the middle.
const lift = (n) => {
  const d = Math.abs(n - 5.5)
  return `${((4.5 * 4.5 - d * d) * (props.compact ? 0.3 : 0.6)).toFixed(1)}px`
}
const pick = (seat) => {
  if (props.readonly || seat.status === 'B') return
  emit('update:modelValue', props.modelValue?.id === seat.id ? null : seat)
}
</script>

<template>
  <div class="hall" :class="{ compact }">
    <div class="stage" aria-hidden="true"><span>Stage</span></div>
    <div class="rows" role="group" aria-label="Seats">
      <div v-for="[row, list] in rows" :key="row" class="row">
        <span class="row-label" aria-hidden="true">{{ row }}</span>
        <div class="seats">
          <component
            :is="readonly ? 'span' : 'button'"
            v-for="seat in list"
            :key="seat.id"
            :type="readonly ? undefined : 'button'"
            class="seat"
            :class="{ taken: seat.status === 'B', picked: modelValue?.id === seat.id, aisle: seat.number === 6 }"
            :style="{ transform: `translateY(${lift(seat.number)})` }"
            :disabled="!readonly && seat.status === 'B'"
            :aria-pressed="readonly ? undefined : modelValue?.id === seat.id"
            :aria-label="`Seat ${seat.row}${seat.number}${seat.status === 'B' ? ', taken' : ''}`"
            @click="pick(seat)"
          >
            <span class="seat-no">{{ seat.number }}</span>
          </component>
        </div>
        <span class="row-label" aria-hidden="true">{{ row }}</span>
      </div>
    </div>
    <p v-if="!compact" class="legend" aria-hidden="true">
      <span><i class="seat key" />Free</span>
      <span><i class="seat key picked" />Your pick</span>
      <span><i class="seat key taken" />Taken</span>
    </p>
  </div>
</template>

<style scoped>
.hall { --s: 30px; overflow-x: auto; padding-bottom: 4px; }
.hall.compact { --s: 16px; }
.stage {
  margin: 0 auto 22px; width: 78%; height: 26px; border-radius: 0 0 50% 50% / 0 0 100% 100%;
  background: var(--ink); color: #fff; display: grid; place-items: center;
  font-family: var(--mono); font-size: 11px; letter-spacing: .3em; text-transform: uppercase;
}
.compact .stage { height: 10px; margin-bottom: 12px; font-size: 0; }
.rows { display: grid; gap: 8px; justify-content: center; padding-bottom: 14px; }
.compact .rows { gap: 4px; padding-bottom: 8px; }
.row { display: flex; align-items: flex-start; gap: 10px; }
.compact .row { gap: 4px; }
.row-label { width: 14px; text-align: center; font-family: var(--mono); font-size: 12px; color: var(--faint); line-height: var(--s); }
.compact .row-label { display: none; }
.seats { display: flex; gap: 5px; }
.compact .seats { gap: 2px; }
.seat {
  width: var(--s); height: var(--s); padding: 0; border-radius: 9px 9px 4px 4px;
  background: var(--surface); border: 1.5px solid var(--line-strong);
  display: grid; place-items: center; cursor: pointer;
  transition: background-color .12s, border-color .12s;
}
.compact .seat { border-radius: 4px 4px 2px 2px; border-width: 1px; }
.seat.aisle { margin-left: calc(var(--s) * .6); }
.seat-no { font-family: var(--mono); font-size: 10px; color: var(--muted); }
.compact .seat-no { display: none; }
button.seat:hover:not(:disabled) { border-color: var(--gold); background: var(--gold-soft); }
.seat.picked { background: var(--gold); border-color: #b9800c; }
.seat.picked .seat-no { color: #3d2a00; font-weight: 700; }
.seat.taken { background: var(--seat-taken); border-color: var(--seat-taken); cursor: not-allowed; }
.seat.taken .seat-no { color: #8f86a0; }
span.seat { cursor: default; }
@media (max-width: 480px) { .hall:not(.compact) { --s: 25px; } .seats { gap: 3px; } .row { gap: 6px; } }
.legend { display: flex; justify-content: center; gap: 18px; margin: 22px 0 0; font-size: 13px; color: var(--muted); }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.key { width: 16px; height: 16px; display: inline-block; cursor: default; border-radius: 5px 5px 2px 2px; }
</style>
