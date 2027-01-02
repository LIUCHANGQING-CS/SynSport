<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { api, errorText, label } from './sportsApi'

type CalendarSession = { id: number; title: string; sport: string; venue: string; starts_at: string; ends_at: string; status: string; relation: 'organizer' | 'participant' }
const sessions = ref<CalendarSession[]>([])
const loading = ref(true)
const error = ref('')
const view = ref<'month' | 'week'>('month')
const today = new Date()
const cursor = ref(new Date(today.getFullYear(), today.getMonth(), today.getDate()))
const mytKey = (value: string) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kuala_Lumpur', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(value))
const localKey = (value: Date) => `${value.getFullYear()}-${String(value.getMonth()+1).padStart(2,'0')}-${String(value.getDate()).padStart(2,'0')}`
const dateLabel = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })
const title = computed(() => cursor.value.toLocaleDateString('en-GB', view.value === 'month' ? { month: 'long', year: 'numeric' } : { day: 'numeric', month: 'long', year: 'numeric' }))
const firstDay = computed(() => {
  const base = new Date(cursor.value)
  if (view.value === 'month') base.setDate(1)
  base.setDate(base.getDate() - (base.getDay() + 6) % 7)
  return base
})
const days = computed(() => Array.from({ length: view.value === 'month' ? 42 : 7 }, (_, index) => {
  const day = new Date(firstDay.value)
  day.setDate(day.getDate() + index)
  return { date: day, key: localKey(day), events: sessions.value.filter(item => mytKey(item.starts_at) === localKey(day)) }
}))
const upcoming = computed(() => sessions.value.filter(item => item.status === 'published' && Date.parse(item.starts_at) >= Date.now()).sort((a,b) => Date.parse(a.starts_at) - Date.parse(b.starts_at)).slice(0, 6))
function move(direction: number) {
  const next = new Date(cursor.value)
  if (view.value === 'month') next.setMonth(next.getMonth() + direction)
  else next.setDate(next.getDate() + direction * 7)
  cursor.value = next
}
async function load() {
  loading.value = true; error.value = ''
  try { sessions.value = (await api<{ sessions: CalendarSession[] }>('community/calendar')).sessions }
  catch (cause) { error.value = errorText(cause) }
  finally { loading.value = false }
}
onMounted(load)</script>

<template>
  <section class="activity-calendar" :aria-busy="loading">
    <header class="calendar-toolbar"><div><p class="calendar-eyebrow">Sports workspace / My Activities</p><h1>Sports Calendar</h1><p>Your organised and joined sessions, shown in Malaysia time.</p></div><div class="calendar-actions"><div role="group" aria-label="Calendar view"><button type="button" :aria-pressed="view === 'month'" @click="view = 'month'">Month</button><button type="button" :aria-pressed="view === 'week'" @click="view = 'week'">Week</button></div></div></header>
    <p v-if="error" role="alert" class="notice notice-error">{{ error }} <button type="button" @click="load">Retry</button></p>
    <p v-if="loading" role="status" class="calendar-empty">Loading calendar…</p>
    <template v-else><div class="calendar-panel"><div class="calendar-month-title"><h2><CalendarDays :size="21" />{{ title }}</h2><div><button type="button" @click="move(-1)" aria-label="Previous period"><ChevronLeft :size="18" /></button><button type="button" @click="cursor = new Date()">Today</button><button type="button" @click="move(1)" aria-label="Next period"><ChevronRight :size="18" /></button></div></div><div class="calendar-grid"><div v-for="day in ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']" :key="day" class="calendar-weekday">{{ day }}</div><div v-for="day in days" :key="day.key" class="calendar-day" :class="{ muted: view === 'month' && day.date.getMonth() !== cursor.getMonth(), today: day.key === localKey(today) }"><span>{{ day.date.getDate() }}</span><a v-for="event in day.events" :key="event.id" :href="event.relation === 'organizer' ? '/sports?view=manage&activity=' + event.id : '/sports?view=discover&activity=' + event.id" :class="event.relation" :title="event.title + ' · ' + dateLabel.format(new Date(event.starts_at))">{{ event.title }}</a></div></div></div><div class="calendar-legend"><span><i class="organizer"></i>Organised by you</span><span><i class="participant"></i>Joined</span></div><section class="calendar-upcoming"><h2>Upcoming activities</h2><p v-if="!upcoming.length" class="calendar-empty">No upcoming activities yet. <a href="/sports?view=discover">Discover sessions</a></p><ul v-else><li v-for="event in upcoming" :key="event.id"><div><strong>{{ event.title }}</strong><span>{{ label(event.sport) }} · {{ event.venue }} · {{ dateLabel.format(new Date(event.starts_at)) }} MYT</span></div><a :href="event.relation === 'organizer' ? '/sports?view=manage&activity=' + event.id : '/sports?view=discover&activity=' + event.id">View details</a></li></ul></section></template>
  </section>
