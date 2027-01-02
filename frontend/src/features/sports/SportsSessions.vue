<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { CalendarDays, Check, ChevronRight, Clock3, LayoutGrid, List, MapPin, Pencil, Plus, QrCode, Search, Trophy, Users } from 'lucide-vue-next'
import QRCode from 'qrcode'
import { api, bookings, errorText, label, skills, sports, weekdays, type Profile, type Session } from './sportsApi'
import CampusMapTwin from './CampusMapTwin.vue'

const props = defineProps<{ mine: boolean }>()
const requestedActivity = Number(new URLSearchParams(location.search).get('activity'))
const attendanceFocus = props.mine && requestedActivity > 0 && new URLSearchParams(location.search).get('attendance') === '1'
const blankFilters = () => ({ q: '', sport: '', skill: '', day: '', after: '', before: '', time_from: '', time_until: '', preferred: false })
const initialFilters = { ...blankFilters(), q: new URLSearchParams(location.search).get('q') || '' }
const filters = ref(initialFilters)
const advancedOpen = ref(false)
const advancedActive = computed(() => Boolean(filters.value.day || filters.value.after || filters.value.before || filters.value.time_from || filters.value.time_until || filters.value.preferred))
const discoveryView = ref<'list' | 'cards'>('list')
const sortOrder = ref<'asc' | 'desc' | 'match'>('asc')
const featuredSports = ['badminton', 'basketball', 'football', 'volleyball', 'table-tennis'] as const
const applied = ref({ ...initialFilters })
const list = ref<Session[]>([])
const mineFilter = ref<'all' | 'published' | 'draft' | 'completed' | 'cancelled'>('all')
const mineSearch = ref('')
const mineSort = ref<'soonest' | 'latest' | 'title'>('soonest')
const mineSummary = ref({ organized: 0, confirmed: 0, waitlisted: 0, completed: 0 })
const mineSummaryError = ref(false)
const filteredMine = computed(() => list.value.filter(session => {
  const matchesStatus = mineFilter.value === 'all' || (mineFilter.value === 'completed'
    ? session.status === 'published' && Date.parse(session.ends_at) <= Date.now()
    : session.status === mineFilter.value && (mineFilter.value !== 'published' || Date.parse(session.ends_at) > Date.now()))
  const query = mineSearch.value.trim().toLocaleLowerCase()
  return matchesStatus && (!query || [session.title, session.sport, session.venue].some(value => value.toLocaleLowerCase().includes(query)))
}).sort((a,b) => mineSort.value === 'title' ? a.title.localeCompare(b.title) : mineSort.value === 'latest' ? Date.parse(b.starts_at)-Date.parse(a.starts_at) : Date.parse(a.starts_at)-Date.parse(b.starts_at)))
const mineCount = (filter: 'all' | 'published' | 'draft' | 'completed' | 'cancelled') => filter === 'all' ? list.value.length : list.value.filter(session => filter === 'completed'
  ? session.status === 'published' && Date.parse(session.ends_at) <= Date.now()
  : session.status === filter && (filter !== 'published' || Date.parse(session.ends_at) > Date.now())).length
const selected = ref<Session>()
const roster = ref<{ account_code: string; display_name: string | null }[] | null>(null)
const waitlist = ref<{ account_code: string; display_name: string | null }[] | null>(null)
type AttendanceRow = { account_code: string; display_name: string | null; attendance: 'pending' | 'present' | 'absent'; dispute_status: 'none' | 'open' | 'resolved'; dispute_note: string }
const attendance = ref<AttendanceRow[] | null>(null)
const attendanceReason = ref<Record<string, string>>({})
const qrCheckin = ref<{ code: string; expires_at: string; image: string } | null>(null)
const checkinInput = ref(new URLSearchParams(location.search).get('checkin') || '')
const checkinMessage = ref('')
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

const blank = (): Pick<Session, 'title' | 'sport' | 'skill' | 'starts_at' | 'ends_at' | 'venue' | 'location' | 'booking' | 'capacity' | 'rules' | 'map_x' | 'map_y'> => ({
  title: '', sport: 'badminton', skill: 'all', starts_at: '', ends_at: '', venue: '',
  location: '', booking: 'unconfirmed', capacity: 4, rules: '', map_x: null, map_y: null,
})
const draft = ref(blank())
function applyLandmark(landmark: { name: string; location: string; x: number; y: number }) {
  draft.value.map_x = landmark.x
  draft.value.map_y = landmark.y
  if (!draft.value.venue.trim()) draft.value.venue = landmark.name
  if (!draft.value.location.trim()) draft.value.location = landmark.location
}
const title = computed(() => props.mine ? 'My sessions' : 'Discover sessions')
const currentTime = ref(Date.now())
const campusDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })
const sportSymbols: Record<string, string> = { badminton: '🏸', basketball: '🏀', football: '⚽', volleyball: '🏐', tennis: '🎾', running: '🏃', 'table-tennis': '🏓' }
function participationLabel(session: Session) {
  return session.participation === 'confirmed' ? 'Joined' : session.participation === 'waitlisted' ? 'Waitlisted' : session.participation === 'organizer' ? 'Organiser' : 'Not joined'
}
function attendanceLabel(session: Session) {
  return session.participation === 'organizer' ? 'Manage in My Sessions' : session.participation !== 'confirmed' ? '—' : session.attendance === 'present' ? 'Completed' : session.attendance === 'absent' ? 'Absent' : 'Not recorded'
}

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
  const query = new URLSearchParams({ mine: String(props.mine), offset: String(next ? offset.value : 0), limit: props.mine ? '100' : '30' })
  if (!props.mine) {
    query.set('sort', sortOrder.value)
    for (const [key, value] of Object.entries(applied.value)) {
      if (value) query.set(key, key === 'after' || key === 'before' ? withCampusOffset(String(value)) : String(value))
    }
  }
  const result = await api<{ activities: Session[]; has_more: boolean }>('sports/activities?' + query)
  list.value = next ? [...list.value, ...result.activities] : result.activities
  offset.value = list.value.length
  hasMore.value = result.has_more
  if (props.mine && !next) {
    mineSummaryError.value = false
    try {
      const stats = await api<{ organized: number; joined: number; waitlisted: number; completed: number }>('community/statistics')
      mineSummary.value = { organized: stats.organized, confirmed: stats.joined, waitlisted: stats.waitlisted, completed: stats.completed }
    } catch { mineSummaryError.value = true }
  }
  if (!next && Number.isSafeInteger(requestedActivity) && requestedActivity > 0) {
    selected.value = await api<Session>('sports/activities/' + requestedActivity)
    rsvp.value = selected.value.owned ? undefined : await api<NonNullable<typeof rsvp.value>>('sports/activities/' + requestedActivity + '/rsvp')
    if (props.mine && selected.value.owned && new URLSearchParams(location.search).get('attendance') === '1') {
      attendance.value = (await api<{ participants: AttendanceRow[] }>('sports/activities/' + requestedActivity + '/attendance')).participants
    }
    await nextTick()
    detailHeading.value?.focus()
  }
}

