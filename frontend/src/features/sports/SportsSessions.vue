<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { api, bookings, errorText, label, skills, sports, weekdays, type Profile, type Session } from './sportsApi'

const props = defineProps<{ mine: boolean }>()
const requestedActivity = Number(new URLSearchParams(location.search).get('activity'))
const blankFilters = () => ({ q: '', sport: '', skill: '', day: '', after: '', before: '', time_from: '', time_until: '', preferred: false })
const initialFilters = { ...blankFilters(), q: new URLSearchParams(location.search).get('q') || '' }
const filters = ref(initialFilters)
const applied = ref({ ...initialFilters })
const list = ref<Session[]>([])
const selected = ref<Session>()
const roster = ref<{ account_code: string; display_name: string | null }[] | null>(null)
const waitlist = ref<{ account_code: string; display_name: string | null }[] | null>(null)
const rsvp = ref<{ status: 'none' | 'confirmed' | 'waitlisted'; position: number | null }>()
const organizer = ref<Profile | null>(null)
const organizerMessage = ref('')
const editing = ref<number | 'new'>()
const cancelDialog = ref<HTMLDialogElement>()
const cancelButton = ref<HTMLButtonElement>()
const detailHeading = ref<HTMLElement>()
const editorHeading = ref<HTMLElement>()
const busy = ref(false)
const error = ref('')
const message = ref('')
const hasMore = ref(false)
const offset = ref(0)

const blank = (): Pick<Session, 'title' | 'sport' | 'skill' | 'starts_at' | 'ends_at' | 'venue' | 'location' | 'booking' | 'capacity' | 'rules'> => ({
  title: '', sport: 'badminton', skill: 'all', starts_at: '', ends_at: '', venue: '',
  location: '', booking: 'unconfirmed', capacity: 4, rules: '',
})
const draft = ref(blank())
const title = computed(() => props.mine ? 'My sessions' : 'Discover sessions')
const currentTime = ref(Date.now())
const campusDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })

function asMalaysiaInput(value: string) {
  return new Date(Date.parse(value) + 8 * 60 * 60 * 1000).toISOString().slice(0, 16)
}

function withCampusOffset(value: string) {
  return value ? value + ':00+08:00' : ''
}

async function run(task: () => Promise<void>) {
  busy.value = true
  error.value = ''
  message.value = ''
  try {
    await task()
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}

async function load(next = false) {
  const query = new URLSearchParams({ mine: String(props.mine), offset: String(next ? offset.value : 0) })
  if (!props.mine) {
    for (const [key, value] of Object.entries(applied.value)) {
      if (value) query.set(key, key === 'after' || key === 'before' ? withCampusOffset(String(value)) : String(value))
    }
  }
  const result = await api<{ activities: Session[]; has_more: boolean }>('sports/activities?' + query)
  list.value = next ? [...list.value, ...result.activities] : result.activities
  offset.value = list.value.length
  hasMore.value = result.has_more
  if (!next && !props.mine && Number.isSafeInteger(requestedActivity) && requestedActivity > 0) {
    selected.value = await api<Session>('sports/activities/' + requestedActivity)
    rsvp.value = selected.value.owned ? undefined : await api<NonNullable<typeof rsvp.value>>('sports/activities/' + requestedActivity + '/rsvp')
    await nextTick()
    detailHeading.value?.focus()
  }
}

function apply(reset = false) {
  if (reset) filters.value = blankFilters()
  if (filters.value.time_from && filters.value.time_until && filters.value.time_from >= filters.value.time_until) {
    error.value = 'End of time range must be after its start.'
    return
  }
  error.value = ''
  applied.value = { ...filters.value }
  selected.value = undefined
  list.value = []
  hasMore.value = false
  void run(load)
}

function open(session: Session) {
  void run(async () => {
    selected.value = await api<Session>('sports/activities/' + session.id)
    currentTime.value = Date.now()
    organizer.value = null
    organizerMessage.value = ''
    roster.value = null
    waitlist.value = null
    rsvp.value = selected.value.owned ? undefined : await api<NonNullable<typeof rsvp.value>>('sports/activities/' + session.id + '/rsvp')
    editing.value = undefined
    await nextTick()
    detailHeading.value?.focus()
  })
}

async function edit(session?: Session) {
  message.value = ''
  error.value = ''
  if (!session) {
    selected.value = undefined
    draft.value = blank()
  } else {
    const { title, sport, skill, starts_at, ends_at, venue, location, booking, capacity, rules } = session
    draft.value = { title, sport, skill, starts_at: asMalaysiaInput(starts_at), ends_at: asMalaysiaInput(ends_at),
      venue, location, booking, capacity, rules }
  }
  editing.value = session?.id ?? 'new'
  await nextTick()
  editorHeading.value?.focus()
}

function save() {
  error.value = ''
  const start = Date.parse(withCampusOffset(draft.value.starts_at))
  const end = Date.parse(withCampusOffset(draft.value.ends_at))
  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
    error.value = 'End time must be after the start time.'
    return
  }
  if (start <= Date.now()) {
    error.value = 'Choose a future start time.'
    return
  }
  void run(async () => {
    const creating = editing.value === 'new'
    selected.value = await api<Session>(creating ? 'sports/activities' : 'sports/activities/' + editing.value,
      creating ? 'POST' : 'PUT', {
        ...draft.value,
        starts_at: withCampusOffset(draft.value.starts_at),
        ends_at: withCampusOffset(draft.value.ends_at),
      })
    editing.value = undefined
    await load()
    message.value = creating ? 'Draft created. Publish it when you are ready.' : 'Session changes saved.'
    await nextTick()
    detailHeading.value?.focus()
  })
}

