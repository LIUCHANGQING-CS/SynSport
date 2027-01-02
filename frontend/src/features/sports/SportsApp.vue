<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { Award, BarChart3, Bell, CalendarCheck2, CalendarDays, ChevronDown, ChevronRight, Clock3, Command, Compass, History, Home, LogOut, MapPin, Menu, MessageSquare, PanelLeftClose, PanelLeftOpen, Search, Settings, Shield, Trophy, UserRound, Users, X } from 'lucide-vue-next'
import SportsProfile from './SportsProfile.vue'
import SportsSessions from './SportsSessions.vue'
import SportsParticipation from './SportsParticipation.vue'
import MessagesCenter from './MessagesCenter.vue'
import TicketCenter from '../support/TicketCenter.vue'
import CommunityPage from '../community/CommunityPage.vue'
import AdminConsole from '../admin/AdminConsole.vue'
import { api, errorText, label, type Profile, type Session } from './sportsApi'

const tabs = { dashboard: 'Dashboard', discover: 'Sessions', manage: 'My sessions', rsvp: 'RSVP & Bookings', waitlist: 'Waitlist', profile: 'Sports profile', ticket: 'Ticket centre', notifications:'Notifications', partners:'Find partners', facilities:'Facilities', calendar:'Sports calendar', tournaments:'Tournaments', clubs:'Sports clubs', messages:'Direct messages', groupChats:'Session group chats', history:'Activity history', statistics:'Statistics', achievements:'Achievements', settings:'Settings', admin:'Admin console' }
type View = keyof typeof tabs
type CommunityView = Exclude<View, 'dashboard'|'discover'|'manage'|'rsvp'|'waitlist'|'profile'|'ticket'|'groupChats'|'admin'>
const routeByView: Record<View,string> = { dashboard:'/dashboard', discover:'/sports?view=discover',manage:'/sports?view=manage',rsvp:'/sports?view=rsvp',waitlist:'/sports?view=waitlist',profile:'/sports?view=profile',ticket:'/ticket',notifications:'/notifications',partners:'/partners',facilities:'/facilities',calendar:'/calendar',tournaments:'/tournaments',clubs:'/clubs',messages:'/messages',groupChats:'/messages?view=groups',history:'/history',statistics:'/statistics',achievements:'/achievements',settings:'/settings',admin:'/admin' }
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
watch(active, view => { document.title = `${tabs[view]} | SynSport` }, { immediate: true })
const checking = ref(true)
const signedIn = ref(false)
const error = ref('')
const busy = ref(false)
const menuCollapsed = ref(window.innerWidth <= 900)
const navGroups = [
  { id: 'explore', label: 'Explore', icon: Compass, items: ['discover', 'partners', 'facilities', 'clubs', 'tournaments'], landing: 'discover' },
  { id: 'activities', label: 'My Activities', icon: CalendarDays, items: ['manage', 'rsvp', 'waitlist', 'calendar', 'history'], landing: 'manage' },
  { id: 'messages', label: 'Messages', icon: MessageSquare, items: ['messages', 'groupChats'], landing: 'messages' },
  { id: 'profile', label: 'My Profile', icon: UserRound, items: ['profile'], landing: 'profile' },
  { id: 'support', label: 'Settings & Support', icon: Settings, items: ['settings', 'ticket'], landing: 'settings' },
] as const
const workspaceTabs = computed(() => navGroups.find(group => group.id !== 'explore' && group.id !== 'support' && group.items.some(item => item === active.value))?.items ?? [])
const groupOpen = ref<Record<string, boolean>>(Object.fromEntries(navGroups.map(group => [group.id, group.items.some(item => item === active.value)])))
const unreadNotifications = ref(0)
const unreadMessages = ref(0)
const paletteOpen = ref(false)
const accountOpen = ref(false)
const paletteSearch = ref('')
const paletteInput = ref<HTMLInputElement>()
const paletteSessions = ref<Session[]>([])
const paletteLoading = ref(false)
const paletteError = ref('')
const account = ref<{ username: string; account_code: string; role: string }>()
const ownProfile = ref<Pick<Profile, 'display_name' | 'avatar_url'> | null>(null)
const avatarVersion = ref(0)
const avatarFailed = ref(false)
const accountName = computed(() => ownProfile.value?.display_name?.trim() || account.value?.account_code || '')
const accountAvatar = computed(() => ownProfile.value?.avatar_url && !avatarFailed.value
  ? ownProfile.value.avatar_url.split('?')[0] + '?v=' + avatarVersion.value : null)