function chooseSport(value: string) {
  filters.value.sport = value
  apply()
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
    attendance.value = null
    qrCheckin.value = null
    checkinMessage.value = ''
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
    const { title, sport, skill, starts_at, ends_at, venue, location, booking, capacity, rules, map_x, map_y } = session
    draft.value = { title, sport, skill, starts_at: asMalaysiaInput(starts_at), ends_at: asMalaysiaInput(ends_at),
      venue, location, booking, capacity, rules, map_x: map_x ?? null, map_y: map_y ?? null }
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

function loadAttendance(id: number) {
  void run(async () => {
    attendance.value = (await api<{ participants: AttendanceRow[] }>(
      'sports/activities/' + id + '/attendance')).participants
  })
}

function markAttendance(person: AttendanceRow, status: 'present' | 'absent') {
  if (!selected.value) return
  const id = selected.value.id
  void run(async () => {
    await api('sports/activities/' + id + '/attendance/' + encodeURIComponent(person.account_code), 'PUT',
      { status, reason: attendanceReason.value[person.account_code] ?? '' })
    attendanceReason.value[person.account_code] = ''
    attendance.value = (await api<{ participants: AttendanceRow[] }>(
      'sports/activities/' + id + '/attendance')).participants
    message.value = 'Attendance saved.'
  })
}

function loadQrCheckin(id: number) {
  void run(async () => {
    const result = await api<{ code: string; expires_at: string; checkin_path: string }>('sports/activities/' + id + '/checkin-code')
    const url = location.origin + result.checkin_path
    const image = await QRCode.toDataURL(url, { width: 220, margin: 1, color: { dark: '#06573b', light: '#ffffff' } })
    qrCheckin.value = { code: result.code, expires_at: result.expires_at, image }
  })
}

function submitQrCheckin() {
  if (!selected.value || !checkinInput.value.trim()) return
  const id = selected.value.id
  void run(async () => {
    const result = await api<{ status: string; already_checked_in: boolean }>('sports/activities/' + id + '/checkin', 'POST', { code: checkinInput.value.trim() })
    checkinMessage.value = result.already_checked_in ? 'You are already checked in.' : 'Attendance verified via QR check-in.'
    checkinInput.value = ''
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
}, { immediate: true })</script>

<template>
  <section :aria-busy="busy">
    <div v-if="mine && !attendanceFocus" class="activities-hero"><div><p class="activities-eyebrow">Sports workspace / My Activities</p><h1>My Activities</h1><p>Manage your sessions, bookings and sports activities in one place.</p></div></div>
    <div v-if="mine && !attendanceFocus" class="activities-summary" aria-label="Activity summary">
      <a href="/sports?view=manage"><span class="activities-summary-icon sky"><CalendarDays :size="25" /></span><strong>{{ mineSummaryError ? '—' : mineSummary.organized }}</strong><span>My Sessions</span></a>
      <a href="/sports?view=rsvp"><span class="activities-summary-icon mint"><Check :size="26" /></span><strong>{{ mineSummaryError ? '—' : mineSummary.confirmed }}</strong><span>Confirmed</span></a>
      <a href="/sports?view=waitlist"><span class="activities-summary-icon gold"><Clock3 :size="25" /></span><strong>{{ mineSummaryError ? '—' : mineSummary.waitlisted }}</strong><span>Waitlisted</span></a>
      <a href="/history"><span class="activities-summary-icon lilac"><Trophy :size="25" /></span><strong>{{ mineSummaryError ? '—' : mineSummary.completed }}</strong><span>Completed</span></a>
    </div>
    <p v-if="mine && mineSummaryError" role="alert" class="text-sm text-red-700">Summary unavailable. <button type="button" class="underline" @click="run(load)">Retry</button></p>
    <div v-if="mine && !attendanceFocus" class="activities-heading"><div><h2>My Sessions <span>{{ list.length }}</span></h2><p>Sessions you created and organise.</p></div><button type="button" class="primary" :disabled="busy" @click="edit()"><Plus :size="18" /> Create Session</button></div>
    <div v-if="mine && !attendanceFocus" class="activities-list-toolbar"><div class="activities-filter-tabs" role="group" aria-label="Filter my sessions"><button v-for="filter in (['all','published','draft','completed','cancelled'] as const)" :key="filter" type="button" :aria-pressed="mineFilter === filter" @click="mineFilter = filter">{{ filter === 'all' ? 'All' : filter === 'published' ? 'Published' : filter === 'draft' ? 'Draft' : filter === 'completed' ? 'Completed' : 'Cancelled' }} ({{ mineCount(filter) }})</button></div><div class="activities-list-tools"><label class="activities-search"><Search :size="18" /><input v-model="mineSearch" type="search" placeholder="Search my sessions..." aria-label="Search my sessions"></label><select v-model="mineSort" aria-label="Sort my sessions"><option value="soonest">Soonest first</option><option value="latest">Latest first</option><option value="title">Title A–Z</option></select></div></div>
    <div v-if="!mine || attendanceFocus" class="flex flex-wrap items-center justify-between gap-3 border-b border-[#c9d2ca] pb-5">
      <div><p class="text-xs font-bold uppercase tracking-[.12em] text-[#306f66]">Sports workspace / {{ mine ? 'Organisation' : 'Discovery' }}</p><h1 class="mt-2 text-3xl font-bold tracking-tight">{{ attendanceFocus ? 'Attendance management' : title }}</h1><p v-if="!mine" class="mt-2 text-sm text-muted">Find and join sports sessions around UTM, check availability, and track your participation.</p></div>
      <a v-if="attendanceFocus" class="secondary" href="/sports?view=manage">Back to my sessions</a>
      <button v-else-if="mine" type="button" class="primary" :disabled="busy" @click="edit()">Create session</button>
    </div>
    <p v-if="error" role="alert" class="notice notice-error">{{ error }}</p>
    <p v-if="message" role="status" class="notice notice-success">{{ message }}</p>

    <nav v-if="!mine" class="discovery-sports" aria-label="Choose a sport">
      <button type="button" :aria-pressed="!filters.sport" @click="chooseSport('')">All</button>
      <button v-for="sport in featuredSports" :key="sport" type="button" :aria-pressed="filters.sport === sport" class="capitalize" @click="chooseSport(sport)">{{ label(sport) }}</button>
      <select v-model="filters.sport" aria-label="More sports" class="discovery-more" @change="apply()"><option value="">More sports</option><option v-if="featuredSports.includes(filters.sport as typeof featuredSports[number])" :value="filters.sport">More sports</option><option v-for="sport in sports.filter(item => !featuredSports.includes(item as typeof featuredSports[number]))" :key="sport" :value="sport">{{ label(sport) }}</option></select>
    </nav>
    <form v-if="!mine" class="panel discovery-filters mt-5" @submit.prevent="apply()">
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label>Search title or venue <input v-model="filters.q" type="search" class="field" maxlength="120" placeholder="e.g. Badminton, UTM Sports Hall"></label>
        <label>Sport <select v-model="filters.sport" class="field capitalize">
          <option value="">All sports</option>
          <option v-for="sport in sports" :key="sport" :value="sport">{{ label(sport) }}</option>
        </select></label>
        <label>Skill level <select v-model="filters.skill" class="field capitalize">
          <option value="">Any skill requirement</option>
          <option value="all">All levels welcome</option>
          <option v-for="skill in skills" :key="skill" :value="skill">{{ skill }}</option>
        </select></label>
      </div>
      <div v-if="advancedOpen" id="discovery-advanced-filters" class="discovery-advanced grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label>Session date <input v-model="filters.day" type="date" class="field"></label>
        <label>Starts on or after (MYT) <input v-model="filters.after" type="datetime-local" class="field"></label>
        <label>Starts before (MYT) <input v-model="filters.before" type="datetime-local" class="field"></label>
        <label>Time from (MYT) <input v-model="filters.time_from" type="time" class="field"></label>
        <label>Time until (MYT) <input v-model="filters.time_until" type="time" class="field"></label>
        <label class="flex items-center gap-2"><input v-model="filters.preferred" type="checkbox"> Only my preferred sports</label>
      </div>
      <div class="discovery-filter-actions">
        <button type="button" class="discovery-advanced-toggle" :aria-expanded="advancedOpen" aria-controls="discovery-advanced-filters" @click="advancedOpen = !advancedOpen">{{ advancedOpen ? 'Fewer filters' : 'More filters' }}<span v-if="advancedActive && !advancedOpen" class="discovery-active-dot" aria-label="Additional filters selected"></span></button>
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
        <div class="sm:col-span-2">
          <CampusMapTwin
            mode="picker"
            v-model:model-x="draft.map_x"
            v-model:model-y="draft.map_y"
            title="Pin activity location on UTM campus"
            @select-landmark="applyLandmark"
          />
        </div>
      </fieldset>
      <div class="flex flex-wrap gap-2">
        <button class="primary" :disabled="busy">{{ editing === 'new' ? 'Save draft' : 'Save changes' }}</button>
        <button type="button" class="secondary" :disabled="busy" @click="editing = undefined">Discard changes</button>
      </div>
    </form>

    <section v-if="selected && editing === undefined" class="panel mt-5" aria-labelledby="session-detail-title">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 id="session-detail-title" ref="detailHeading" tabindex="-1" class="text-xl font-semibold">{{ selected.title }}</h2>
        <button v-if="!attendanceFocus" type="button" class="secondary" :disabled="busy" @click="selected = undefined">Close details</button>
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
      <div v-if="selected.map_x !== null && selected.map_x !== undefined && selected.map_y !== null && selected.map_y !== undefined" class="mt-4">
        <CampusMapTwin
          mode="view"
          title="Session location — Digital Twin"
          :pins="[{
            id: selected.id,
            title: selected.title,
            venue: selected.venue,
            sport: selected.sport,
            x: selected.map_x,
            y: selected.map_y,
            count: selected.participant_count,
            capacity: selected.capacity,
            meta: selected.location,
          }]"
        />
      </div>
      <div v-if="selected.match?.reasons.length" class="mt-4 text-sm text-[#306f66]">Recommended: {{ selected.match.reasons.join(' · ') }}</div>
      <div v-if="!selected.owned && selected.status === 'published' && rsvp" class="mt-5">
        <p v-if="Date.parse(selected.starts_at) <= currentTime" role="status">RSVP changes are closed for this session.</p>
        <p v-if="rsvp.status === 'confirmed'" role="status">Your RSVP is confirmed.</p>
        <p v-else-if="rsvp.status === 'waitlisted'" role="status">You are #{{ rsvp.position }} on the waitlist.</p>
        <p v-if="rsvp.status === 'none' && selected.conflicts?.length" class="notice mt-2 border-amber-600 bg-amber-50 text-amber-950" role="alert">
          <strong>Schedule conflict:</strong> overlaps with {{ selected.conflicts.map(c => `${c.title} (${campusDate.format(new Date(c.starts_at))})`).join(', ') }}.
        </p>
        <button v-if="rsvp.status === 'none' && Date.parse(selected.starts_at) > currentTime" type="button" class="primary mt-2" :disabled="busy" @click="changeRsvp(true)">{{ selected.places ? 'Join session' : 'Join waitlist' }}</button>
        <button v-else-if="Date.parse(selected.starts_at) > currentTime" type="button" class="secondary mt-2" :disabled="busy" @click="changeRsvp(false)">{{ rsvp.status === 'confirmed' ? 'Cancel RSVP' : 'Leave waitlist' }}</button>
        <div v-if="rsvp.status === 'confirmed'" class="mt-4 flex flex-wrap items-end gap-2 rounded-xl border border-[#d6e5dd] bg-[#f7fbf9] p-3">
          <label class="min-w-[180px] flex-1 text-sm font-semibold text-[#1d392d]">QR Check-in code
            <input v-model="checkinInput" class="field mt-1 uppercase" maxlength="32" placeholder="8-character code">
          </label>
          <button type="button" class="primary" :disabled="busy || !checkinInput.trim()" @click="submitQrCheckin">Verify attendance</button>
          <p v-if="checkinMessage" class="w-full text-sm font-semibold text-[#066948]" role="status">{{ checkinMessage }}</p>
        </div>
      </div>
      <a v-if="!attendanceFocus && selected.status === 'published' && (selected.owned || rsvp?.status === 'confirmed')" class="secondary mt-5 inline-flex" :href="'/messages?view=groups&session=' + selected.id">Open session group chat</a>
      <div v-if="selected.owned && !attendanceFocus" class="mt-5 flex flex-wrap gap-2">
        <button v-if="selected.status === 'draft'" type="button" class="primary" :disabled="busy" @click="transition('publish')">Publish</button>
        <button v-if="selected.status !== 'cancelled'" type="button" class="secondary" :disabled="busy" @click="edit(selected)">Edit</button>
        <button v-if="selected.status !== 'cancelled'" ref="cancelButton" type="button" class="secondary" :disabled="busy" @click="openCancel">Cancel session</button>
        <button type="button" class="secondary" :disabled="busy" @click="loadRoster(selected.id)">View participants</button>
        <button v-if="selected.status === 'published'" type="button" class="secondary gap-1.5" :disabled="busy" @click="loadQrCheckin(selected.id)"><QrCode :size="16" /> Show QR check-in</button>
        <button v-if="selected.status === 'published' && Date.parse(selected.ends_at) <= Date.now()" type="button" class="secondary" :disabled="busy" @click="loadAttendance(selected.id)">Record attendance</button>
      </div>
      <div v-if="qrCheckin && selected.owned" class="mt-4 flex flex-wrap items-center gap-5 rounded-2xl border border-[#cde0d6] bg-[#f7fbf9] p-4">
        <img :src="qrCheckin.image" alt="Session check-in QR code" class="h-44 w-44 rounded-xl border border-[#dce8e1] bg-white p-2 shadow-sm">
        <div class="grid gap-1.5">
          <p class="text-xs font-bold uppercase tracking-wider text-[#066b49]">Live Check-in Code</p>
          <p class="font-mono text-2xl font-extrabold tracking-[0.2em] text-[#132920]">{{ qrCheckin.code }}</p>
          <p class="text-sm text-[#4e655b]">Valid until {{ campusDate.format(new Date(qrCheckin.expires_at)) }} MYT · rotates every 5 minutes.</p>
          <div class="mt-1 flex gap-2">
            <button type="button" class="secondary" :disabled="busy" @click="loadQrCheckin(selected.id)">Refresh code</button>
            <button type="button" class="secondary" @click="qrCheckin = null">Close</button>
          </div>
        </div>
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
      <div v-if="attendance" class="mt-4" aria-label="Attendance roster">
        <h3 class="font-semibold">Attendance</h3>
        <p class="mt-1 text-sm text-muted">Recorded {{ attendance.filter(person => person.attendance !== 'pending').length }} / {{ attendance.length }} confirmed participants</p>
        <p class="mt-1 text-sm text-muted">Mark only verified attendance. A correction requires a reason.</p>
        <p v-if="!attendance.length" class="mt-2 text-muted">No confirmed participants.</p>
        <ul v-else class="mt-3 grid gap-3">
          <li v-for="person in attendance" :key="person.account_code" class="border border-rule p-3">
            <p class="font-semibold">{{ person.display_name ?? person.account_code }} <span class="font-normal">· {{ person.attendance === 'pending' ? 'Not recorded' : person.attendance }}</span></p>
            <p v-if="person.dispute_status === 'open'" class="mt-1 text-sm" role="status">Correction requested: {{ person.dispute_note }}</p>
            <label class="mt-2 block text-sm">Reason for correction or resolution
              <input v-model="attendanceReason[person.account_code]" class="field mt-1" maxlength="500" :aria-label="'Attendance reason for ' + person.account_code">
            </label>
            <div class="mt-2 flex flex-wrap gap-2">
              <button type="button" class="secondary" :disabled="busy || (person.attendance === 'present' && person.dispute_status !== 'open')" @click="markAttendance(person, 'present')">Mark present</button>
              <button type="button" class="secondary" :disabled="busy || (person.attendance === 'absent' && person.dispute_status !== 'open')" @click="markAttendance(person, 'absent')">Mark absent</button>
            </div>
          </li>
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

    <div v-if="!mine && !attendanceFocus" class="discovery-list-toolbar"><p>Showing {{ list.length }} {{ list.length === 1 ? 'session' : 'sessions' }}{{ hasMore ? ' · more available' : '' }}</p><div><label>Sort by <select v-model="sortOrder" aria-label="Sort sessions" @change="apply()"><option value="asc">Start time (earliest)</option><option value="desc">Start time (latest)</option><option value="match">Best match</option></select></label><div class="discovery-view-toggle" role="group" aria-label="Session view"><button type="button" :aria-pressed="discoveryView === 'cards'" aria-label="Card view" @click="discoveryView = 'cards'"><LayoutGrid :size="17" /></button><button type="button" :aria-pressed="discoveryView === 'list'" aria-label="List view" @click="discoveryView = 'list'"><List :size="17" /></button></div></div></div>
    <p v-if="busy" role="status" class="mt-5 text-muted">Loading…</p>
    <div v-else-if="!attendanceFocus && !list.length && !error" :class="mine ? 'activities-empty' : 'panel mt-5'">
      <p>{{ mine ? 'You have no sports sessions yet.' : 'No upcoming sessions match these filters.' }}</p>
      <button v-if="mine" type="button" class="primary mt-3" @click="edit()">Create your first session</button>
    </div>
    <p v-if="mine && !busy && list.length && !filteredMine.length" class="activities-empty">No sessions match this filter.</p>
    <ul v-if="!attendanceFocus && (mine ? filteredMine.length : list.length)" class="mt-5 grid gap-3" :class="mine ? 'activities-session-list' : discoveryView === 'cards' ? 'lg:grid-cols-2' : 'discovery-results-list'">
      <li v-for="session in (mine ? filteredMine : list)" :key="session.id" class="discovery-result min-w-0" :class="mine ? 'activities-session-row' : discoveryView === 'list' ? 'discovery-result-compact border border-[#c9d2ca]' : 'flex flex-col border border-[#c9d2ca] p-5'">
        <template v-if="mine"><span class="activities-sport-image" :class="`sport-${session.sport}`" aria-hidden="true">{{ sportSymbols[session.sport] || '🏅' }}</span><div class="activities-session-main"><h3>{{ session.title }}</h3><div class="activities-pills"><span>{{ label(session.sport) }}</span><span :class="`status-${session.status}`">{{ session.status }}</span></div><p>{{ session.rules || 'Sports session at ' + session.venue }}</p></div><div class="activities-session-when"><span><CalendarDays :size="16" />{{ campusDate.format(new Date(session.starts_at)) }} – {{ new Intl.DateTimeFormat('en-GB', { hour:'2-digit', minute:'2-digit', timeZone:'Asia/Kuala_Lumpur' }).format(new Date(session.ends_at)) }}</span><span><MapPin :size="16" />{{ session.venue }} · {{ session.location }}</span></div><div class="activities-capacity"><span><Users :size="16" /> {{ session.participant_count }} / {{ session.capacity }}</span><div class="activities-progress"><span :style="{ width: Math.min(100, session.participant_count / session.capacity * 100) + '%' }"></span></div></div><div class="activities-row-actions"><button v-if="session.status !== 'cancelled'" type="button" :disabled="busy" :aria-label="'Edit ' + session.title" @click="edit(session)"><Pencil :size="18" /></button><button type="button" :disabled="busy" :aria-label="'Manage ' + session.title" @click="open(session)"><ChevronRight :size="19" /></button></div></template>
        <button v-if="!mine && discoveryView === 'list'" type="button" class="discovery-row-button" :disabled="busy" :aria-label="'View ' + session.title + ' details'" @click="open(session)">
          <span class="discovery-sport-icon" aria-hidden="true">{{ sportSymbols[session.sport] || '🏅' }}</span>
          <span class="discovery-row-title"><small>{{ label(session.sport) }} · {{ session.skill === 'all' ? 'All levels' : session.skill }}</small><strong>{{ session.title }}</strong><span class="discovery-row-meta"><span><CalendarDays :size="13" aria-hidden="true" />{{ campusDate.format(new Date(session.starts_at)) }} MYT</span><span><MapPin :size="13" aria-hidden="true" />{{ session.venue }} · {{ session.location }}</span></span><span class="discovery-row-participants">{{ session.participant_count }} {{ session.participant_count === 1 ? 'participant' : 'participants' }}</span></span>
          <span class="discovery-row-column"><small>Capacity</small><strong><Users :size="16" aria-hidden="true" />{{ session.participant_count }} / {{ session.capacity }}</strong></span>
          <span class="discovery-row-column"><small>My status</small><strong class="discovery-pill" :class="session.participation === 'confirmed' ? 'joined' : session.participation === 'waitlisted' ? 'waitlisted' : ''">{{ participationLabel(session) }}</strong></span>
          <span class="discovery-row-column"><small>Attendance</small><strong class="discovery-pill" :class="{ joined: session.attendance === 'present' }">{{ attendanceLabel(session) }}</strong></span>
          <ChevronRight :size="18" aria-hidden="true" class="discovery-row-arrow" />
        </button>
        <template v-else-if="!mine">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div><p class="text-xs font-bold uppercase tracking-[.1em] text-[#306f66]">{{ label(session.sport) }} · {{ session.skill === 'all' ? 'All levels' : session.skill }}</p><h2 class="mt-2 text-xl font-bold tracking-tight">{{ session.title }}</h2></div>
          <span v-if="mine" class="session-status" :class="`status-${session.status}`">{{ session.status }}</span>
        </div>
        <dl class="mt-4 grid gap-2 text-sm sm:grid-cols-2">
          <div><dt class="text-[#52615a]">Starts</dt><dd class="font-semibold"><CalendarDays v-if="!mine" :size="14" class="inline" /> {{ campusDate.format(new Date(session.starts_at)) }} MYT</dd></div>
          <div><dt class="text-[#52615a]">Venue</dt><dd class="font-semibold"><MapPin v-if="!mine" :size="14" class="inline" /> {{ session.venue }} · {{ session.location }}</dd></div>
          <div><dt class="text-[#52615a]">Capacity</dt><dd><Users v-if="!mine" :size="14" class="inline" /> {{ session.participant_count }} / {{ session.capacity }} confirmed · {{ session.places }} open</dd></div>
          <div v-if="mine"><dt class="text-[#52615a]">Organizer</dt><dd>{{ session.organizer_code }}</dd></div>
          <div v-if="mine"><dt class="text-[#52615a]">Booking</dt><dd class="capitalize">{{ label(session.booking) }} · organiser reported</dd></div>
        </dl>
        <div v-if="!mine" class="discovery-statuses"><div><small>My status</small><strong :class="session.participation === 'confirmed' ? 'joined' : session.participation === 'waitlisted' ? 'waitlisted' : ''">{{ participationLabel(session) }}</strong></div><div><small>Attendance</small><strong :class="{ joined: session.attendance === 'present' }">{{ attendanceLabel(session) }}</strong></div></div>
        <p v-if="!mine && session.match?.reasons.length" class="discovery-match mt-3 text-sm text-[#306f66]">Recommended: {{ session.match.reasons.join(' · ') }}</p>
        <button type="button" class="secondary mt-5 self-start" :disabled="busy" @click="open(session)">View details <ChevronRight :size="16" class="inline" /></button>
        </template>
      </li>
    </ul>
    <button v-if="!attendanceFocus && hasMore" type="button" class="secondary mt-4" :disabled="busy" @click="run(() => load(true))">Load more</button>
  </section>