function openCancel() {
  cancelDialog.value?.showModal()
}
function closeCancel() {
  if (cancelDialog.value?.open) cancelDialog.value.close()
  cancelButton.value?.focus({ preventScroll: true })
}

function transition(action: 'publish' | 'cancel') {
  if (!selected.value) return
  const id = selected.value.id
  if (action === 'cancel') closeCancel()
  void run(async () => {
    selected.value = await api<Session>('sports/activities/' + id + '/' + action, 'POST',
      action === 'cancel' ? { confirm: true } : undefined)
    await load()
    message.value = action === 'publish' ? 'Session published.' : 'Session cancelled.'
    await nextTick()
    detailHeading.value?.focus()
  })
}

function loadRoster(id: number) {
  void run(async () => {
    roster.value = (await api<{ participants: NonNullable<typeof roster.value> }>(
      'sports/activities/' + id + '/participants')).participants
    waitlist.value = (await api<{ waitlist: NonNullable<typeof waitlist.value> }>(
      'sports/activities/' + id + '/waitlist')).waitlist
  })
}

function changeRsvp(join: boolean) {
  if (!selected.value) return
  const id = selected.value.id
  void run(async () => {
    rsvp.value = await api<NonNullable<typeof rsvp.value>>('sports/activities/' + id + '/rsvp', join ? 'POST' : 'DELETE')
    selected.value = await api<Session>('sports/activities/' + id)
    await load()
    message.value = join ? (rsvp.value.status === 'confirmed' ? 'You are confirmed for this session.' : 'You joined the waitlist.') : 'You left this session.'
  })
}

function loadOrganizer(code: string) {
  organizer.value = null
  organizerMessage.value = ''
  void run(async () => {
    try {
      organizer.value = (await api<{ profile: Profile }>('sports/profiles/' + code)).profile
    } catch (cause) {
      organizerMessage.value = errorText(cause)
    }
  })
}

watch(() => props.mine, () => {
  editing.value = undefined
  apply(true)
}, { immediate: true })
</script>

