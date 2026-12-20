<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { Award, BarChart3, Bell, CalendarDays, ChevronDown, ChevronRight, Command, Compass, History, Home, LogOut, MapPin, Menu, MessageSquare, PanelLeftClose, PanelLeftOpen, Search, Settings, Trophy, UserRound, Users, X } from 'lucide-vue-next'
import SportsProfile from './SportsProfile.vue'
import SportsSessions from './SportsSessions.vue'
import SportsParticipation from './SportsParticipation.vue'
import SessionGroupChats from './SessionGroupChats.vue'
import TicketCenter from '../support/TicketCenter.vue'
import CommunityPage from '../community/CommunityPage.vue'
import { api, errorText, label, type Session } from './sportsApi'

const tabs = { dashboard: 'Dashboard', discover: 'Sessions', manage: 'My sessions', rsvp: 'RSVP & Bookings', waitlist: 'Waitlist', profile: 'Sports profile', ticket: 'Ticket centre', notifications:'Notifications', partners:'Find partners', facilities:'Facilities', calendar:'Sports calendar', tournaments:'Tournaments', clubs:'Sports clubs', messages:'Direct messages', groupChats:'Session group chats', history:'Activity history', statistics:'Statistics', achievements:'Achievements', settings:'Settings' }
type View = keyof typeof tabs
type CommunityView = Exclude<View, 'dashboard'|'discover'|'manage'|'rsvp'|'waitlist'|'profile'|'ticket'|'groupChats'>
const routeByView: Record<View,string> = { dashboard:'/dashboard', discover:'/sports?view=discover',manage:'/sports?view=manage',rsvp:'/sports?view=rsvp',waitlist:'/sports?view=waitlist',profile:'/sports?view=profile',ticket:'/ticket',notifications:'/notifications',partners:'/partners',facilities:'/facilities',calendar:'/calendar',tournaments:'/tournaments',clubs:'/clubs',messages:'/messages',groupChats:'/messages?view=groups',history:'/history',statistics:'/statistics',achievements:'/achievements',settings:'/settings' }
const navigation = [
  { id: 'dashboard', label: tabs.dashboard, icon: Home },
  { id: 'discover', label: tabs.discover, icon: Compass },
  { id: 'manage', label: tabs.manage, icon: CalendarDays },
  { id: 'rsvp', label: tabs.rsvp, icon: CalendarDays },
  { id: 'waitlist', label: tabs.waitlist, icon: History },
  { id: 'profile', label: tabs.profile, icon: UserRound },
  { id: 'ticket', label: tabs.ticket, icon: MessageSquare },
  { id:'notifications',label:tabs.notifications,icon:Bell },{ id:'partners',label:tabs.partners,icon:Users },{ id:'facilities',label:tabs.facilities,icon:MapPin },{ id:'calendar',label:tabs.calendar,icon:CalendarDays },{ id:'tournaments',label:tabs.tournaments,icon:Trophy },{ id:'clubs',label:tabs.clubs,icon:Users },{ id:'messages',label:tabs.messages,icon:MessageSquare },{ id:'groupChats',label:tabs.groupChats,icon:MessageSquare },{ id:'history',label:tabs.history,icon:History },{ id:'statistics',label:tabs.statistics,icon:BarChart3 },{ id:'achievements',label:tabs.achievements,icon:Award },{ id:'settings',label:tabs.settings,icon:Settings },
] as const
const requested = new URLSearchParams(location.search).get('view')
const directView = (Object.keys(routeByView) as View[]).find(view => routeByView[view] === location.pathname)
const active = ref<View>((location.pathname === '/messages' && requested === 'groups' ? 'groupChats' : directView) ?? (requested === 'manage' || requested === 'profile' || requested === 'rsvp' || requested === 'waitlist' ? requested : 'discover'))
const checking = ref(true)
const signedIn = ref(false)
const error = ref('')
const busy = ref(false)
const menuCollapsed = ref(window.innerWidth < 768)
const navGroups = [
  { id: 'explore', label: 'Explore', icon: Compass, items: ['discover', 'partners', 'facilities', 'clubs', 'tournaments'] },
  { id: 'activities', label: 'My Activities', icon: CalendarDays, items: ['manage', 'rsvp', 'waitlist', 'calendar', 'history'] },
  { id: 'messages', label: 'Messages', icon: MessageSquare, items: ['messages', 'groupChats'] },
  { id: 'profile', label: 'My Profile', icon: UserRound, items: ['profile', 'statistics', 'achievements'] },
  { id: 'support', label: 'Settings & Support', icon: Settings, items: ['settings', 'ticket'] },
] as const
const groupOpen = ref<Record<string, boolean>>(Object.fromEntries(navGroups.map(group => [group.id, group.items.some(item => item === active.value)])))
const unreadNotifications = ref(0)
const paletteOpen = ref(false)
const accountOpen = ref(false)
const paletteSearch = ref('')
const paletteInput = ref<HTMLInputElement>()
const paletteSessions = ref<Session[]>([])
const paletteLoading = ref(false)
const paletteError = ref('')
const account = ref<{ username: string; account_code: string; role: string }>()
const accountName = computed(() => {
  const username = account.value?.username ?? ''
  return username.startsWith('email-') ? '' : username
})
const upcoming = ref<Session[]>([])
const mine = ref<Session[]>([])
const resourceError = ref('')
const resourcesLoading = ref(true)
let resourceRequest = 0
const recentViews = ref<View[]>([])
const visibleCommands = computed(() => navigation.filter(item => item.label.toLowerCase().includes(paletteSearch.value.trim().toLowerCase())))
const visibleSessions = computed(() => (paletteSearch.value.trim() ? paletteSessions.value : upcoming.value).filter(item =>
  [item.title, item.venue, item.sport].some(value => value.toLowerCase().includes(paletteSearch.value.trim().toLowerCase()))).slice(0, 5))
const campusDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })
let paletteTimer: number | undefined
let unreadTimer: number | undefined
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
    await Promise.all([loadResources(), loadUnread()])
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    checking.value = false
  }
  document.addEventListener('keydown', onShortcut)
  document.addEventListener('visibilitychange', refreshUnreadOnReturn)
  window.addEventListener('focus', refreshUnreadOnReturn)
  unreadTimer = window.setInterval(refreshUnreadOnReturn, 30_000)
})
onUnmounted(() => {
  document.removeEventListener('keydown', onShortcut)
  document.removeEventListener('visibilitychange', refreshUnreadOnReturn)
  window.removeEventListener('focus', refreshUnreadOnReturn)
  window.clearTimeout(paletteTimer)
  window.clearInterval(unreadTimer)
})

function refreshUnreadOnReturn() {
  if (signedIn.value && !document.hidden) void loadUnread()
}

async function loadUnread() {
  try {
    const result = await api<{ notifications: { read_at: string | null }[] }>('community/notifications')
    unreadNotifications.value = result.notifications.filter(item => !item.read_at).length
  } catch { /* Notifications remain available even if the badge cannot load. */ }
}

async function loadResources() {
  const request = ++resourceRequest
  resourcesLoading.value = true
  resourceError.value = ''
  try {
    const [future, organized] = await Promise.all([
      api<{ activities: Session[] }>('sports/activities?mine=false&limit=6'),
      api<{ activities: Session[] }>('sports/activities?mine=true&limit=6'),
    ])
    if (request !== resourceRequest) return
    upcoming.value = future.activities
    mine.value = organized.activities
  } catch (cause) {
    if (request === resourceRequest) resourceError.value = errorText(cause)
  } finally {
    if (request === resourceRequest) resourcesLoading.value = false
  }
}

