<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { statusLabel } from './workspace'
import { managementPath, signOutKey, workspaceLogin } from './workspaceSession'

const sections = {
  overview: 'Overview',
  accounts: 'Accounts',
  projects: 'Research projects',
  instruments: 'Questionnaires & quizzes',
  retention: 'Retention requests',
  audit: 'Audit trail',
} as const
type Section = keyof typeof sections
type Row = Record<string, string | number | boolean | null>
type Action = { title: string; target: string; path: string; method: 'POST' | 'PATCH'; body: Record<string, string> }

const columns: Record<Exclude<Section, 'overview'>, [string, string][]> = {
  accounts: [['account_code', 'Account ID'], ['username', 'Username'], ['email', 'Verified email'], ['role', 'Role'], ['active_sessions', 'Active sessions']],
  projects: [['title', 'Project'], ['owner', 'Owner'], ['status', 'Status'], ['instruments', 'Instruments']],
  instruments: [['title', 'Instrument'], ['instrument_type', 'Type'], ['project', 'Project'], ['owner', 'Owner'], ['status', 'Status'], ['responses', 'Responses']],
  retention: [['title', 'Instrument'], ['due', 'Due date (UTC)'], ['status', 'Status'], ['requester', 'Requester'], ['reason', 'Reason'], ['approver', 'Approver']],
  audit: [['created', 'Time (UTC)'], ['event', 'Event'], ['actor', 'Actor'], ['target', 'Target'], ['detail', 'Details']],
}
const filters: Partial<Record<Section, string[]>> = {
  accounts: ['admin', 'researcher'],
  projects: ['active', 'archived'],
  instruments: ['draft', 'ready', 'open', 'paused', 'closed', 'revoked', 'archived', 'deleted'],
  retention: ['requested', 'approved', 'cancelled', 'completed'],
}
const metrics: [string, string, Section][] = [
  ['accounts', 'Accounts', 'accounts'], ['projects', 'Active research projects', 'projects'],
  ['surveys', 'Questionnaires', 'instruments'], ['quizzes', 'Quizzes', 'instruments'],
  ['responses', 'Stored responses', 'instruments'], ['pending_retention', 'Pending retention requests', 'retention'],
]
const urlSection = new URLSearchParams(location.search).get('section')
const section = ref<Section>(urlSection && Object.hasOwn(sections, urlSection) ? urlSection as Section : 'overview')
const overview = ref<{ account_code: string; counts: Record<string, number> }>()
const rows = ref<Row[]>([])
const recent = ref<Row[]>([])
const search = ref('')
const filter = ref('')
const offset = ref(0)
const more = ref(false)
const busy = ref(false)
const denied = ref(false)
const error = ref('')
const notice = ref('')
const action = ref<Action>()
const dialog = ref<HTMLDialogElement>()
const reason = ref('')
const actionError = ref('')
const saving = ref(false)
const mainHeading = ref<HTMLHeadingElement>()
const navigationCollapsed = ref(false)
let loadNumber = 0
const headers = computed(() => section.value === 'overview' ? [] : columns[section.value])

async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, { ...options, cache: 'no-store' })
  if (response.status === 401) {
    overview.value = undefined
    rows.value = []
    location.replace(workspaceLogin())
    throw new Error('Sign in to continue.')
  }
  const payload = await response.json()
  if (!response.ok) throw new Error(typeof payload.detail === 'string' ? payload.detail : 'The request could not be completed.')
  return payload as T
}

async function load(nextOffset = 0, refreshOverview = false) {
  const current = ++loadNumber
  const activeSection = section.value
  busy.value = true
  error.value = ''
  try {
    if (!overview.value || refreshOverview || activeSection === 'overview') {
      const state = await api<NonNullable<typeof overview.value>>('/api/management/overview')
      if (current !== loadNumber) return
      overview.value = state
    }
    const query = new URLSearchParams({ search: search.value.trim(), status: filter.value, offset: String(nextOffset) })
    const result = await api<{ records: Row[]; has_more: boolean }>('/api/management/records/' +
      (activeSection === 'overview' ? 'audit?offset=0' : activeSection + '?' + query))
    if (current !== loadNumber) return
    if (activeSection === 'overview') recent.value = result.records.slice(0, 6)
    else rows.value = result.records
    offset.value = nextOffset
    more.value = result.has_more
  } catch (failure) {
    if (current !== loadNumber) return
    error.value = failure instanceof Error ? failure.message : 'The administrator console could not load.'
    if (error.value === 'Administrator access required.') {
      denied.value = true
      overview.value = undefined
      rows.value = []
    }
  } finally {
    if (current === loadNumber) busy.value = false
  }
}