<template>
  <section :aria-busy="busy">
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#c9d2ca] pb-5">
      <div><p class="text-xs font-bold uppercase tracking-[.12em] text-[#306f66]">Sports workspace / {{ mine ? 'Organisation' : 'Discovery' }}</p><h1 class="mt-2 text-3xl font-bold tracking-tight">{{ title }}</h1></div>
      <button v-if="mine" type="button" class="primary" :disabled="busy" @click="edit()">Create session</button>
    </div>
    <p v-if="error" role="alert" class="notice notice-error">{{ error }}</p>
    <p v-if="message" role="status" class="notice notice-success">{{ message }}</p>

    <form v-if="!mine" class="panel mt-5" @submit.prevent="apply()">
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <label>Search title or venue <input v-model="filters.q" type="search" class="field" maxlength="120"></label>
        <label>Sport <select v-model="filters.sport" class="field capitalize">
          <option value="">All sports</option>
          <option v-for="sport in sports" :key="sport" :value="sport">{{ label(sport) }}</option>
        </select></label>
        <label>Skill level <select v-model="filters.skill" class="field capitalize">
          <option value="">Any skill requirement</option>
          <option value="all">All levels welcome</option>
          <option v-for="skill in skills" :key="skill" :value="skill">{{ skill }}</option>
        </select></label>
        <label>Session date <input v-model="filters.day" type="date" class="field"></label>
        <label>Starts on or after (MYT) <input v-model="filters.after" type="datetime-local" class="field"></label>
        <label>Starts before (MYT) <input v-model="filters.before" type="datetime-local" class="field"></label>
        <label>Time from (MYT) <input v-model="filters.time_from" type="time" class="field"></label>
        <label>Time until (MYT) <input v-model="filters.time_until" type="time" class="field"></label>
      </div>
      <label class="mt-4 flex items-center gap-2">
        <input v-model="filters.preferred" type="checkbox"> Only my preferred sports
      </label>
      <div class="mt-4 flex flex-wrap gap-2">
        <button class="primary" :disabled="busy">Apply filters</button>
        <button class="secondary" type="button" :disabled="busy" @click="apply(true)">Reset</button>
      </div>
    </form>

    <form v-if="editing !== undefined" class="panel mt-5 grid gap-4" @submit.prevent="save">
      <div><p class="text-xs font-bold uppercase tracking-[.12em] text-[#306f66]">{{ editing === 'new' ? 'Create a draft' : 'Update details' }}</p><h2 ref="editorHeading" tabindex="-1" class="mt-1 text-xl font-semibold">{{ editing === 'new' ? 'New session' : 'Edit session' }}</h2><p class="mt-1 text-sm text-muted">Times are in Malaysia time (MYT). Venue booking status is reported by the organiser.</p></div>
      <fieldset class="grid min-w-0 gap-4 sm:grid-cols-2" :disabled="busy">
        <label>Title <input v-model="draft.title" class="field" required maxlength="120"></label>
        <label>Sport <select v-model="draft.sport" class="field capitalize">
          <option v-for="sport in sports" :key="sport" :value="sport">{{ label(sport) }}</option>
        </select></label>
        <label>Starts (MYT) <input v-model="draft.starts_at" class="field" type="datetime-local" required></label>
        <label>Ends (MYT) <input v-model="draft.ends_at" class="field" type="datetime-local" required></label>
        <label>Venue <input v-model="draft.venue" class="field" required maxlength="120"></label>
        <label>Location or meeting point <input v-model="draft.location" class="field" required maxlength="240"></label>
        <label>Skill requirement <select v-model="draft.skill" class="field capitalize">
          <option value="all">All levels welcome</option>
          <option v-for="skill in skills" :key="skill" :value="skill">{{ skill }}</option>
        </select></label>
        <label>Booking status (organizer-reported) <select v-model="draft.booking" class="field capitalize">
          <option v-for="booking in bookings" :key="booking" :value="booking">{{ label(booking) }}</option>
        </select></label>
        <label>Participant capacity <input v-model.number="draft.capacity" class="field" type="number" min="1" max="100" required></label>
        <label class="sm:col-span-2">Rules and requirements <textarea v-model="draft.rules" class="field py-2" rows="3" maxlength="2000"></textarea></label>
      </fieldset>
      <div class="flex flex-wrap gap-2">
        <button class="primary" :disabled="busy">{{ editing === 'new' ? 'Save draft' : 'Save changes' }}</button>
        <button type="button" class="secondary" :disabled="busy" @click="editing = undefined">Discard changes</button>
      </div>
    </form>

    <section v-if="selected && editing === undefined" class="panel mt-5" aria-labelledby="session-detail-title">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 id="session-detail-title" ref="detailHeading" tabindex="-1" class="text-xl font-semibold">{{ selected.title }}</h2>
        <button type="button" class="secondary" :disabled="busy" @click="selected = undefined">Close details</button>
      </div>
      <dl class="mt-4 grid gap-3 sm:grid-cols-2">
        <div><dt class="font-semibold">Status</dt><dd><span class="session-status" :class="`status-${selected.status}`">{{ selected.status }}</span></dd></div>
        <div><dt class="font-semibold">Sport and skill</dt><dd class="capitalize">{{ label(selected.sport) }} · {{ selected.skill === 'all' ? 'All levels' : selected.skill }}</dd></div>
        <div><dt class="font-semibold">Starts (MYT)</dt><dd>{{ campusDate.format(new Date(selected.starts_at)) }}</dd></div>
        <div><dt class="font-semibold">Ends (MYT)</dt><dd>{{ campusDate.format(new Date(selected.ends_at)) }}</dd></div>
        <div><dt class="font-semibold">Venue</dt><dd>{{ selected.venue }} · {{ selected.location }}</dd></div>
        <div><dt class="font-semibold">Booking (organizer-reported)</dt><dd class="capitalize">{{ label(selected.booking) }}</dd></div>
        <div><dt class="font-semibold">Capacity</dt><dd>{{ selected.participant_count }} / {{ selected.capacity }} confirmed · {{ selected.places }} open (excluding organiser)</dd></div>
        <div><dt class="font-semibold">Organizer</dt><dd><span>{{ selected.organizer_code }}</span> · <button type="button" class="text-link" :disabled="busy" @click="loadOrganizer(selected.organizer_code)">View organizer profile</button></dd></div>
      </dl>
      <p v-if="organizerMessage" role="status" class="mt-3 text-muted">{{ organizerMessage }}</p>
      <div v-if="organizer" class="mt-3 border border-rule p-3">
        <div class="flex items-center gap-3"><img v-if="organizer.avatar_url" :src="organizer.avatar_url" alt="" class="h-10 w-10 rounded-full object-cover"><p class="font-semibold">{{ organizer.display_name }}</p></div>
        <ul v-if="organizer.preferences.length" class="mt-2 flex flex-wrap gap-3">
          <li v-for="item in organizer.preferences" :key="item.sport" class="capitalize">{{ label(item.sport) }} · {{ item.skill }}</li>
        </ul>
        <ul v-if="organizer.availability.length" class="mt-2">
          <li v-for="slot in organizer.availability" :key="slot.weekday + slot.start">{{ weekdays[slot.weekday] }} · {{ slot.start }}–{{ slot.end }} MYT</li>
        </ul>
        <div v-if="organizer.contact_email || organizer.contact_phone" class="mt-3 border-t border-rule pt-3 text-sm">
          <p class="font-semibold">Shared contact details</p>
          <p v-if="organizer.contact_email" class="mt-1">Email: {{ organizer.contact_email }}</p>
          <p v-if="organizer.contact_phone" class="mt-1">Phone: {{ organizer.contact_phone }}</p>
        </div>
      </div>
      <div v-if="selected.rules" class="mt-4">
        <h3 class="font-semibold">Rules and requirements</h3>
        <p class="whitespace-pre-wrap">{{ selected.rules }}</p>
      </div>
      <div v-if="selected.match?.reasons.length" class="mt-4 text-sm text-[#306f66]">Recommended: {{ selected.match.reasons.join(' · ') }}</div>
      <div v-if="!selected.owned && selected.status === 'published' && rsvp" class="mt-5">
        <p v-if="Date.parse(selected.starts_at) <= currentTime" role="status">RSVP changes are closed for this session.</p>
        <p v-if="rsvp.status === 'confirmed'" role="status">Your RSVP is confirmed.</p>
        <p v-else-if="rsvp.status === 'waitlisted'" role="status">You are #{{ rsvp.position }} on the waitlist.</p>
        <button v-if="rsvp.status === 'none' && Date.parse(selected.starts_at) > currentTime" type="button" class="primary mt-2" :disabled="busy" @click="changeRsvp(true)">{{ selected.places ? 'Join session' : 'Join waitlist' }}</button>
        <button v-else-if="Date.parse(selected.starts_at) > currentTime" type="button" class="secondary mt-2" :disabled="busy" @click="changeRsvp(false)">{{ rsvp.status === 'confirmed' ? 'Cancel RSVP' : 'Leave waitlist' }}</button>
      </div>
      <a v-if="selected.status === 'published' && (selected.owned || rsvp?.status === 'confirmed')" class="secondary mt-5 inline-flex" :href="'/messages?view=groups&session=' + selected.id">Open session group chat</a>
      <div v-if="selected.owned" class="mt-5 flex flex-wrap gap-2">
        <button v-if="selected.status === 'draft'" type="button" class="primary" :disabled="busy" @click="transition('publish')">Publish</button>
        <button v-if="selected.status !== 'cancelled'" type="button" class="secondary" :disabled="busy" @click="edit(selected)">Edit</button>
        <button v-if="selected.status !== 'cancelled'" ref="cancelButton" type="button" class="secondary" :disabled="busy" @click="openCancel">Cancel session</button>
        <button type="button" class="secondary" :disabled="busy" @click="loadRoster(selected.id)">View participants</button>
      </div>
      <dialog ref="cancelDialog" class="session-dialog" aria-labelledby="cancel-title" aria-describedby="cancel-description" @close="cancelButton?.focus({ preventScroll: true })">
        <h3 id="cancel-title" class="text-xl font-bold">Cancel this session?</h3>
        <p id="cancel-description" class="mt-3 text-[#46574e]">This removes the session from discovery. A cancelled session cannot be edited or published again.</p>
        <div class="mt-6 flex flex-wrap justify-end gap-2">
          <button type="button" class="secondary" @click="closeCancel">Keep session</button>
          <button type="button" class="primary" :disabled="busy" @click="transition('cancel')">Confirm cancellation</button>
        </div>
      </dialog>
      <div v-if="roster" class="mt-4">
        <h3 class="font-semibold">Confirmed participants</h3>
        <p v-if="!roster.length" class="text-muted">No confirmed participants.</p>
        <ul v-else class="mt-2 list-inside list-disc">
          <li v-for="person in roster" :key="person.account_code">{{ person.display_name ?? person.account_code }}</li>
        </ul>
      </div>
      <div v-if="waitlist" class="mt-4">
        <h3 class="font-semibold">Waitlist</h3>
        <p v-if="!waitlist.length" class="text-muted">No one is waiting.</p>
        <ol v-else class="mt-2 list-inside list-decimal">
          <li v-for="person in waitlist" :key="person.account_code">{{ person.display_name ?? person.account_code }}</li>
        </ol>
      </div>
    </section>

    <p v-if="busy" role="status" class="mt-5 text-muted">Loading…</p>
    <p v-else-if="!list.length && !error" class="panel mt-5">
      {{ mine ? 'You have no sports sessions yet.' : 'No upcoming sessions match these filters.' }}
    </p>
    <ul v-if="list.length" class="mt-5 grid gap-3 lg:grid-cols-2">
      <li v-for="session in list" :key="session.id" class="flex min-w-0 flex-col border border-[#c9d2ca] bg-[#f8f7f3] p-5">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div><p class="text-xs font-bold uppercase tracking-[.1em] text-[#306f66]">{{ label(session.sport) }} · {{ session.skill === 'all' ? 'All levels' : session.skill }}</p><h2 class="mt-2 text-xl font-bold tracking-tight">{{ session.title }}</h2></div>
          <span class="session-status" :class="`status-${session.status}`">{{ session.status }}</span>
        </div>
        <dl class="mt-4 grid gap-2 text-sm sm:grid-cols-2">
          <div><dt class="text-[#52615a]">Starts</dt><dd class="font-semibold">{{ campusDate.format(new Date(session.starts_at)) }} MYT</dd></div>
          <div><dt class="text-[#52615a]">Venue</dt><dd class="font-semibold">{{ session.venue }} · {{ session.location }}</dd></div>
          <div><dt class="text-[#52615a]">Capacity</dt><dd>{{ session.participant_count }} / {{ session.capacity }} confirmed · {{ session.places }} open</dd></div>
          <div><dt class="text-[#52615a]">Organizer</dt><dd>{{ session.organizer_code }}</dd></div>
          <div><dt class="text-[#52615a]">Booking</dt><dd class="capitalize">{{ label(session.booking) }} · organiser reported</dd></div>
        </dl>
        <p v-if="!mine && session.match?.reasons.length" class="mt-3 text-sm text-[#306f66]">Recommended: {{ session.match.reasons.join(' · ') }}</p>
        <button type="button" class="secondary mt-5 self-start" :disabled="busy" @click="open(session)">View details</button>
      </li>
    </ul>
    <button v-if="hasMore" type="button" class="secondary mt-4" :disabled="busy" @click="run(() => load(true))">Load more</button>
  </section>
</template>

<style scoped>
.session-status { display: inline-flex; min-height: 1.6rem; align-items: center; padding: .2rem .55rem; border: 1px solid currentColor; font-size: .72rem; font-weight: 750; letter-spacing: .04em; text-transform: uppercase; white-space: nowrap; }
.status-draft { color: #5c625b; }.status-published { color: #126d60; }.status-cancelled { color: #865145; }
.session-dialog { position: fixed; width: min(calc(100% - 2rem), 29rem); max-height: calc(100dvh - 2rem); margin: auto; padding: 1.5rem; border: 1px solid #9bada1; border-radius: 0; background: #f8f7f3; color: #17211e; }
.session-dialog::backdrop { background: rgb(16 32 26 / 60%); }
</style>