function switchView(view: View) {
  if (view === 'dashboard' && active.value !== view) void loadResources()
  active.value = view
  const group = navGroups.find(item => item.items.some(entry => entry === view))
  if (group) groupOpen.value[group.id] = true
  if (view === 'notifications') void loadUnread()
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
        <nav aria-label="Overview" class="console-nav-group">
          <button type="button" class="console-nav-link" :aria-current="active === 'dashboard' ? 'page' : undefined" @click="switchView('dashboard')"><Home :size="17" aria-hidden="true" />Dashboard</button>
        </nav>
        <nav v-for="group in navGroups" :key="group.id" :aria-label="group.label" class="console-nav-group">
          <button type="button" class="console-nav-link console-nav-parent console-group-toggle" :aria-controls="'navigation-' + group.id" :aria-expanded="groupOpen[group.id]" @click="groupOpen[group.id] = !groupOpen[group.id]"><component :is="group.icon" :size="17" aria-hidden="true" />{{ group.label }}<ChevronDown v-if="groupOpen[group.id]" :size="15" aria-hidden="true" /><ChevronRight v-else :size="15" aria-hidden="true" /></button>
          <div v-if="groupOpen[group.id]" :id="'navigation-' + group.id" class="console-nav-children"><button v-for="view in group.items" :key="view" type="button" class="console-nav-link" :aria-current="active === view ? 'page' : undefined" @click="switchView(view as View)">{{ tabs[view] }}</button></div>
        </nav>
      </div>
      <div class="console-sidebar-footer"><button type="button" class="console-icon-button" aria-controls="sports-navigation"
        :aria-expanded="!menuCollapsed" :aria-label="menuCollapsed ? 'Expand navigation' : 'Collapse navigation'"
        :title="menuCollapsed ? 'Expand navigation' : 'Collapse navigation'" @click="menuCollapsed = !menuCollapsed">
        <PanelLeftOpen v-if="menuCollapsed" :size="20" aria-hidden="true" /><PanelLeftClose v-else :size="20" aria-hidden="true" /></button></div>
    </aside>
    <button v-if="signedIn && !menuCollapsed" type="button" class="console-mobile-backdrop" aria-label="Close navigation" @click="menuCollapsed = true"></button>
    <div class="console-content">
      <header class="console-toolbar">
        <button v-if="signedIn && menuCollapsed" type="button" class="console-icon-button" aria-label="Expand navigation" aria-controls="sports-navigation"
          :aria-expanded="false" @click="menuCollapsed = false"><Menu :size="20" aria-hidden="true" /></button>
        <a v-if="!signedIn" class="console-brand-name" href="/">SynSport</a>
        <span v-else class="console-toolbar-title">{{ tabs[active] }}</span>
        <div class="console-toolbar-actions">
          <button v-if="signedIn" type="button" class="console-toolbar-search" @click="openPalette"><Search :size="16" aria-hidden="true" /> Search <kbd>⌘K</kbd></button>
          <button v-if="signedIn" type="button" class="console-notification-button" :aria-label="unreadNotifications ? `Notifications, ${unreadNotifications} unread` : 'Notifications'" @click="switchView('notifications')"><Bell :size="19" aria-hidden="true" /><span v-if="unreadNotifications" class="console-unread-badge">{{ unreadNotifications > 99 ? '99+' : unreadNotifications }}</span></button>
          <button v-if="signedIn" type="button" class="console-account" aria-controls="sports-account-menu" :aria-expanded="accountOpen" @click="accountOpen = !accountOpen">
            <span>{{ account?.account_code || 'Account' }}</span><UserRound :size="18" aria-hidden="true" /><span class="sr-only">Account menu</span>
          </button>
          <a v-else href="/login?next=/dashboard" class="console-account">Sign in</a>
          <div v-if="accountOpen" id="sports-account-menu" class="console-account-menu">
            <div><strong>{{ accountName || 'SynSport member' }}</strong><small>{{ account?.account_code }}</small></div>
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
            <div class="console-page-heading"><div><p class="console-eyebrow">Workspace / Overview</p><h1 id="dashboard-title">Good to see you{{ accountName ? ', ' + accountName : '' }}.</h1>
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
          <SportsParticipation v-else-if="active === 'rsvp' || active === 'waitlist'" :state="active === 'rsvp' ? 'confirmed' : 'waitlisted'" />
          <SessionGroupChats v-else-if="active === 'groupChats'" />
          <CommunityPage v-else-if="active !== 'dashboard'" :key="active" :page="active as CommunityView" @navigate="switchView" @notifications-changed="loadUnread" />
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