const upcoming = ref<Session[]>([])
type AttendanceOverview = { id: number; title: string; sport: string; starts_at: string; ends_at: string; status: string; relation: 'organizer' | 'participant'; attendance: 'present' | 'absent' | 'pending' | null; dispute_status: 'none' | 'open' | 'resolved' | null; total: number; recorded: number }
const mySessions = ref<AttendanceOverview[]>([])
type ParticipationStats = { joined: number; attended: number; completed: number; pending: number; disputed: number }
type HistoryItem = { id: number; title: string; sport: string; venue: string; starts_at: string; status: string; relation: 'organizer' | 'participant'; attendance: string | null }
const participation = ref<ParticipationStats>()
const recentActivity = ref<HistoryItem[]>([])
const attendanceRate = computed(() => {
  const stats = participation.value
  if (!stats) return null
  const decided = stats.completed - stats.pending - stats.disputed
  return decided > 0 ? Math.round(stats.attended / decided * 100) : null
})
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
    await loadOwnProfile()
    try {
      const stored = JSON.parse(sessionStorage.getItem('synsport:recent-views') || '[]')
      if (Array.isArray(stored)) recentViews.value = stored.filter((view): view is View => typeof view === 'string' && Object.hasOwn(tabs, view)).slice(0, 3)
    } catch {  }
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
  } catch {  }
  try {
    const [direct, groups] = await Promise.all([
      api<{ conversations: { unread: number }[] }>('community/messages'),
      api<{ chats: { unread: number }[] }>('sports/group-chats'),
    ])
    unreadMessages.value = direct.conversations.reduce((sum, item) => sum + item.unread, 0)
      + groups.chats.reduce((sum, item) => sum + item.unread, 0)
  } catch {  }
}

async function loadOwnProfile() {
  try {
    const result = await api<{ profile: Profile | null }>('sports/profiles/me')
    ownProfile.value = result.profile
    avatarFailed.value = false
    avatarVersion.value = Date.now()
  } catch {

  }
}

async function loadResources() {
  const request = ++resourceRequest
  resourcesLoading.value = true
  resourceError.value = ''
  try {
    const [future, overview, statistics, historyData] = await Promise.all([
      api<{ activities: Session[] }>('sports/activities?mine=false&limit=6'),
      api<{ sessions: AttendanceOverview[] }>('sports/activities/attendance-overview'),
      api<ParticipationStats>('community/statistics'),
      api<{ sessions: HistoryItem[] }>('community/history'),
    ])
    if (request !== resourceRequest) return
    upcoming.value = future.activities
    mySessions.value = overview.sessions
    participation.value = statistics
    recentActivity.value = historyData.sessions.slice(0, 3)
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
  try { sessionStorage.setItem('synsport:recent-views', JSON.stringify(recentViews.value)) } catch {  }
  paletteOpen.value = false
  if (innerWidth <= 900) menuCollapsed.value = true
}

function openSession(session: Session) {
  paletteOpen.value = false
  location.assign('/sports?view=discover&activity=' + encodeURIComponent(session.id))
}

function openMySession(session: AttendanceOverview, attendance = false) {
  location.assign('/sports?view=manage&activity=' + encodeURIComponent(session.id) + (attendance ? '&attendance=1' : ''))
}

function sessionAttendance(session: AttendanceOverview) {
  if (session.status === 'cancelled') return 'Cancelled'
  if (session.status === 'draft') return 'Draft'
  if (Date.parse(session.ends_at) > Date.now()) return 'Upcoming'
  if (session.relation === 'organizer') return session.recorded < session.total ? 'Pending attendance' : 'Attendance complete'
  if (session.dispute_status === 'open') return 'Correction requested'
  return session.attendance === 'pending' ? 'Pending attendance' : session.attendance === 'present' ? 'Present' : 'Absent'
}

async function openPalette() {
  paletteSearch.value = ''
  paletteOpen.value = true
  await nextTick()
  paletteInput.value?.focus()
}

function onShortcut(event: KeyboardEvent) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    void openPalette()
  } else if (event.key === 'Escape' && paletteOpen.value) {
    paletteOpen.value = false
  } else if (event.key === 'Escape' && accountOpen.value) {
    accountOpen.value = false
  } else if (event.key === 'Escape' && !menuCollapsed.value && window.innerWidth <= 960) {
    menuCollapsed.value = true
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
}</script>