</template>

<style scoped>
.activities-heading .primary{border-radius:.6rem;background:#007f56;color:white;padding:.65rem 1rem;font-weight:800;box-shadow:0 3px 9px #007f5622}.activities-heading .primary:hover{background:#006b49}.activities-filter-tabs button{border-radius:2rem}.activities-session-list{margin-top:.4rem}
.activities-summary>a{display:grid;grid-template-columns:3.25rem 1fr;grid-template-rows:1fr 1fr;column-gap:.9rem;align-items:center;min-height:6.3rem;padding:1rem;border:1px solid #e0e9e3;border-radius:.85rem;background:#fff;box-shadow:0 3px 12px #153b2310;color:inherit;text-decoration:none}.activities-summary>a:hover{border-color:#7ac6a2;box-shadow:0 5px 18px #12623b20;transform:translateY(-1px)}.activities-summary>a strong{align-self:end;font-size:1.8rem;line-height:1;font-weight:850}.activities-summary>a>span:last-child{align-self:start;margin-top:.3rem;font-size:.78rem;font-weight:700}.activities-list-tools{display:flex;align-items:center;gap:.5rem}.activities-list-tools select{padding:.55rem .65rem;border:1px solid #dbe4de;border-radius:.6rem;background:white;font-size:.8rem}
.activities-hero{min-height:9.5rem;display:flex;align-items:center;border:1px solid #e1e8e4;border-radius:1rem;padding:1.5rem 2rem;background:#fff;background-image:linear-gradient(90deg,#ffffff 0%,#ffffff 40%,rgb(255 255 255 / 0%) 66%),url('/clubs-banner.jpg');background-position:left center,right center;background-size:100% 100%,auto 120%;background-repeat:no-repeat;box-shadow:0 2px 10px rgb(15 41 28 / 4%);position:relative;overflow:hidden}.activities-hero>div{position:relative;z-index:1}.activities-eyebrow{color:#006a46;font-size:.75rem;font-weight:800;letter-spacing:.08em;text-transform:uppercase}.activities-hero h1{margin:.35rem 0;font-size:clamp(1.8rem,3vw,2.5rem);font-weight:850;letter-spacing:-.045em;color:#111b17}.activities-hero p:last-child{font-size:.9rem;color:#35433a}.activities-summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem;margin:1.1rem 0 1.35rem}.activities-summary>div{display:grid;grid-template-columns:3.25rem 1fr;grid-template-rows:1fr 1fr;column-gap:.9rem;align-items:center;min-height:6.3rem;padding:1rem;border:1px solid #e0e9e3;border-radius:.85rem;background:#fff;box-shadow:0 3px 12px #153b2310}.activities-summary-icon{grid-row:1/3;display:grid;width:3.25rem;height:3.25rem;place-items:center;border-radius:1rem}.activities-summary-icon.sky{background:#e5f7fd;color:#0794c1}.activities-summary-icon.mint{background:#e8fbe9;color:#149b39}.activities-summary-icon.gold{background:#fff5d7;color:#d5a000}.activities-summary-icon.lilac{background:#f8e9fc;color:#ae39c8}.activities-summary strong{align-self:end;font-size:1.8rem;line-height:1;font-weight:850}.activities-summary>div>span:last-child{align-self:start;margin-top:.3rem;font-size:.78rem;font-weight:700}.activities-heading{display:flex;justify-content:space-between;align-items:center;gap:1rem;margin:1rem 0}.activities-heading h2{font-size:1.35rem;font-weight:800;letter-spacing:-.03em}.activities-heading h2 span{color:#96a59b;font-size:.75rem}.activities-heading p{font-size:.82rem;color:#56645c}.activities-heading button{display:inline-flex;align-items:center;gap:.35rem}.activities-list-toolbar{display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;padding:.9rem 0}.activities-filter-tabs{display:flex;gap:.4rem;flex-wrap:wrap}.activities-filter-tabs button{border:1px solid #dbe4de;border-radius:2rem;padding:.45rem .95rem;background:white;font-size:.77rem;font-weight:700}.activities-filter-tabs button[aria-pressed=true]{border-color:#007c55;background:#007c55;color:white}.activities-search{display:flex;align-items:center;gap:.5rem;min-width:14rem;padding:.55rem .75rem;border:1px solid #dbe4de;border-radius:.6rem;background:white;color:#65756b}.activities-search input{min-width:0;width:100%;outline:none;background:transparent;font-size:.8rem}.activities-session-list{gap:.65rem}.activities-session-row{display:grid;grid-template-columns:5.5rem minmax(12rem,1.4fr) minmax(12rem,1fr) minmax(6rem,.5fr) auto;align-items:center;gap:1rem;padding:.8rem 1rem;border:1px solid #e3ebe6;border-radius:.8rem;background:white;box-shadow:0 2px 9px #153b230c}.activities-sport-image{display:grid;width:5.5rem;height:4.9rem;place-items:center;border-radius:.6rem;background:linear-gradient(135deg,#daefe3,#91c8ad);font-size:2.25rem}.activities-sport-image.sport-basketball{background:linear-gradient(135deg,#f9e6d2,#dc9c58)}.activities-sport-image.sport-football,.activities-sport-image.sport-futsal{background:linear-gradient(135deg,#dceacb,#9cbd79)}.activities-session-main h3{font-weight:800;font-size:.95rem}.activities-session-main p{overflow:hidden;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;margin-top:.25rem;color:#607067;font-size:.75rem}.activities-pills{display:flex;gap:.3rem;margin-top:.25rem}.activities-pills span{border-radius:2rem;padding:.16rem .55rem;background:#e4f6ed;color:#006d49;font-size:.68rem;font-weight:750;text-transform:capitalize}.activities-pills .status-draft{background:#e9ebea;color:#4c5751}.activities-pills .status-cancelled{background:#ffeae5;color:#a0442c}.activities-session-when{display:grid;gap:.4rem;color:#2c3830;font-size:.75rem;font-weight:600}.activities-session-when span,.activities-capacity>span{display:flex;align-items:center;gap:.35rem}.activities-capacity{font-size:.8rem;font-weight:750}.activities-progress{height:.42rem;margin-top:.45rem;overflow:hidden;border-radius:2rem;background:#e7eae8}.activities-progress span{display:block;height:100%;border-radius:2rem;background:#078958}.activities-row-actions{display:flex;gap:.35rem}.activities-row-actions button{display:grid;width:2.25rem;height:2.25rem;place-items:center;border:1px solid #dce5df;border-radius:.5rem}.activities-row-actions button:hover{background:#e8f7ed;color:#007c55}.activities-empty{padding:2rem;text-align:center;color:#5d6d61}.activities-session-row:focus-within{outline:2px solid #0a8c61;outline-offset:2px}@media(max-width:1100px){.activities-summary{grid-template-columns:repeat(2,minmax(0,1fr))}.activities-session-row{grid-template-columns:4.5rem minmax(0,1fr) minmax(0,1fr) auto}.activities-sport-image{width:4.5rem}.activities-capacity{grid-column:3}.activities-row-actions{grid-column:4;grid-row:1/3}}@media(max-width:700px){.activities-summary{grid-template-columns:repeat(2,minmax(0,1fr))}.activities-session-row{grid-template-columns:4rem minmax(0,1fr) auto;gap:.65rem}.activities-sport-image{width:4rem;height:4rem}.activities-session-when{grid-column:2/4}.activities-capacity{grid-column:2/4}.activities-row-actions{grid-column:3;grid-row:1}.activities-hero{background-image:linear-gradient(90deg,#ffffff 0%,rgb(255 255 255 / 88%) 68%,rgb(255 255 255 / 35%) 100%),url('/clubs-banner.jpg')}}
.discovery-sports { display: flex; gap: .45rem; align-items: center; overflow-x: auto; margin-top: 1.2rem; padding-bottom: .25rem; }
.discovery-sports button, .discovery-more { flex: none; border-radius: .7rem; padding: .6rem .9rem; font-size: .82rem; font-weight: 650; white-space: nowrap; }
.discovery-sports button:hover, .discovery-more:hover { background: #eef6f1; }
.discovery-sports button[aria-pressed="true"] { background: #d9f1e6; color: #086c4d; }
.discovery-more { background: white; }
.discovery-filters { border-radius: .75rem; background: white; padding: 1rem 1.15rem; box-shadow: 0 2px 12px #162f2110; }
.discovery-filters label { font-size: .8rem; font-weight: 600; }
.discovery-filters .field { height: 2.45rem; min-height: 2.45rem; margin-top: .3rem; padding: .4rem .7rem; font-size: .85rem; line-height: 1.4; }
.discovery-filters select.field {
  appearance: none;
  -webkit-appearance: none;
  display: inline-block;
  width: 100%;
  padding-right: 2.25rem;
  white-space: nowrap;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='%234b5f54' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right .75rem center;
  background-size: 14px 14px;
}
.discovery-filters select.field::picker-icon {
  display: none;
}
.discovery-advanced { margin-top: .85rem; border-top: 1px solid #e5ebe6; padding-top: .85rem; }
.discovery-filter-actions { display: flex; flex-wrap: wrap; align-items: center; gap: .55rem; margin-top: .9rem; }
.discovery-filter-actions :is(.primary,.secondary) { min-height: 2.3rem; padding: .4rem .8rem; font-size: .8rem; }
.discovery-advanced-toggle { display: inline-flex; min-height: 2.3rem; align-items: center; gap: .4rem; margin-right: auto; color: #087d5a; font-size: .8rem; font-weight: 700; }
.discovery-advanced-toggle:hover { text-decoration: underline; }
.discovery-active-dot { width: .4rem; height: .4rem; border-radius: 50%; background: #087d5a; }
.discovery-filters .primary { background: #087d5a; color: white; }
.discovery-list-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 1rem; margin-top: 1.25rem; font-size: .82rem; font-weight: 650; }
.discovery-list-toolbar > div { display: flex; align-items: center; gap: .8rem; }
.discovery-list-toolbar label { display: inline-flex; align-items: center; gap: .55rem; white-space: nowrap; }
.discovery-list-toolbar select { max-width: 13rem; min-height: 2.2rem; height: auto; line-height: 1.2; padding: .42rem 2rem .42rem .65rem; border: 1px solid #d5dfd9; border-radius: .5rem; background-color: #fff; font-size: .8rem; font-weight: 600; color: #1c3227; vertical-align: middle; }
.discovery-list-toolbar select:focus { border-color: #06744f; box-shadow: 0 0 0 3px rgb(6 116 79 / 10%); outline: none; }
.discovery-view-toggle { display: flex; overflow: hidden; border: 1px solid #cfdbd3; border-radius: .4rem; }
.discovery-view-toggle button { display: grid; width: 2rem; height: 1.9rem; place-items: center; }
.discovery-view-toggle button[aria-pressed="true"] { background: #098660; color: white; }
.discovery-result { border-radius: .75rem; background: white; box-shadow: 0 2px 10px #162f2110; }
.discovery-result-compact { border-left: 3px solid #cddbd3; }
.discovery-result-compact:has(.discovery-pill.joined) { border-left-color: #098660; }
.discovery-row-button { display: grid; width: 100%; grid-template-columns: 3.2rem minmax(15rem,1fr) 7.6rem 8rem 9.3rem 1.4rem; align-items: center; gap: .85rem; padding: .7rem .9rem; text-align: left; }
.discovery-row-button:hover { background: #f7fbf8; }
.discovery-sport-icon { display: grid; width: 3.2rem; height: 3.2rem; place-items: center; border-radius: .55rem; background: #e5f6ee; font-size: 1.5rem; }
.discovery-row-title { display: grid; min-width: 0; gap: .12rem; }
.discovery-row-title > small { color: #17745a; font-size: .64rem; font-weight: 750; letter-spacing: .06em; text-transform: uppercase; }
.discovery-row-title > strong { overflow: hidden; font-size: .86rem; font-weight: 750; text-overflow: ellipsis; white-space: nowrap; }
.discovery-row-meta { display: flex; flex-wrap: wrap; gap: .1rem .75rem; color: #414d45; font-size: .68rem; }
.discovery-row-meta > span { display: inline-flex; align-items: center; gap: .2rem; }
.discovery-row-participants { color: #59665e; font-size: .68rem; }
.discovery-row-column { display: grid; justify-items: start; gap: .35rem; min-width: 0; font-size: .73rem; }
.discovery-row-column > small { color: #56635b; font-size: .67rem; }
.discovery-row-column > strong:not(.discovery-pill) { display: inline-flex; align-items: center; gap: .2rem; color: #07734e; font-size: .96rem; }
.discovery-pill { max-width: 100%; overflow: hidden; border-radius: 99px; background: #edf0ed; padding: .2rem .5rem; color: #4a5550; font-size: .68rem; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.discovery-pill.joined { background: #daf4df; color: #06713c; }
.discovery-pill.waitlisted { background: #fff0c9; color: #9b5900; }
.discovery-row-arrow { justify-self: end; }
.discovery-statuses { display: flex; flex-wrap: wrap; gap: .7rem; margin-top: 1rem; }
.discovery-statuses > div { display: grid; justify-items: start; gap: .35rem; }
.discovery-statuses small { color: #52615a; font-size: .7rem; }
.discovery-statuses strong { border-radius: 99px; background: #edf0ed; padding: .25rem .55rem; color: #4a5550; font-size: .73rem; white-space: nowrap; }
.discovery-statuses strong.joined { background: #daf4df; color: #06713c; }
.discovery-statuses strong.waitlisted { background: #fff0c9; color: #9b5900; }
@media (max-width: 1150px) { .discovery-row-button { grid-template-columns: 3rem minmax(12rem,1fr) 6rem 6.5rem 7.5rem 1rem; gap: .5rem; } }
@media (max-width: 800px) { .discovery-row-button { grid-template-columns: 3rem minmax(0,1fr) auto; } .discovery-row-column { grid-row: 2; } .discovery-row-column:nth-of-type(3) { grid-column: 2; } .discovery-row-arrow { grid-column: 3; grid-row: 1 / 3; } }
@media (max-width: 650px) { .discovery-sports { flex-wrap: wrap; overflow-x: visible; gap: .35rem; } .discovery-sports button, .discovery-more { padding: .48rem .75rem; font-size: .78rem; } .discovery-list-toolbar { align-items: flex-start; flex-direction: column; } .discovery-row-button { grid-template-columns: 2.7rem minmax(0,1fr) auto; } .discovery-sport-icon { width: 2.7rem; height: 2.7rem; } .discovery-row-column { grid-column: 2; grid-row: auto; display: inline-flex; align-items: center; gap: .4rem; } .discovery-row-column:nth-of-type(3) { grid-column: 2; } .discovery-row-arrow { grid-row: 1 / 5; } }
.session-status { display: inline-flex; min-height: 1.6rem; align-items: center; padding: .2rem .55rem; border: 1px solid currentColor; font-size: .72rem; font-weight: 750; letter-spacing: .04em; text-transform: uppercase; white-space: nowrap; }
.status-draft { color: #5c625b; }.status-published { color: #126d60; }.status-cancelled { color: #865145; }
.session-dialog { position: fixed; width: min(calc(100% - 2rem), 29rem); max-height: calc(100dvh - 2rem); margin: auto; padding: 1.5rem; border: 1px solid #9bada1; border-radius: 0; background: #f8f7f3; color: #17211e; }
.session-dialog::backdrop { background: rgb(16 32 26 / 60%); }
</style>
