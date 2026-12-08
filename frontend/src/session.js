const KEYS = ['token', 'role', 'id', 'file_name']

export function session() {
  return { token: localStorage.getItem('token'), role: localStorage.getItem('role'), id: localStorage.getItem('id') }
}
export function saveSession({ token, role, id }) {
  localStorage.setItem('token', token)
  localStorage.setItem('role', role)
  localStorage.setItem('id', id)
}
export function clearSession() {
  KEYS.forEach((k) => localStorage.removeItem(k))
}
export function homeFor(role) {
  return role === 'organizer' ? '/admin' : '/dashboard'
}

export function eventStatus(event, now = new Date()) {
  const start = new Date(`${event.date}T${event.start_time}:00`)
  const end = new Date(`${event.date}T${event.end_time}:00`)
  if (Number.isNaN(start.getTime())) return 'upcoming'
  if (now >= end) return 'ended'
  if (now >= start) return 'live'
  return 'upcoming'
}

export function dateParts(date) {
  const d = new Date(`${date}T00:00:00`)
  if (Number.isNaN(d.getTime())) return { day: '', month: '', weekday: '', long: date }
  return {
    day: d.getDate(),
    month: d.toLocaleString(undefined, { month: 'short' }),
    weekday: d.toLocaleString(undefined, { weekday: 'short' }),
    long: d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }),
  }
}

export const money = (v) => `$${Number(v || 0).toLocaleString()}`