</template>

<style scoped>
.activity-calendar{min-width:0}.calendar-toolbar{display:flex;justify-content:space-between;gap:1rem;align-items:end;margin-bottom:1.3rem}.calendar-eyebrow{color:#087756;font-size:.72rem;font-weight:800;letter-spacing:.1em;text-transform:uppercase}.calendar-toolbar h1{font-size:2rem;font-weight:800;letter-spacing:-.04em}.calendar-toolbar p:last-child{color:#607169;font-size:.87rem}.calendar-actions>div,.calendar-month-title>div{display:flex;gap:.2rem;padding:.2rem;border:1px solid #dce7e0;border-radius:.6rem}.calendar-actions button,.calendar-month-title button{padding:.4rem .7rem;border-radius:.4rem;font-size:.8rem;font-weight:700}.calendar-actions button[aria-pressed=true],.calendar-month-title button:hover{background:#087d56;color:white}.calendar-panel{overflow:hidden;border:1px solid #dfe8e1;border-radius:.9rem;background:white;box-shadow:0 3px 14px #1b42300b}.calendar-month-title{display:flex;justify-content:space-between;align-items:center;gap:1rem;padding:1rem 1.2rem}.calendar-month-title h2{display:flex;align-items:center;gap:.55rem;font-size:1.15rem;font-weight:800}.calendar-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr))}.calendar-weekday{padding:.6rem;border-top:1px solid #e5ebe6;background:#f5faf6;color:#64736a;text-align:center;font-size:.72rem;font-weight:800}.calendar-day{min-height:6.8rem;padding:.5rem;border-top:1px solid #e5ebe6;border-right:1px solid #e5ebe6}.calendar-day:nth-child(7n){border-right:0}.calendar-day>span{display:grid;width:1.6rem;height:1.6rem;place-items:center;font-size:.78rem;font-weight:750}.calendar-day.today>span{border-radius:50%;background:#078257;color:white}.calendar-day.muted>span{color:#a4aea7}.calendar-day a{display:block;overflow:hidden;margin-top:.3rem;padding:.24rem .4rem;border-radius:.3rem;font-size:.7rem;font-weight:700;text-overflow:ellipsis;white-space:nowrap}.calendar-day a.organizer,.calendar-legend i.organizer{background:#dff5e9;color:#056a48}.calendar-day a.participant,.calendar-legend i.participant{background:#e1f1ff;color:#176393}.calendar-legend{display:flex;gap:1.1rem;margin:1rem 0;color:#607169;font-size:.75rem}.calendar-legend span{display:flex;align-items:center;gap:.35rem}.calendar-legend i{width:.7rem;height:.7rem;border-radius:.2rem}.calendar-upcoming{margin-top:1.5rem}.calendar-upcoming h2{font-size:1.15rem;font-weight:800}.calendar-upcoming ul{margin-top:.5rem}.calendar-upcoming li{display:flex;justify-content:space-between;align-items:center;gap:1rem;padding:.85rem 0;border-bottom:1px solid #e2eae3}.calendar-upcoming li div{display:grid;gap:.2rem}.calendar-upcoming li span{color:#627269;font-size:.75rem}.calendar-upcoming li a,.calendar-empty a{color:#087756;font-size:.78rem;font-weight:750}.calendar-empty{padding:1rem;color:#627269}@media(max-width:650px){.calendar-day{min-height:4.8rem;padding:.2rem}.calendar-day a{font-size:.55rem;padding:.15rem}.calendar-toolbar{align-items:start;flex-direction:column}.calendar-month-title{padding:.65rem}.calendar-month-title h2{font-size:.95rem}}
</style>