<template>
  <div class="console-shell" :class="{ 'console-shell-collapsed': menuCollapsed }">
    <a class="skip-content" href="#sports-main">Skip to content</a>
    <aside v-if="signedIn" id="sports-navigation" class="console-sidebar" :class="{ 'console-sidebar-collapsed': menuCollapsed }" aria-label="Sports workspace">
      <div class="console-brand-row">
        <a href="/dashboard" class="console-brand-toggle" aria-label="SynSport dashboard" @click.prevent="switchView('dashboard')"><img src="/synsport-mark.png" alt="" width="34" height="34"></a>
        <a v-if="!menuCollapsed" href="/dashboard" class="console-brand-name" @click.prevent="switchView('dashboard')">SynSport</a>
      </div>
      <div v-if="!menuCollapsed" class="console-sidebar-body">
        <nav aria-label="Overview" class="console-nav-group">
          <button type="button" class="console-nav-link" :aria-current="active === 'dashboard' ? 'page' : undefined" @click="switchView('dashboard')"><Home :size="17" aria-hidden="true" />Dashboard</button>
        </nav>
        <nav v-for="group in navGroups" :key="group.id" :aria-label="group.label" class="console-nav-group">
          <template v-if="group.id === 'profile'">
            <button type="button" class="console-nav-link" :aria-current="active === 'achievements' ? 'page' : undefined" @click="switchView('achievements')"><Award :size="17" aria-hidden="true" />Achievements</button>
            <button type="button" class="console-nav-link" :aria-current="active === 'statistics' ? 'page' : undefined" @click="switchView('statistics')"><BarChart3 :size="17" aria-hidden="true" />Statistics</button>
          </template>
          <button v-if="group.id === 'explore' || group.id === 'support'" type="button" class="console-nav-link console-nav-parent console-group-toggle" :aria-controls="'navigation-' + group.id" :aria-expanded="groupOpen[group.id]" @click="groupOpen[group.id] = !groupOpen[group.id]"><component :is="group.icon" :size="17" aria-hidden="true" />{{ group.label }}<ChevronDown v-if="groupOpen[group.id]" :size="15" aria-hidden="true" /><ChevronRight v-else :size="15" aria-hidden="true" /></button>
          <button v-else type="button" class="console-nav-link console-nav-parent" :aria-current="group.items.some(item => item === active) ? 'page' : undefined" @click="switchView(group.landing as View)"><component :is="group.icon" :size="17" aria-hidden="true" />{{ group.label }}<span v-if="group.id === 'messages' && unreadMessages" class="dashboard-nav-badge">{{ unreadMessages > 99 ? '99+' : unreadMessages }}</span></button>
          <div v-if="(group.id === 'explore' || group.id === 'support') && groupOpen[group.id]" :id="'navigation-' + group.id" class="console-nav-children"><button v-for="view in group.items" :key="view" type="button" class="console-nav-link" :aria-current="active === view ? 'page' : undefined" @click="switchView(view as View)">{{ tabs[view] }}</button></div>
        </nav>
        <nav v-if="account?.role === 'admin'" aria-label="Administration" class="console-nav-group">
          <button type="button" class="console-nav-link" :aria-current="active === 'admin' ? 'page' : undefined" @click="switchView('admin')"><Shield :size="17" aria-hidden="true" />Admin console</button>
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
        <span v-else class="console-toolbar-title">{{ ['manage','rsvp','waitlist','calendar','history'].includes(active) ? 'My Activities' : tabs[active] }}</span>
        <div class="console-toolbar-actions">
          <button v-if="signedIn" type="button" class="console-toolbar-search" @click="openPalette"><Search :size="16" aria-hidden="true" /> Search <kbd>⌘K</kbd></button>
          <button v-if="signedIn" type="button" class="console-notification-button" :aria-label="unreadNotifications ? `Notifications, ${unreadNotifications} unread` : 'Notifications'" @click="switchView('notifications')"><Bell :size="19" aria-hidden="true" /><span v-if="unreadNotifications" class="console-unread-badge">{{ unreadNotifications > 99 ? '99+' : unreadNotifications }}</span></button>
          <button v-if="signedIn" type="button" class="console-account" :aria-label="accountName + ' account menu'" aria-controls="sports-account-menu" :aria-expanded="accountOpen" @click="accountOpen = !accountOpen">
            <span class="console-account-name">{{ accountName }}</span><span class="console-account-avatar"><img v-if="accountAvatar" :src="accountAvatar" alt="" @error="avatarFailed = true"><span v-else aria-hidden="true">{{ accountName.slice(0, 1).toUpperCase() }}</span></span><ChevronDown :size="14" aria-hidden="true" />
          </button>
          <a v-else href="/login?next=/dashboard" class="console-account">Sign in</a>
          <Transition name="pop-fade">
            <div v-if="accountOpen" id="sports-account-menu" class="console-account-menu">
              <div class="console-account-menu-identity"><span class="console-account-avatar"><img v-if="accountAvatar" :src="accountAvatar" alt="" @error="avatarFailed = true"><span v-else aria-hidden="true">{{ accountName.slice(0, 1).toUpperCase() }}</span></span><span><strong>{{ accountName || 'SynSport member' }}</strong><small>{{ account?.account_code }}{{ ownProfile ? '' : ' · Set up your profile' }}</small></span></div>
              <button type="button" @click="switchView('profile'); accountOpen = false"><UserRound :size="17" aria-hidden="true" />Sports profile</button>
              <button type="button" :disabled="busy" @click="signOut"><LogOut :size="17" aria-hidden="true" />Sign out</button>
            </div>
          </Transition>
        </div>
      </header>
      <main id="sports-main" class="console-main" :class="{ 'console-main-flush': active === 'messages' || active === 'groupChats' }" tabindex="-1">
        <p v-if="checking" role="status">Checking your account…</p>
        <p v-if="error" role="alert" class="notice notice-error">{{ error }}</p>
        <template v-if="signedIn">
          <nav v-if="workspaceTabs.length > 1 && active !== 'messages' && active !== 'groupChats'" class="console-workspace-tabs" :aria-label="'Sections within ' + (navGroups.find(group => group.items.some(item => item === active))?.label ?? 'workspace')">
            <button v-for="view in workspaceTabs" :key="view" type="button" :aria-current="active === view ? 'page' : undefined" @click="switchView(view as View)">{{ tabs[view] }}</button>
          </nav>
          <Transition name="view-fade" mode="out-in">
            <section v-if="active === 'dashboard'" key="dashboard" aria-labelledby="dashboard-title" class="console-overview dashboard-redesign">
            <header class="dashboard-hero">
              <div><p class="console-eyebrow">Workspace / Overview</p><h1 id="dashboard-title">Good to see you{{ accountName ? ', ' + accountName : '' }}.</h1>
                <p>Find the right game, manage your sessions, track your participation, and earn achievements.</p></div>
            </header>
            <button type="button" class="console-global-search" @click="openPalette"><Search :size="20" aria-hidden="true" /><span>Search sessions, sports or venues</span><kbd>⌘ K</kbd></button>
            <section class="console-section dashboard-quick" aria-labelledby="quick-title"><div class="console-section-heading"><h2 id="quick-title">Quick access</h2></div>
              <div class="console-quick-grid">
                <button type="button" @click="switchView('discover')"><Compass :size="26" aria-hidden="true" /><strong>Discover sessions</strong><span>Browse games near you</span><ChevronRight :size="18" aria-hidden="true" /></button>
                <button type="button" @click="switchView('manage')"><CalendarDays :size="26" aria-hidden="true" /><strong>My sessions</strong><span>Organise and manage</span><ChevronRight :size="18" aria-hidden="true" /></button>
                <button type="button" class="dashboard-quick-attendance" @click="mySessions.some(item => item.relation === 'organizer' && item.status === 'published' && Date.parse(item.ends_at) <= Date.now()) ? openMySession(mySessions.find(item => item.relation === 'organizer' && item.status === 'published' && Date.parse(item.ends_at) <= Date.now())!, true) : switchView('history')"><CalendarCheck2 :size="26" aria-hidden="true" /><strong>Attendance</strong><span>Record and view attendance</span><ChevronRight :size="18" aria-hidden="true" /></button>
                <button type="button" @click="switchView('achievements')"><Trophy :size="26" aria-hidden="true" /><strong>Achievements</strong><span>View progress and rewards</span><ChevronRight :size="18" aria-hidden="true" /></button>
              </div>
            </section>
            <div class="console-resource-grid dashboard-main-grid">
              <div class="dashboard-primary-column">
                <section class="console-section" aria-labelledby="mine-title"><div class="console-section-heading"><h2 id="mine-title">Your sessions</h2><button type="button" @click="switchView('manage')">Manage <ChevronRight :size="16" aria-hidden="true" /></button></div>
                  <p v-if="resourcesLoading" role="status" class="console-empty">Loading sessions…</p>
                  <p v-else-if="resourceError" role="alert" class="console-empty">{{ resourceError }} <button type="button" @click="loadResources">Retry</button></p>
                  <p v-else-if="!mySessions.length" class="console-empty dashboard-panel">Sessions you organise or join will appear here.</p>
                  <ul v-else class="dashboard-session-list"><li v-for="session in mySessions.slice(0, 4)" :key="session.id">
                    <div class="dashboard-sport-icon"><CalendarCheck2 :size="22" aria-hidden="true" /></div>
                    <div class="dashboard-session-info"><button type="button" class="dashboard-session-title" @click="session.relation === 'organizer' ? openMySession(session) : switchView('history')">{{ session.title }}</button><p>{{ session.relation === 'organizer' ? 'Organiser' : 'Participant' }} · {{ Date.parse(session.ends_at) <= Date.now() ? 'Completed' : 'Upcoming' }} · {{ label(session.sport) }}</p><small><CalendarDays :size="14" aria-hidden="true" /> {{ campusDate.format(new Date(session.starts_at)) }}</small></div>
                    <div class="dashboard-session-actions"><span class="dashboard-status" :class="{ complete: sessionAttendance(session) === 'Attendance complete', pending: sessionAttendance(session) === 'Pending attendance' }">{{ sessionAttendance(session) }}</span><small v-if="session.relation === 'organizer' && session.status === 'published' && Date.parse(session.ends_at) <= Date.now()">{{ session.recorded }} / {{ session.total }} recorded</small><button v-if="session.relation === 'organizer' && session.status === 'published' && Date.parse(session.ends_at) <= Date.now()" type="button" @click="openMySession(session, true)">{{ session.recorded < session.total ? 'Record attendance' : 'View attendance records' }}</button><button v-else-if="session.relation === 'participant' && Date.parse(session.ends_at) <= Date.now()" type="button" @click="switchView('history')">View history</button></div>
                  </li></ul>
                </section>
                <section class="console-section" aria-labelledby="upcoming-title"><div class="console-section-heading"><h2 id="upcoming-title">Upcoming sessions</h2><button type="button" @click="switchView('discover')">View all <ChevronRight :size="16" aria-hidden="true" /></button></div>
                  <p v-if="resourcesLoading" role="status" class="console-empty">Loading sessions…</p><p v-else-if="resourceError" role="alert" class="console-empty">{{ resourceError }} <button type="button" @click="loadResources">Retry</button></p><p v-else-if="!upcoming.length" class="console-empty dashboard-panel">No upcoming sessions are published yet.</p>
                  <ul v-else class="dashboard-upcoming-list"><li v-for="session in upcoming.slice(0, 4)" :key="session.id"><button type="button" @click="openSession(session)"><span class="dashboard-sport-icon"><CalendarDays :size="20" aria-hidden="true" /></span><span><strong>{{ session.title }}</strong><small>{{ label(session.sport) }} · {{ session.venue }}</small></span><time :datetime="session.starts_at">{{ campusDate.format(new Date(session.starts_at)) }}</time><ChevronRight :size="16" aria-hidden="true" /></button></li></ul>
                </section>
              </div>
              <div class="dashboard-secondary-column">
                <section class="dashboard-panel dashboard-summary" aria-labelledby="summary-title"><div class="console-section-heading"><h2 id="summary-title"><BarChart3 :size="19" aria-hidden="true" />Participation summary</h2><button type="button" @click="switchView('statistics')">All time <ChevronRight :size="16" aria-hidden="true" /></button></div>
                  <p v-if="resourcesLoading" role="status" class="console-empty">Loading summary…</p><div v-else-if="participation" class="dashboard-metrics"><div><strong>{{ participation.joined }}</strong><span>Sessions joined</span></div><div><strong>{{ participation.attended }}</strong><span>Verified attended</span></div><div><strong>{{ attendanceRate === null ? '—' : attendanceRate + '%' }}</strong><span>Attendance rate</span></div></div><p v-if="participation && attendanceRate === null" class="dashboard-metric-note">Rate appears after attendance decisions are recorded.</p>
                </section>
                <section class="dashboard-panel dashboard-recent" aria-labelledby="activity-title"><div class="console-section-heading"><h2 id="activity-title"><Clock3 :size="19" aria-hidden="true" />Recent activity</h2><button type="button" @click="switchView('history')">View all <ChevronRight :size="16" aria-hidden="true" /></button></div>
                  <p v-if="resourcesLoading" role="status" class="console-empty">Loading activity…</p><p v-else-if="!recentActivity.length" class="console-empty">Completed sessions will appear here.</p><ul v-else><li v-for="item in recentActivity" :key="item.id"><CalendarCheck2 :size="19" aria-hidden="true" /><span>{{ item.relation === 'organizer' ? 'Organised session' : item.attendance === 'pending' ? 'Joined session' : 'Attendance ' + item.attendance }} — <strong>{{ item.title }}</strong></span><time :datetime="item.starts_at">{{ campusDate.format(new Date(item.starts_at)) }}</time></li></ul>
                </section>
              </div>
            </div>
          </section>
          <SportsProfile v-else-if="active === 'profile'" key="profile" @profile-changed="loadOwnProfile" />
          <TicketCenter v-else-if="active === 'ticket'" key="ticket" :admin="account?.role === 'admin'" />
          <AdminConsole v-else-if="active === 'admin'" key="admin" />
          <SportsSessions v-else-if="active === 'discover' || active === 'manage'" :key="active" :mine="active === 'manage'" />
          <SportsParticipation v-else-if="active === 'rsvp' || active === 'waitlist'" :key="active" :state="active === 'rsvp' ? 'confirmed' : 'waitlisted'" />
          <MessagesCenter v-else-if="active === 'messages' || active === 'groupChats'" :key="active" :initial-focus="active === 'groupChats' ? 'groups' : 'all'" @messages-changed="loadUnread" />
          <CommunityPage v-else :key="active" :page="active as CommunityView" @navigate="switchView" @notifications-changed="loadUnread" />
          </Transition>
        </template>
      </main>
    </div>
    <Transition name="modal-fade">
      <div v-if="paletteOpen" class="console-palette-backdrop" @click.self="paletteOpen = false">
        <section class="console-palette" role="dialog" aria-modal="true" aria-label="Search workspace">
          <div class="console-palette-input"><Search :size="20" aria-hidden="true" /><input ref="paletteInput" v-model="paletteSearch" type="search" placeholder="Search sections or sessions" aria-label="Search sections or sessions" maxlength="120"><button type="button" aria-label="Close search" @click="paletteOpen = false"><X :size="19" aria-hidden="true" /></button></div>
          <div class="console-palette-results"><p>Sections</p><button v-for="item in visibleCommands" :key="item.id" type="button" @click="switchView(item.id)"><component :is="item.icon" :size="18" aria-hidden="true" />{{ item.label }}</button>
            <p>Upcoming sessions</p><button v-for="session in visibleSessions" :key="session.id" type="button" @click="openSession(session)"><CalendarDays :size="18" aria-hidden="true" />{{ session.title }} <small>{{ label(session.sport) }}</small></button>
            <p v-if="paletteLoading" role="status" class="console-empty">Searching sessions…</p>
            <p v-else-if="paletteError" role="alert" class="console-empty">{{ paletteError }}</p>
            <p v-else-if="!visibleCommands.length && !visibleSessions.length" role="status" class="console-empty">No matching sections or upcoming sessions.</p>
          </div><div class="console-palette-hint"><Command :size="14" aria-hidden="true" /> K to open · Esc to close</div>
        </section>
      </div>
    </Transition>
  </div>
</template>
