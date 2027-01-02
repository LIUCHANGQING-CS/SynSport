<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  AlertCircle,
  Ban,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Flag,
  LayoutDashboard,
  RefreshCw,
  Search,
  Shield,
  Users,
} from 'lucide-vue-next'
import { api, errorText, label } from '../sports/sportsApi'

type Tab = 'overview' | 'users' | 'activities' | 'reports' | 'audit'
type Overview = {
  users: number
  verified_emails: number
  active_sessions: number
  activities: number
  published_activities: number
  clubs: number
  tournaments: number
  open_reports: number
  tickets: number
}
type AdminUser = {
  id: number
  account_code: string
  role: string
  email: string | null
  display_name: string | null
  visibility: string
  organized_count: number
  joined_count: number
  active_sessions: number
}
type AdminActivity = {
  id: number
  title: string
  sport: string
  skill: string
  venue: string
  starts_at: string
  capacity: number
  status: 'draft' | 'published' | 'cancelled'
  organizer_code: string
  participant_count: number
}
type AdminReport = {
  id: number
  target_type: string
  target_ref: string
  reason: string
  details: string
  status: 'open' | 'reviewed' | 'resolved' | 'dismissed'
  resolution_note: string
  created_at: string
  reporter_code: string
}
type AuditEvent = {
  id: number
  actor: number | null
  actor_code: string | null
  event: string
  target: string
  detail: string
  created: string
}

const activeTab = ref<Tab>('overview')
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')

const overview = ref<Overview | null>(null)
const users = ref<AdminUser[]>([])
const activities = ref<AdminActivity[]>([])
const reports = ref<AdminReport[]>([])
const auditEvents = ref<AuditEvent[]>([])

const userQuery = ref('')
const activityQuery = ref('')
const activityStatus = ref<'' | 'draft' | 'published' | 'cancelled'>('')
const reportStatus = ref<'' | 'open' | 'reviewed' | 'resolved' | 'dismissed'>('open')
const auditQuery = ref('')
const resolutionNotes = ref<Record<number, string>>({})

const campusDate = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'Asia/Kuala_Lumpur',
})

function normalize(value: string) {
  return value.endsWith('Z') || value.includes('+') ? value : value.replace(' ', 'T') + 'Z'
}

const tabs = computed(() => [
  { id: 'overview' as const, label: 'Overview', icon: LayoutDashboard },
  { id: 'users' as const, label: 'Users', icon: Users },
  { id: 'activities' as const, label: 'Sessions', icon: CalendarDays },
  { id: 'reports' as const, label: 'Reports', icon: Flag, badge: overview.value?.open_reports || 0 },
  { id: 'audit' as const, label: 'Audit log', icon: ClipboardList },
])

async function loadTab(tab = activeTab.value) {
  loading.value = true
  error.value = ''
  try {
    if (tab === 'overview') {
      overview.value = await api<Overview>('admin/overview')
    } else if (tab === 'users') {
      const qs = userQuery.value.trim() ? '?q=' + encodeURIComponent(userQuery.value.trim()) : ''
      users.value = (await api<{ users: AdminUser[] }>('admin/users' + qs)).users
    } else if (tab === 'activities') {
      const params = new URLSearchParams()
      if (activityStatus.value) params.set('status', activityStatus.value)
      if (activityQuery.value.trim()) params.set('q', activityQuery.value.trim())
      const qs = params.toString() ? '?' + params.toString() : ''
      activities.value = (await api<{ activities: AdminActivity[] }>('admin/activities' + qs)).activities
    } else if (tab === 'reports') {
      const qs = reportStatus.value ? '?status=' + reportStatus.value : ''
      reports.value = (await api<{ reports: AdminReport[] }>('admin/reports' + qs)).reports
    } else {
      const qs = auditQuery.value.trim() ? '?event=' + encodeURIComponent(auditQuery.value.trim()) : ''
      auditEvents.value = (await api<{ events: AuditEvent[] }>('admin/audit' + qs)).events
    }
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    loading.value = false
  }
}

function switchTab(tab: Tab) {
  activeTab.value = tab
  notice.value = ''
  void loadTab(tab)
}

async function cancelActivity(item: AdminActivity) {
  const reason = window.prompt(`Reason for cancelling "${item.title}":`, 'Policy or safety review')
  if (!reason || reason.trim().length < 3) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await api(`admin/activities/${item.id}/cancel`, 'POST', { reason: reason.trim() })
    notice.value = `Session "${item.title}" cancelled.`
    await Promise.all([loadTab('activities'), api<Overview>('admin/overview').then(d => { overview.value = d })])
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}

