<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { Award, BarChart3, Bell, CalendarDays, ChevronDown, ChevronRight, CircleHelp, Command, Compass, FolderOpen, History, Home, LogOut, MapPin, Menu, MessageSquare, PanelLeftClose, PanelLeftOpen, Search, Settings, ShieldCheck, Trophy, UserRound, Users, X } from 'lucide-vue-next'
import SportsProfile from './SportsProfile.vue'
import SportsSessions from './SportsSessions.vue'
import TicketCenter from '../support/TicketCenter.vue'
import CommunityPage from '../community/CommunityPage.vue'
import { api, errorText, label, type Session } from './sportsApi'

const tabs = { dashboard: 'Overview', discover: 'Discover sessions', manage: 'My sessions', profile: 'Sports profile', ticket: 'Ticket centre', notifications:'Notifications', partners:'Find partners', facilities:'Facilities', calendar:'Sports calendar', tournaments:'Tournaments', clubs:'Sports clubs', messages:'Messages', connections:'Connections', history:'Activity history', statistics:'Statistics', achievements:'Achievements', settings:'Settings' }
type View = keyof typeof tabs
type CommunityView = Exclude<View, 'dashboard'|'discover'|'manage'|'profile'|'ticket'>
const routeByView: Record<View,string> = { dashboard:'/dashboard', discover:'/sports?view=discover',manage:'/sports?view=manage',profile:'/sports?view=profile',ticket:'/ticket',notifications:'/notifications',partners:'/partners',facilities:'/facilities',calendar:'/calendar',tournaments:'/tournaments',clubs:'/clubs',messages:'/messages',connections:'/connections',history:'/history',statistics:'/statistics',achievements:'/achievements',settings:'/settings' }
const navigation = [
  { id: 'dashboard', label: tabs.dashboard, icon: Home },
  { id: 'discover', label: tabs.discover, icon: Compass },
  { id: 'manage', label: tabs.manage, icon: CalendarDays },
  { id: 'profile', label: tabs.profile, icon: UserRound },
  { id: 'ticket', label: tabs.ticket, icon: MessageSquare },
  { id:'notifications',label:tabs.notifications,icon:Bell },{ id:'partners',label:tabs.partners,icon:Users },{ id:'facilities',label:tabs.facilities,icon:MapPin },{ id:'calendar',label:tabs.calendar,icon:CalendarDays },{ id:'tournaments',label:tabs.tournaments,icon:Trophy },{ id:'clubs',label:tabs.clubs,icon:Users },{ id:'messages',label:tabs.messages,icon:MessageSquare },{ id:'connections',label:tabs.connections,icon:Users },{ id:'history',label:tabs.history,icon:History },{ id:'statistics',label:tabs.statistics,icon:BarChart3 },{ id:'achievements',label:tabs.achievements,icon:Award },{ id:'settings',label:tabs.settings,icon:Settings },
] as const
const requested = new URLSearchParams(location.search).get('view')
const directView = (Object.keys(routeByView) as View[]).find(view => routeByView[view] === location.pathname)
const active = ref<View>(directView ?? (requested === 'manage' || requested === 'profile' ? requested : 'discover'))
const checking = ref(true)
const signedIn = ref(false)
const error = ref('')
const busy = ref(false)
const menuCollapsed = ref(false)
const sessionsOpen = ref(active.value === 'discover' || active.value === 'manage')
const recentOpen = ref(false)
const paletteOpen = ref(false)
const accountOpen = ref(false)
const paletteSearch = ref('')
const paletteInput = ref<HTMLInputElement>()
const paletteSessions = ref<Session[]>([])
const paletteLoading = ref(false)
const paletteError = ref('')
const account = ref<{ username: string; account_code: string; role: string }>()
const upcoming = ref<Session[]>([])
const mine = ref<Session[]>([])
const resourceError = ref('')
const resourcesLoading = ref(true)
const recentViews = ref<View[]>([])
const visibleCommands = computed(() => navigation.filter(item => item.label.toLowerCase().includes(paletteSearch.value.trim().toLowerCase())))
const visibleSessions = computed(() => (paletteSearch.value.trim() ? paletteSessions.value : upcoming.value).filter(item =>
  [item.title, item.venue, item.sport].some(value => value.toLowerCase().includes(paletteSearch.value.trim().toLowerCase()))).slice(0, 5))
const campusDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })
let paletteTimer: number | undefined
let paletteRequest = 0
watch(paletteSearch, value => {
  window.clearTimeout(paletteTimer)
  const requestId = ++paletteRequest
  const query = value.trim()
  paletteSessions.value = []
  paletteError.value = ''
  if (!query) { paletteLoading.value = false; return }
  paletteLoading.value = true
  paletteTimer = window.setTimeout(async () => {
    try {
      const result = await api<{ activities: Session[] }>('sports/activities?mine=false&limit=10&q=' + encodeURIComponent(query))
      if (requestId === paletteRequest) paletteSessions.value = result.activities
    } catch (cause) {
      if (requestId === paletteRequest) paletteError.value = errorText(cause)
    } finally {
      if (requestId === paletteRequest) paletteLoading.value = false
    }
  }, 250)
})

onMounted(async () => {
  try {
    account.value = await api('auth/me')
    signedIn.value = true
    try {
      const stored = JSON.parse(sessionStorage.getItem('synsport:recent-views') || '[]')
      if (Array.isArray(stored)) recentViews.value = stored.filter((view): view is View => typeof view === 'string' && Object.hasOwn(tabs, view)).slice(0, 3)
    } catch { /* Recent navigation is optional when storage is unavailable. */ }
    await loadResources()
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    checking.value = false
  }
  document.addEventListener('keydown', onShortcut)
})
onUnmounted(() => { document.removeEventListener('keydown', onShortcut); window.clearTimeout(paletteTimer) })

async function loadResources() {
  resourcesLoading.value = true
  resourceError.value = ''
  try {
    const [future, organized] = await Promise.all([
      api<{ activities: Session[] }>('sports/activities?mine=false&limit=6'),
      api<{ activities: Session[] }>('sports/activities?mine=true&limit=6'),
    ])
    upcoming.value = future.activities
    mine.value = organized.activities
  } catch (cause) {
    resourceError.value = errorText(cause)
  } finally {
    resourcesLoading.value = false
  }
}

function switchView(view: View) {
  active.value = view
  if (view === 'discover' || view === 'manage') sessionsOpen.value = true
  history.replaceState(null, '', routeByView[view])
  recentViews.value = [view, ...recentViews.value.filter(item => item !== view)].slice(0, 3)
  try { sessionStorage.setItem('synsport:recent-views', JSON.stringify(recentViews.value)) } catch { /* Navigation remains available. */ }
  paletteOpen.value = false
  if (innerWidth < 768) menuCollapsed.value = true
}

function openSession(session: Session) {
  paletteOpen.value = false
  location.assign('/sports?view=discover&activity=' + encodeURIComponent(session.id))
}

let searchTrigger: HTMLElement | null = null

async function dismissPalette() {
  paletteOpen.value = false
  await nextTick()
  searchTrigger?.focus()
  searchTrigger = null
}

async function openPalette() {
  if (paletteOpen.value) {
    paletteInput.value?.focus()
    return
  }
  searchTrigger = document.activeElement instanceof HTMLElement ? document.activeElement : null
  paletteSearch.value = ''
  paletteOpen.value = true
  await nextTick()
  paletteInput.value?.focus()
}

function onShortcut(event: KeyboardEvent) {
  if (event.defaultPrevented || event.isComposing || document.querySelector('dialog[open]')) return
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    void openPalette()
  } else if (event.key === 'Escape' && paletteOpen.value) {
    event.preventDefault()
    void dismissPalette()
  } else if (event.key === 'Escape' && accountOpen.value) {
    accountOpen.value = false
  } else if (event.key === 'Tab' && paletteOpen.value) {
    const focusable = [...document.querySelectorAll<HTMLElement>('.console-palette input, .console-palette button')]
    if (!focusable.length) return
    const first = focusable[0]
    const last = focusable[focusable.length - 1]
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus() }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() }
  }
}