function changeSection(next: Section, status = '') {
  section.value = next
  filter.value = status
  search.value = ''
  rows.value = []
  notice.value = ''
  const target = next === 'overview' ? managementPath : managementPath + '?' + new URLSearchParams({ section: next })
  history.replaceState(null, '', target)
  void load()
  mainHeading.value?.focus()
}

function display(key: string, value: Row[string] | undefined) {
  if (value == null || value === '') return '—'
  if (key === 'status' && section.value === 'instruments') return statusLabel[String(value)] ?? String(value)
  if (key === 'instrument_type') return value === 'quiz' ? 'Quiz' : 'Questionnaire'
  if (key === 'role') return value === 'admin' ? 'Administrator' : 'Researcher'
  if (key === 'status' || key === 'event') {
    const words = String(value).replaceAll('_', ' ')
    return words.charAt(0).toUpperCase() + words.slice(1)
  }
  return String(value)
}

function workspaceLink(key: string, value: Row[string], query: Record<string, string> = {}) {
  return '/workspace?' + new URLSearchParams({ [key]: String(value), ...query })
}

async function confirm(next: Action) {
  action.value = next
  reason.value = ''
  actionError.value = ''
  await nextTick()
  dialog.value?.showModal()
}

function accountAction(row: Row, kind: 'revoke_sessions' | 'make_admin' | 'make_researcher') {
  const title = kind === 'revoke_sessions' ? 'Revoke active sessions'
    : kind === 'make_admin' ? 'Promote to administrator' : 'Change role to researcher'
  confirm({ title, target: String(row.account_code), path: '/api/management/accounts/' + row.account_code,
    method: 'POST', body: { action: kind } })
}

function retentionAction(row: Row, decision: 'approve' | 'cancel') {
  confirm({ title: decision === 'approve' ? 'Approve scheduled deletion' : 'Cancel retention request',
    target: String(row.title), path: '/api/admin/surveys/' + encodeURIComponent(String(row.survey)) + '/retention/' + row.id,
    method: 'PATCH', body: { decision } })
}

async function applyAction() {
  if (!action.value || saving.value) return
  saving.value = true
  actionError.value = ''
  const selected = action.value
  try {
    await api(selected.path, { method: selected.method, headers: { 'Content-Type': 'application/json', 'X-SynSport-Request': '1' },
      body: JSON.stringify({ ...selected.body, reason: reason.value.trim() }) })
    dialog.value?.close()
    notice.value = 'Action recorded in the audit trail.'
    await load(offset.value, true)
  } catch (failure) {
    actionError.value = failure instanceof Error ? failure.message : 'The change could not be saved.'
  } finally {
    saving.value = false
  }
}

async function signOut() {
  try {
    await api('/api/auth/logout', { method: 'POST', headers: { 'X-SynSport-Request': '1' } })
    try { localStorage.setItem(signOutKey, crypto.randomUUID()) } catch { /* The server has ended the session. */ }
    location.replace('/login')
  } catch (failure) {
    error.value = failure instanceof Error ? failure.message : 'Sign-out could not be completed.'
  }
}

function recheckAccess(event: PageTransitionEvent) {
  if (event.persisted) {
    overview.value = undefined
    rows.value = []
    recent.value = []
    void load(offset.value, true)
  }
}

function receiveSignOut(event: StorageEvent) {
  if (event.key !== signOutKey) return
  overview.value = undefined
  rows.value = []
  recent.value = []
  location.replace(workspaceLogin())
}

watch(section, value => { document.title = 'SynSport: Administration · ' + sections[value] }, { immediate: true })

onMounted(() => {
  window.addEventListener('pageshow', recheckAccess)
  window.addEventListener('storage', receiveSignOut)
  void load()
})
onUnmounted(() => {
  window.removeEventListener('pageshow', recheckAccess)
  window.removeEventListener('storage', receiveSignOut)
})
</script>