async function resolveReport(report: AdminReport, status: 'reviewed' | 'resolved' | 'dismissed') {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await api(`admin/reports/${report.id}/resolve`, 'POST', {
      status,
      note: (resolutionNotes.value[report.id] || '').trim(),
    })
    resolutionNotes.value[report.id] = ''
    notice.value = `Report #${report.id} marked ${status}.`
    await Promise.all([loadTab('reports'), api<Overview>('admin/overview').then(d => { overview.value = d })])
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  void loadTab('overview')
})</script>

<template>
  <section class="adm-page" aria-labelledby="adm-title">
    <header class="adm-header">
      <div>
        <p class="console-eyebrow"><Shield :size="12" aria-hidden="true" /> SynSport / Administration</p>
        <h1 id="adm-title">Admin console</h1>
        <p class="adm-subtitle">Monitor users, sessions, safety reports, and immutable audit events.</p>
      </div>
      <button type="button" class="adm-btn-secondary" :disabled="loading" @click="loadTab()">
        <RefreshCw :size="14" aria-hidden="true" />
        <span>Refresh</span>
      </button>
    </header>

    <nav class="adm-tabs" aria-label="Administration sections">
      <button
        v-for="tab in tabs"
        :key="tab.id"
        type="button"
        :aria-current="activeTab === tab.id ? 'page' : undefined"
        @click="switchTab(tab.id)"
      >
        <component :is="tab.icon" :size="15" aria-hidden="true" />
        <span>{{ tab.label }}</span>
        <em v-if="tab.badge">{{ tab.badge }}</em>
      </button>
    </nav>

    <div v-if="error" class="adm-alert is-error" role="alert">
      <AlertCircle :size="16" aria-hidden="true" />
      <span>{{ error }}</span>
    </div>
    <div v-if="notice" class="adm-alert is-success" role="status">
      <CheckCircle2 :size="16" aria-hidden="true" />
      <span>{{ notice }}</span>
    </div>

    <p v-if="loading" class="adm-loading" role="status">Loading…</p>

    <div v-else-if="activeTab === 'overview' && overview" class="adm-kpis">
      <article class="adm-kpi"><span>Total accounts</span><strong>{{ overview.users }}</strong><small>{{ overview.verified_emails }} verified emails</small></article>
      <article class="adm-kpi"><span>Active sessions</span><strong>{{ overview.active_sessions }}</strong><small>Signed-in browsers</small></article>
      <article class="adm-kpi"><span>Sports sessions</span><strong>{{ overview.activities }}</strong><small>{{ overview.published_activities }} published</small></article>
      <article class="adm-kpi"><span>Open reports</span><strong :class="{ 'is-warn': overview.open_reports > 0 }">{{ overview.open_reports }}</strong><small>Awaiting review</small></article>
      <article class="adm-kpi"><span>Clubs &amp; tournaments</span><strong>{{ overview.clubs + overview.tournaments }}</strong><small>{{ overview.clubs }} clubs · {{ overview.tournaments }} tournaments</small></article>
      <article class="adm-kpi"><span>Support tickets</span><strong>{{ overview.tickets }}</strong><small>Total submitted</small></article>
    </div>

    <section v-else-if="activeTab === 'users'" class="adm-panel">
      <form class="adm-toolbar" @submit.prevent="loadTab('users')">
        <label class="adm-search"><Search :size="15" aria-hidden="true" /><input v-model="userQuery" type="search" placeholder="Search code, email, or name…"></label>
        <button type="submit" class="adm-btn-primary">Search</button>
      </form>
      <div class="adm-table-wrap">
        <table class="adm-table">
          <thead><tr><th>Code</th><th>Name</th><th>Email</th><th>Role</th><th>Sessions</th><th>Active</th></tr></thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td class="is-mono">{{ u.account_code }}</td>
              <td>{{ u.display_name || '—' }}</td>
              <td>{{ u.email || '—' }}</td>
              <td><span class="adm-pill" :class="u.role === 'admin' ? 'is-admin' : ''">{{ u.role }}</span></td>
              <td class="is-num">{{ u.organized_count }} host / {{ u.joined_count }} joined</td>
              <td class="is-num">{{ u.active_sessions }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-else-if="activeTab === 'activities'" class="adm-panel">
      <form class="adm-toolbar" @submit.prevent="loadTab('activities')">
        <label class="adm-search"><Search :size="15" aria-hidden="true" /><input v-model="activityQuery" type="search" placeholder="Search session title or venue…"></label>
        <select v-model="activityStatus" class="adm-select" @change="loadTab('activities')">
          <option value="">All statuses</option>
          <option value="published">Published</option>
          <option value="draft">Draft</option>
          <option value="cancelled">Cancelled</option>
        </select>
        <button type="submit" class="adm-btn-primary">Filter</button>
      </form>
      <div class="adm-table-wrap">
        <table class="adm-table">
          <thead><tr><th>Title</th><th>Sport</th><th>Organiser</th><th>Starts</th><th>Roster</th><th>Status</th><th></th></tr></thead>
          <tbody>
            <tr v-for="a in activities" :key="a.id">
              <td><strong>{{ a.title }}</strong><small class="adm-sub">{{ a.venue }}</small></td>
              <td class="capitalize">{{ label(a.sport) }}</td>
              <td class="is-mono">{{ a.organizer_code }}</td>
              <td>{{ campusDate.format(new Date(a.starts_at)) }}</td>
              <td class="is-num">{{ a.participant_count }}/{{ a.capacity }}</td>
              <td><span class="adm-pill" :class="'is-' + a.status">{{ a.status }}</span></td>
              <td>
                <button v-if="a.status !== 'cancelled'" type="button" class="adm-btn-danger" :disabled="busy" @click="cancelActivity(a)">
                  <Ban :size="13" aria-hidden="true" /> Cancel
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-else-if="activeTab === 'reports'" class="adm-panel">
      <div class="adm-toolbar">
        <select v-model="reportStatus" class="adm-select" @change="loadTab('reports')">
          <option value="">All statuses</option>
          <option value="open">Open</option>
          <option value="reviewed">Reviewed</option>
          <option value="resolved">Resolved</option>
          <option value="dismissed">Dismissed</option>
        </select>
      </div>
      <p v-if="!reports.length" class="adm-empty">No reports matching this status.</p>
      <ul v-else class="adm-report-list">
        <li v-for="r in reports" :key="r.id" class="adm-report-card">
          <div class="adm-report-top">
            <span class="adm-mono">#{{ r.id }} · {{ r.target_type }}:{{ r.target_ref }}</span>
            <span class="adm-pill" :class="'is-' + r.status">{{ r.status }}</span>
          </div>
          <p class="adm-report-reason">Reason: <strong>{{ label(r.reason.replaceAll('_', '-')) }}</strong> · Reporter {{ r.reporter_code }} · {{ campusDate.format(new Date(normalize(r.created_at))) }}</p>
          <p class="adm-report-details">{{ r.details }}</p>
          <p v-if="r.resolution_note" class="adm-report-note">Resolution: {{ r.resolution_note }}</p>
          <div v-if="r.status === 'open' || r.status === 'reviewed'" class="adm-report-actions">
            <input v-model="resolutionNotes[r.id]" type="text" placeholder="Optional resolution note…" maxlength="1000">
            <button type="button" class="adm-btn-secondary" :disabled="busy" @click="resolveReport(r, 'reviewed')">Mark reviewed</button>
            <button type="button" class="adm-btn-primary" :disabled="busy" @click="resolveReport(r, 'resolved')">Resolve</button>
            <button type="button" class="adm-btn-danger" :disabled="busy" @click="resolveReport(r, 'dismissed')">Dismiss</button>
          </div>
        </li>
      </ul>
    </section>

    <section v-else-if="activeTab === 'audit'" class="adm-panel">
      <form class="adm-toolbar" @submit.prevent="loadTab('audit')">
        <label class="adm-search"><Search :size="15" aria-hidden="true" /><input v-model="auditQuery" type="search" placeholder="Filter by event name…"></label>
        <button type="submit" class="adm-btn-primary">Filter</button>
        <a href="/api/admin/audit/export" class="adm-btn-secondary" download="synsport-audit.csv">Export CSV</a>
      </form>
      <div class="adm-table-wrap">
        <table class="adm-table">
          <thead><tr><th>Time</th><th>Actor</th><th>Event</th><th>Target</th><th>Detail</th></tr></thead>
          <tbody>
            <tr v-for="e in auditEvents" :key="e.id">
              <td>{{ campusDate.format(new Date(normalize(e.created))) }}</td>
              <td class="is-mono">{{ e.actor_code || 'system' }}</td>
              <td class="is-mono">{{ e.event }}</td>
              <td>{{ e.target || '—' }}</td>
              <td>{{ e.detail || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </section>
</template>

<style scoped>
.adm-page { max-width: 72rem; margin-inline: auto; display: grid; gap: 1.15rem; }
.adm-header { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 1rem; padding-bottom: 1.2rem; border-bottom: 1px solid #e1e8e4; }
.adm-header h1 { margin-top: .28rem; color: #12211a; font-size: clamp(1.7rem, 2.6vw, 2.15rem); font-weight: 800; letter-spacing: -.03em; }
.adm-subtitle { margin-top: .25rem; color: #5c6e64; font-size: .88rem; }
.adm-tabs { display: flex; flex-wrap: wrap; gap: .25rem; padding: .22rem; border-radius: .65rem; background: #eff4f1; width: fit-content; }
.adm-tabs button { display: inline-flex; align-items: center; gap: .4rem; height: 2.1rem; padding: 0 .85rem; border-radius: .48rem; color: #4e6056; font-size: .8rem; font-weight: 600; }
.adm-tabs button[aria-current='page'] { background: #fff; color: #10241b; box-shadow: 0 1px 2px rgb(16 32 24 / 8%); }
.adm-tabs em { display: inline-grid; min-width: 1.2rem; height: 1.2rem; place-items: center; padding: 0 .3rem; border-radius: 999px; background: #b45309; color: #fff; font-size: .68rem; font-style: normal; font-weight: 700; }
.adm-alert { display: flex; align-items: center; gap: .5rem; padding: .7rem .95rem; border-radius: .6rem; font-size: .82rem; font-weight: 550; }
.adm-alert.is-error { border: 1px solid #ecc6bc; background: #fff4f1; color: #8f311d; }
.adm-alert.is-success { border: 1px solid #b9e0cc; background: #f0faf4; color: #075f42; }
.adm-loading, .adm-empty { padding: 2rem; text-align: center; color: #63736a; font-size: .84rem; }
.adm-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: .9rem; }
.adm-kpi { display: grid; gap: .35rem; padding: 1.15rem; border: 1px solid #e1e8e4; border-radius: .85rem; background: #fff; }
.adm-kpi span { color: #56675e; font-size: .78rem; font-weight: 600; }
.adm-kpi strong { color: #12211a; font-size: 1.85rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.adm-kpi strong.is-warn { color: #b45309; }
.adm-kpi small { color: #77877e; font-size: .72rem; }
.adm-panel { border: 1px solid #e1e8e4; border-radius: .85rem; background: #fff; overflow: hidden; }
.adm-toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: .6rem; padding: .85rem 1rem; border-bottom: 1px solid #eef2ef; background: #fcfdfc; }
.adm-search { display: flex; align-items: center; gap: .45rem; flex: 1; min-width: 12rem; max-width: 22rem; height: 2.2rem; padding: 0 .65rem; border: 1px solid #dde6e0; border-radius: .5rem; background: #fff; color: #6b7a72; }
.adm-search input { flex: 1; min-width: 0; background: transparent; color: #14241c; font-size: .81rem; outline: none; }
.adm-select { height: 2.2rem; padding: 0 .65rem; border: 1px solid #dde6e0; border-radius: .5rem; background: #fff; font-size: .81rem; }
.adm-table-wrap { overflow-x: auto; }
.adm-table { width: 100%; border-collapse: collapse; font-size: .8rem; }
.adm-table th, .adm-table td { padding: .7rem .9rem; border-bottom: 1px solid #eef2ef; text-align: left; white-space: nowrap; }
.adm-table th { color: #5b6d63; font-size: .73rem; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; background: #fafcfb; }
.adm-sub { display: block; color: #75847c; font-size: .72rem; font-weight: 400; }
.is-mono, .adm-mono { font-variant-numeric: tabular-nums; font-weight: 650; }
.is-num { font-variant-numeric: tabular-nums; }
.adm-pill { display: inline-flex; padding: .14rem .5rem; border-radius: 999px; background: #eef2f0; color: #4f6158; font-size: .69rem; font-weight: 700; text-transform: capitalize; }
.adm-pill.is-published, .adm-pill.is-resolved { background: #dff3e9; color: #056343; }
.adm-pill.is-open, .adm-pill.is-admin { background: #fef3c7; color: #92400e; }
.adm-pill.is-cancelled, .adm-pill.is-dismissed { background: #fee9e4; color: #9b3421; }
.adm-report-list { list-style: none; margin: 0; padding: 0; }
.adm-report-card { display: grid; gap: .45rem; padding: 1rem 1.15rem; border-bottom: 1px solid #eef2ef; }
.adm-report-top { display: flex; align-items: center; justify-content: space-between; gap: .75rem; }
.adm-report-reason { font-size: .78rem; color: #55675e; }
.adm-report-details { font-size: .84rem; color: #16241d; white-space: pre-wrap; }
.adm-report-note { font-size: .78rem; color: #066345; background: #f2f9f5; padding: .4rem .65rem; border-radius: .45rem; }
.adm-report-actions { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: .25rem; }
.adm-report-actions input { flex: 1; min-width: 12rem; height: 2.1rem; padding: 0 .65rem; border: 1px solid #dde6e0; border-radius: .45rem; font-size: .8rem; }
.adm-btn-primary, .adm-btn-secondary, .adm-btn-danger { display: inline-flex; align-items: center; gap: .35rem; height: 2.1rem; padding: 0 .85rem; border-radius: .5rem; font-size: .77rem; font-weight: 650; white-space: nowrap; }
.adm-btn-primary { background: #06744f; color: #fff; }
.adm-btn-secondary { border: 1px solid #d5e0da; background: #fff; color: #1c3327; }
.adm-btn-danger { border: 1px solid #ecc6bc; background: #fff5f2; color: #9b3421; }
</style>