async function signOut() {
  busy.value = true
  try {
    await api('auth/logout', 'POST')
    location.assign('/')
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="console-shell" :class="{ 'console-shell-collapsed': menuCollapsed }">
    <a class="skip-content" href="#sports-main">Skip to content</a>
    <aside v-if="signedIn" id="sports-navigation" class="console-sidebar" :class="{ 'console-sidebar-collapsed': menuCollapsed }" aria-label="Sports workspace">
      <div class="console-brand-row">
        <a href="/dashboard" class="console-brand-toggle" aria-label="SynSport dashboard"><img src="/synsport-mark.png" alt="" width="34" height="34"></a>
        <a v-if="!menuCollapsed" href="/dashboard" class="console-brand-name">SynSport</a>
      </div>
      <div v-if="!menuCollapsed" class="console-sidebar-body">
        <button type="button" class="console-sidebar-search" @click="openPalette"><Search :size="17" aria-hidden="true" /><span>Quick search</span><kbd>⌘K</kbd></button>
        <p class="console-nav-heading">Workspace</p>
        <nav aria-label="Workspace">
          <button type="button" class="console-nav-link" :aria-current="active === 'dashboard' ? 'page' : undefined" @click="switchView('dashboard')"><Home :size="17" :stroke-width="1.8" aria-hidden="true" /><span>Overview</span></button>
          <button type="button" class="console-nav-link console-nav-parent" aria-controls="recent-navigation" :aria-expanded="recentOpen" @click="recentOpen = !recentOpen"><History :size="17" :stroke-width="1.8" aria-hidden="true" /><span>Recently opened</span><ChevronDown v-if="recentOpen" :size="15" aria-hidden="true" /><ChevronRight v-else :size="15" aria-hidden="true" /></button>
          <div v-if="recentOpen" id="recent-navigation" class="console-nav-children"><p v-if="!recentViews.length" class="console-nav-empty">No recent sections</p>
            <button v-for="view in recentViews" :key="view" type="button" class="console-nav-link" :aria-current="active === view ? 'page' : undefined" @click="switchView(view)">{{ tabs[view] }}</button></div>
          <button type="button" class="console-nav-link" :aria-current="active === 'notifications' ? 'page' : undefined" @click="switchView('notifications')"><Bell :size="17" aria-hidden="true" />Notifications</button>
        </nav>
        <p class="console-nav-heading">Sports</p>
        <nav aria-label="Sports"><button type="button" class="console-nav-link console-nav-parent" aria-controls="session-navigation" :aria-expanded="sessionsOpen" @click="sessionsOpen = !sessionsOpen"><FolderOpen :size="17" :stroke-width="1.8" aria-hidden="true" /><span>Sessions</span><ChevronDown v-if="sessionsOpen" :size="15" aria-hidden="true" /><ChevronRight v-else :size="15" aria-hidden="true" /></button>
          <div v-if="sessionsOpen" id="session-navigation" class="console-nav-children"><button type="button" class="console-nav-link" :aria-current="active === 'discover' ? 'page' : undefined" @click="switchView('discover')"><Compass :size="16" aria-hidden="true" />Discover sessions</button>
            <button type="button" class="console-nav-link" :aria-current="active === 'manage' ? 'page' : undefined" @click="switchView('manage')"><CalendarDays :size="16" aria-hidden="true" />My sessions</button></div>
          <button v-for="item in navigation.filter(item => ['partners','facilities','calendar','tournaments'].includes(item.id))" :key="item.id" type="button" class="console-nav-link" :aria-current="active === item.id ? 'page' : undefined" @click="switchView(item.id)"><component :is="item.icon" :size="17" aria-hidden="true" />{{ item.label }}</button></nav>
        <p class="console-nav-heading">Community</p>
        <nav aria-label="Community"><button v-for="item in navigation.filter(item => ['clubs','messages','connections'].includes(item.id))" :key="item.id" type="button" class="console-nav-link" :aria-current="active === item.id ? 'page' : undefined" @click="switchView(item.id)"><component :is="item.icon" :size="17" aria-hidden="true" />{{ item.label }}</button></nav>
        <p class="console-nav-heading">Personal</p>
        <nav aria-label="Personal"><button type="button" class="console-nav-link" :aria-current="active === 'profile' ? 'page' : undefined" @click="switchView('profile')"><UserRound :size="17" :stroke-width="1.8" aria-hidden="true" />Sports profile</button><button v-for="item in navigation.filter(item => ['history','statistics','achievements'].includes(item.id))" :key="item.id" type="button" class="console-nav-link" :aria-current="active === item.id ? 'page' : undefined" @click="switchView(item.id)"><component :is="item.icon" :size="17" aria-hidden="true" />{{ item.label }}</button></nav>
        <p class="console-nav-heading">Support &amp; Settings</p>
        <nav aria-label="Support and settings"><button type="button" class="console-nav-link" :aria-current="active === 'ticket' ? 'page' : undefined" @click="switchView('ticket')"><MessageSquare :size="17" :stroke-width="1.8" aria-hidden="true" />Ticket centre</button>
          <a class="console-nav-link" href="/help"><CircleHelp :size="17" :stroke-width="1.8" aria-hidden="true" />Help centre</a>
          <a class="console-nav-link" href="/guidelines"><ShieldCheck :size="17" :stroke-width="1.8" aria-hidden="true" />Community guidelines</a><button type="button" class="console-nav-link" :aria-current="active === 'settings' ? 'page' : undefined" @click="switchView('settings')"><Settings :size="17" aria-hidden="true" />Settings</button></nav>
      </div>
      <div class="console-sidebar-footer"><button type="button" class="console-icon-button" aria-controls="sports-navigation"
        :aria-expanded="!menuCollapsed" :aria-label="menuCollapsed ? 'Expand navigation' : 'Collapse navigation'"
        :title="menuCollapsed ? 'Expand navigation' : 'Collapse navigation'" @click="menuCollapsed = !menuCollapsed">
        <PanelLeftOpen v-if="menuCollapsed" :size="20" aria-hidden="true" /><PanelLeftClose v-else :size="20" aria-hidden="true" /></button></div>
    </aside>
    <div class="console-content">
      <header class="console-toolbar">
        <button v-if="signedIn && menuCollapsed" type="button" class="console-icon-button" aria-label="Expand navigation" aria-controls="sports-navigation"
          :aria-expanded="false" @click="menuCollapsed = false"><Menu :size="20" aria-hidden="true" /></button>
        <a v-if="!signedIn" class="console-brand-name" href="/">SynSport</a>
        <span v-else class="console-toolbar-title">{{ tabs[active] }}</span>
        <div class="console-toolbar-actions">
          <button v-if="signedIn" type="button" class="console-toolbar-search" @click="openPalette"><Search :size="16" aria-hidden="true" /> Search <kbd>⌘K</kbd></button>
          <a class="console-icon-button" href="/help" aria-label="Help centre" title="Help centre"><CircleHelp :size="20" aria-hidden="true" /></a>
          <button v-if="signedIn" type="button" class="console-account" aria-controls="sports-account-menu" :aria-expanded="accountOpen" @click="accountOpen = !accountOpen">
            <span>{{ account?.account_code || 'Account' }}</span><UserRound :size="18" aria-hidden="true" /><span class="sr-only">Account menu</span>
          </button>
          <a v-else href="/login?next=/dashboard" class="console-account">Sign in</a>
          <div v-if="accountOpen" id="sports-account-menu" class="console-account-menu">
            <div><strong>{{ account?.username || 'SynSport member' }}</strong><small>{{ account?.account_code }}</small></div>
            <button type="button" @click="switchView('profile'); accountOpen = false"><UserRound :size="17" aria-hidden="true" />Sports profile</button>
            <button type="button" :disabled="busy" @click="signOut"><LogOut :size="17" aria-hidden="true" />Sign out</button>
          </div>
        </div>
      </header>
      <main id="sports-main" class="console-main" tabindex="-1">
        <p v-if="checking" role="status">Checking your account…</p>
        <p v-if="error" role="alert" class="notice notice-error">{{ error }}</p>
        <template v-if="signedIn">
          <section v-if="active === 'dashboard'" aria-labelledby="dashboard-title" class="console-overview">
            <div class="console-page-heading"><div><p class="console-eyebrow">Workspace / Overview</p><h1 id="dashboard-title">Good to see you{{ account?.username ? ', ' + account.username : '' }}.</h1>
              <p>Find the right game, review your sessions, and keep your profile ready to play.</p></div></div>
            <button type="button" class="console-global-search" @click="openPalette"><Search :size="20" aria-hidden="true" /><span>Search sections and upcoming sessions</span><kbd>⌘ K</kbd></button>
            <section class="console-section" aria-labelledby="quick-title"><div class="console-section-heading"><h2 id="quick-title">Quick access</h2></div>
              <div class="console-quick-grid">
                <button type="button" @click="switchView('discover')"><Compass :size="20" aria-hidden="true" /><strong>Discover sessions</strong><span>Browse games near you</span><ChevronRight :size="17" aria-hidden="true" /></button>
                <button type="button" @click="switchView('manage')"><CalendarDays :size="20" aria-hidden="true" /><strong>My sessions</strong><span>Organise and manage</span><ChevronRight :size="17" aria-hidden="true" /></button>
                <button type="button" @click="switchView('profile')"><UserRound :size="20" aria-hidden="true" /><strong>Sports profile</strong><span>Preferences and availability</span><ChevronRight :size="17" aria-hidden="true" /></button>
              </div>
            </section>
            <div class="console-resource-grid">
              <section class="console-section" aria-labelledby="upcoming-title"><div class="console-section-heading"><h2 id="upcoming-title">Upcoming sessions</h2><button type="button" @click="switchView('discover')">View all <ChevronRight :size="16" aria-hidden="true" /></button></div>
                <p v-if="resourcesLoading" role="status" class="console-empty">Loading sessions…</p>
                <p v-else-if="resourceError" role="alert" class="console-empty">{{ resourceError }} <button type="button" @click="loadResources">Retry</button></p>
                <p v-else-if="!upcoming.length" class="console-empty">No upcoming sessions are published yet.</p>
                <ul v-else class="console-list"><li v-for="session in upcoming.slice(0, 4)" :key="session.id"><button type="button" @click="openSession(session)"><span><strong>{{ session.title }}</strong><small>{{ label(session.sport) }} · {{ session.venue }}</small></span><time :datetime="session.starts_at">{{ campusDate.format(new Date(session.starts_at)) }}</time><ChevronRight :size="16" aria-hidden="true" /></button></li></ul>
              </section>
              <div class="console-secondary-column">
                <section class="console-section" aria-labelledby="mine-title"><div class="console-section-heading"><h2 id="mine-title">Your sessions</h2><button type="button" @click="switchView('manage')">Manage <ChevronRight :size="16" aria-hidden="true" /></button></div>
                  <p v-if="resourcesLoading" role="status" class="console-empty">Loading…</p><p v-else-if="!resourceError && !mine.length" class="console-empty">You have not organised a session yet.</p>
                  <ul v-else class="console-list"><li v-for="session in mine.slice(0, 3)" :key="session.id"><button type="button" @click="switchView('manage')"><span><strong>{{ session.title }}</strong><small>{{ label(session.status) }} · {{ label(session.sport) }}</small></span><ChevronRight :size="16" aria-hidden="true" /></button></li></ul>
                </section>
                <section class="console-section" aria-labelledby="recent-title"><div class="console-section-heading"><h2 id="recent-title">Recently opened</h2></div>
                  <p v-if="!recentViews.length" class="console-empty">Your recent sections will appear here.</p>
                  <ul v-else class="console-list"><li v-for="view in recentViews" :key="view"><button type="button" @click="switchView(view)"><span><strong>{{ tabs[view] }}</strong></span><ChevronRight :size="16" aria-hidden="true" /></button></li></ul>
                </section>
              </div>
            </div>
          </section>
          <SportsProfile v-if="active === 'profile'" />
          <TicketCenter v-else-if="active === 'ticket'" :admin="account?.role === 'admin'" />
          <SportsSessions v-else-if="active === 'discover' || active === 'manage'" :key="active" :mine="active === 'manage'" />
          <CommunityPage v-else-if="active !== 'dashboard'" :key="active" :page="active as CommunityView" @navigate="switchView" />
        </template>
      </main>
    </div>
    <div v-if="paletteOpen" class="console-palette-backdrop" @click.self="dismissPalette">
      <section class="console-palette" role="dialog" aria-modal="true" aria-label="Search workspace">
        <div class="console-palette-input"><Search :size="20" aria-hidden="true" /><input ref="paletteInput" v-model="paletteSearch" type="search" placeholder="Search sections or sessions" aria-label="Search sections or sessions" maxlength="120"><button type="button" aria-label="Close search" @click="dismissPalette"><X :size="19" aria-hidden="true" /></button></div>
        <div class="console-palette-results"><p>Sections</p><button v-for="item in visibleCommands" :key="item.id" type="button" @click="switchView(item.id)"><component :is="item.icon" :size="18" aria-hidden="true" />{{ item.label }}</button>
          <p>Upcoming sessions</p><button v-for="session in visibleSessions" :key="session.id" type="button" @click="openSession(session)"><CalendarDays :size="18" aria-hidden="true" />{{ session.title }} <small>{{ label(session.sport) }}</small></button>
          <p v-if="paletteLoading" role="status" class="console-empty">Searching sessions…</p>
          <p v-else-if="paletteError" role="alert" class="console-empty">{{ paletteError }}</p>
          <p v-else-if="!visibleCommands.length && !visibleSessions.length" role="status" class="console-empty">No matching sections or upcoming sessions.</p>
        </div><div class="console-palette-hint"><Command :size="14" aria-hidden="true" /> K to open · Esc to close</div>
      </section>
    </div>
  </div>
</template>