<template>
  <a href="#management-main" class="skip-content">Skip to content</a>
  <header class="console-toolbar">
    <div class="flex w-full flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2"><button v-if="overview" type="button" class="console-brand-toggle" aria-controls="admin-navigation"
        :aria-expanded="!navigationCollapsed" :aria-label="navigationCollapsed ? 'Expand navigation' : 'Collapse navigation'" @click="navigationCollapsed = !navigationCollapsed"><img src="/synsport-mark.png" alt="" width="34" height="34"></button>
      <a class="console-brand-name" href="/admin2223">SynSport <small class="text-sm font-medium text-muted">Administration</small></a></div>
      <div class="flex flex-wrap items-center gap-2">
        <span v-if="overview" class="me-2 text-sm font-medium text-muted">{{ overview.account_code }}</span>
        <a class="text-sm text-[#126d60]" href="/ticket">Ticket centre</a>
        <a class="text-sm text-[#126d60]" href="/workspace">Survey workspace</a>
        <button type="button" class="console-account" @click="signOut">Sign out</button>
      </div>
    </div>
  </header>
  <main v-if="!overview" id="management-main" tabindex="-1" class="mx-auto max-w-3xl px-4 py-12">
    <h1 class="text-3xl font-semibold">{{ denied ? 'Access denied' : 'Administrator console' }}</h1>
    <p v-if="busy" class="mt-4 text-muted" role="status">Checking administrator access…</p>
    <p v-else-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <a v-if="denied" class="secondary" href="/workspace">Return to survey workspace</a>
    <button v-else-if="error" type="button" class="secondary" @click="load()">Retry</button>
  </main>
  <div v-else class="console-admin-layout min-h-[calc(100dvh-4rem)]" :class="{ 'console-admin-collapsed': navigationCollapsed }">
    <nav v-show="!navigationCollapsed" id="admin-navigation" aria-label="Administration" class="console-admin-sidebar border-b border-rule bg-white p-3 lg:border-e lg:border-b-0">
      <p class="console-nav-heading">Administration</p><div class="flex flex-wrap gap-1 lg:grid">
        <button v-for="(title, key) in sections" :key="key" type="button"
          class="console-nav-link"
          :aria-current="section === key ? 'page' : undefined" @click="changeSection(key)">{{ title }}</button>
      </div>
    </nav>
    <main id="management-main" tabindex="-1" class="console-main min-w-0 p-4 sm:p-7 lg:p-9">
      <div class="mb-6 flex flex-wrap items-end justify-between gap-3 border-b border-rule pb-4">
        <div>
          <p class="mb-1 text-sm text-muted">Administration</p>
          <h1 ref="mainHeading" tabindex="-1" class="text-3xl font-semibold tracking-tight sm:text-4xl">{{ sections[section] }}</h1>
        </div>
        <button type="button" class="secondary text-sm" :disabled="busy" @click="load(offset, true)">Refresh</button>
      </div>
      <p v-if="error" class="notice notice-error" role="alert">{{ error }} <button class="text-link ms-2" @click="load(offset, true)">Retry</button></p>
      <p v-if="notice" class="notice notice-success" role="status">{{ notice }}</p>
      <p v-if="busy" class="mb-4 text-sm text-muted" role="status">Loading records…</p>
      <template v-if="section === 'overview'">
        <dl class="mb-7 grid overflow-hidden border border-rule bg-white sm:grid-cols-2 xl:grid-cols-3">
          <div v-for="[key, caption, target] in metrics" :key="key" class="border-b border-rule p-4 sm:border-e sm:p-5">
            <dt><button type="button" class="text-link text-sm" @click="changeSection(target, key === 'pending_retention' ? 'requested' : '')">{{ caption }}</button></dt>
            <dd class="mt-1 text-3xl font-semibold tabular-nums">{{ overview.counts[key]?.toLocaleString('en') }}</dd>
          </div>
        </dl>
        <section class="panel">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <h2 class="text-xl font-semibold">Recent activity</h2>
            <button class="text-link text-sm" type="button" @click="changeSection('audit')">View audit trail</button>
          </div>
          <p v-if="!busy && !error && !recent.length" class="mt-4 text-muted">No audit events yet.</p>
          <ul v-else class="mt-3 divide-y divide-rule">
            <li v-for="record in recent" :key="String(record.id)" class="flex flex-wrap justify-between gap-2 py-3 text-sm">
              <span>{{ display('event', record.event) }}<span v-if="record.target" class="ms-2 text-muted">{{ record.target }}</span></span>
              <span class="text-muted">{{ record.created }} UTC</span>
            </li>
          </ul>
        </section>
      </template>
      <section v-else class="rounded-control border border-rule bg-white" :aria-label="sections[section]">
        <form class="flex flex-wrap items-end gap-3 border-b border-rule p-4" @submit.prevent="load()">
          <label class="w-full max-w-sm text-sm font-medium">Search records
            <input v-model="search" class="field" type="search" maxlength="120">
          </label>
          <label v-if="filters[section]" class="text-sm font-medium">{{ section === 'accounts' ? 'Role' : 'Status' }}
            <select v-model="filter" class="field" @change="load()">
              <option value="">All</option>
              <option v-for="status in filters[section]" :key="status" :value="status">
                {{ display(section === 'accounts' ? 'role' : 'status', status) }}
              </option>
            </select>
          </label>
          <button type="submit" class="primary text-sm" :disabled="busy">Search</button>
          <button v-if="search || filter" type="button" class="secondary text-sm" @click="changeSection(section)">Clear filters</button>
        </form>
        <p v-if="!rows.length && !busy && !error" class="p-5 text-muted">No matching records.</p>
        <div v-if="rows.length" class="overflow-x-auto focus-visible:outline-offset-[-2px]" tabindex="0" aria-label="Scrollable results">
          <table class="data-table min-w-[40rem] text-sm">
            <thead><tr>
              <th v-for="[key, title] in headers" :key="key" scope="col">{{ title }}</th>
              <th v-if="section !== 'audit'" scope="col">Actions</th>
            </tr></thead>
            <tbody>
              <tr v-for="(row, index) in rows" :key="String(row.id ?? row.slug ?? row.account_code ?? index)">
                <td v-for="[key] in headers" :key="key">{{ display(key, row[key]) }}</td>
                <td v-if="section !== 'audit'">
                  <div v-if="section === 'accounts' && !row.is_current" class="flex min-w-36 flex-col items-start gap-2">
                    <span v-if="row.deployment_managed" class="text-muted">Managed by deployment</span>
                    <button v-else type="button" class="text-link min-h-8 text-start" @click="accountAction(row, row.role === 'admin' ? 'make_researcher' : 'make_admin')">{{ row.role === 'admin' ? 'Make researcher' : 'Make administrator' }}</button>
                    <button type="button" class="text-link min-h-8 text-start disabled:text-muted disabled:no-underline" :disabled="!row.active_sessions" @click="accountAction(row, 'revoke_sessions')">Revoke sessions</button>
                  </div>
                  <span v-else-if="section === 'accounts'" class="text-muted">Current account</span>
                  <a v-else-if="section === 'projects'" class="text-link" :href="workspaceLink('project', row.id)">Open project</a>
                  <div v-else-if="section === 'instruments'" class="grid min-w-24 gap-2">
                    <a v-if="row.status !== 'deleted'" class="text-link" :href="workspaceLink('instrument', row.slug)">Manage</a>
                    <a v-if="!['draft', 'ready'].includes(String(row.status))" class="text-link" :href="workspaceLink('instrument', row.slug, { view: 'analysis' })">Analysis</a>
                  </div>
                  <div v-else-if="section === 'retention' && ['requested', 'approved'].includes(String(row.status))" class="grid min-w-24 gap-2">
                    <button v-if="row.can_approve" type="button" class="text-link text-start" @click="retentionAction(row, 'approve')">Approve</button>
                    <button type="button" class="text-link text-start" @click="retentionAction(row, 'cancel')">Cancel request</button>
                  </div>
                  <span v-else class="text-muted">—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="offset || more" class="flex items-center justify-between gap-2 p-4 text-sm">
          <button type="button" class="secondary" :disabled="busy || !offset" @click="load(offset - 25)">Previous</button>
          <span class="text-muted">Page {{ offset / 25 + 1 }}</span>
          <button type="button" class="secondary" :disabled="busy || !more" @click="load(offset + 25)">Next</button>
        </div>
      </section>
    </main>
  </div>
  <dialog ref="dialog" aria-labelledby="management-action-title"
    class="fixed inset-0 m-auto w-[calc(100%-2rem)] max-w-md rounded-control border border-rule bg-white p-5 text-ink backdrop:bg-ink/50"
    @cancel="saving && $event.preventDefault()">
    <form v-if="action" class="grid gap-4" @submit.prevent="applyAction">
      <h2 id="management-action-title" class="text-xl font-semibold">{{ action.title }}</h2>
      <p class="text-muted">{{ action.target }}</p>
      <p v-if="action.method === 'POST'" class="text-sm text-muted">The account’s current sessions will end immediately.</p>
      <p v-else-if="action.body.decision === 'approve'" class="text-sm text-muted">The retention worker can permanently remove the requested data when the approved date is reached.</p>
      <label class="text-sm font-medium">Reason for the audit trail
        <textarea v-model="reason" autofocus class="field" rows="3" required minlength="5" maxlength="500" :disabled="saving"></textarea>
      </label>
      <p v-if="actionError" class="notice notice-error" role="alert">{{ actionError }}</p>
      <div class="flex justify-end gap-2">
        <button type="button" class="secondary" :disabled="saving" @click="dialog?.close()">Cancel</button>
        <button type="submit" class="primary" :disabled="saving || reason.trim().length < 5">{{ saving ? 'Saving…' : 'Confirm' }}</button>
      </div>
    </form>
  </dialog>
</template>
