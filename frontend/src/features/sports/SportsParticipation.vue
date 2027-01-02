<script setup lang="ts">
import { ref, watch } from 'vue'
import { api, errorText, label, type Session } from './sportsApi'

const props = defineProps<{ state: 'confirmed' | 'waitlisted' }>()
type Participation = Session & { participation: 'confirmed' | 'waitlisted'; waitlist_position: number | null; joined_at: string | null }
const activities = ref<Participation[]>([])
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const campusDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })
async function load() {
  loading.value = true
  error.value = ''
  try {
    activities.value = (await api<{ activities: Participation[] }>('sports/activities/my-participation?state=' + props.state)).activities
  } catch (cause) { error.value = errorText(cause) }
  finally { loading.value = false }
}
async function leave(activity: Participation) {
  if (!window.confirm(activity.participation === 'confirmed' ? 'Cancel your RSVP?' : 'Leave the waitlist?')) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await api('sports/activities/' + activity.id + '/rsvp', 'DELETE')
    notice.value = 'Your participation was cancelled.'
    await load()
  } catch (cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}
watch(() => props.state, () => { void load() }, { immediate: true })</script>

<template>
  <section class="participation-page" :aria-busy="loading || busy">
    <header class="console-page-heading"><div><p class="console-eyebrow">My Activities</p><h1>{{ state === 'confirmed' ? 'RSVP & Bookings' : 'Waitlist' }}</h1><p>{{ state === 'confirmed' ? 'Your confirmed places and organiser-reported booking details.' : 'Sessions where you are waiting for an open place.' }}</p></div></header>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }} <button type="button" @click="load">Retry</button></p>
    <p v-if="notice" class="notice notice-success" role="status">{{ notice }}</p>
    <p v-if="loading" role="status">Loading participation…</p>
    <p v-else-if="!activities.length && !error" class="panel mt-5">{{ state === 'confirmed' ? 'You have no confirmed RSVPs yet.' : 'You are not on a waitlist.' }} <a href="/sports?view=discover">Discover sessions</a></p>
    <ul v-else class="mt-5 grid gap-3 lg:grid-cols-2">
      <li v-for="activity in activities" :key="activity.id" class="panel">
        <h2 class="text-xl font-semibold">{{ activity.title }}</h2>
        <p class="mt-2">{{ label(activity.sport) }} · {{ campusDate.format(new Date(activity.starts_at)) }} MYT</p>
        <p class="mt-1">{{ activity.venue }} · {{ activity.location }}</p>
        <p class="mt-1">Organiser: {{ activity.organizer_code }}</p>
        <p class="mt-1">Booking: {{ label(activity.booking) }} (organiser reported)</p>
        <p class="mt-2 font-semibold" role="status">{{ activity.participation === 'confirmed' ? 'RSVP confirmed' : 'Waitlist position #' + activity.waitlist_position }}</p>
        <p v-if="state === 'waitlisted'" class="mt-1 text-sm text-muted">{{ activity.places > 0 ? activity.places + ' open place(s)' : 'Currently full' }} · You will be promoted automatically when a place opens.</p>
        <p v-if="activity.joined_at" class="mt-1 text-sm text-muted">Joined waitlist: {{ campusDate.format(new Date(activity.joined_at)) }} MYT</p>
        <p v-if="activity.status === 'cancelled'" class="mt-1">Session cancelled</p>
        <div class="mt-4 flex flex-wrap gap-2">
          <a v-if="activity.status === 'published'" class="secondary" :href="'/sports?view=discover&activity=' + activity.id">View session</a>
          <button v-if="activity.status === 'published' && Date.parse(activity.starts_at) > Date.now()" type="button" class="secondary" :disabled="busy" @click="leave(activity)">{{ state === 'confirmed' ? 'Cancel RSVP' : 'Leave waitlist' }}</button>
        </div>
      </li>
    </ul>
  </section>
</template>
