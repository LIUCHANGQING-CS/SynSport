<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Clock3,
  FileText,
  LifeBuoy,
  MessageSquare,
  Paperclip,
  Plus,
  Search,
  SendHorizontal,
  Ticket as TicketIcon,
  X,
} from 'lucide-vue-next'
import { api, errorText } from '../sports/sportsApi'

const props = defineProps<{ admin: boolean }>()

type Attachment = { id: number; name: string; mime: string; size: number }
type TicketSummary = { number: string; title: string; created: string; updated: string; message_count: number }
type Ticket = TicketSummary & {
  owner: boolean
  messages: {
    id: number
    body: string
    created: string
    author: string
    mine: boolean
    attachment: Attachment | null
  }[]
}

const tickets = ref<TicketSummary[]>([])
const selected = ref<Ticket>()
const scope = ref<'mine' | 'all'>('mine')
const search = ref('')
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const success = ref('')
const creating = ref(false)
const title = ref('')
const body = ref('')
const reply = ref('')
const file = ref<File | null>(null)
const fileInput = ref<HTMLInputElement>()

const CAMPUS_TZ = 'Asia/Kuala_Lumpur'
const dateFmt = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: CAMPUS_TZ })
const shortDateFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: CAMPUS_TZ })

function normalize(value: string) {
  return value.endsWith('Z') || value.includes('+') ? value : value.replace(' ', 'T') + 'Z'
}

function formatDate(value: string) {
  return dateFmt.format(new Date(normalize(value)))
}

function formatShortDate(value: string) {
  return shortDateFmt.format(new Date(normalize(value)))
}

function formatSize(bytes: number) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return Math.ceil(bytes / 1024) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

const filteredTickets = computed(() => {
  const q = search.value.trim().toLocaleLowerCase()
  if (!q) return tickets.value
  return tickets.value.filter(
    item => item.number.toLocaleLowerCase().includes(q) || item.title.toLocaleLowerCase().includes(q),
  )
})

const totalMessages = computed(() => tickets.value.reduce((sum, item) => sum + item.message_count, 0))
const latestUpdated = computed(() => {
  if (!tickets.value.length) return null
  const sorted = [...tickets.value].sort(
    (a, b) => Date.parse(normalize(b.updated)) - Date.parse(normalize(a.updated)),
  )
  return formatShortDate(sorted[0].updated)
})

async function loadTickets() {
  loading.value = true
  error.value = ''
  try {
    const data = await api<{ tickets: TicketSummary[] }>('tickets?scope=' + scope.value)
    tickets.value = data.tickets
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    loading.value = false
  }
}

async function openTicket(number: string) {
  loading.value = true
  error.value = ''
  try {
    selected.value = await api<Ticket>('tickets/' + encodeURIComponent(number))
    creating.value = false
    history.replaceState(null, '', '/ticket?number=' + encodeURIComponent(number))
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    loading.value = false
  }
}

function startCreate() {
  creating.value = true
  selected.value = undefined
  error.value = ''
  success.value = ''
  file.value = null
}

function back() {
  selected.value = undefined
  creating.value = false
  file.value = null
  reply.value = ''
  error.value = ''
  if (fileInput.value) fileInput.value.value = ''
  history.replaceState(null, '', '/ticket')
  void loadTickets()
}

function switchScope(next: 'mine' | 'all') {
  if (scope.value === next) return
  scope.value = next
  void loadTickets()
}

function clearFile() {
  file.value = null
  if (fileInput.value) fileInput.value.value = ''
}

function chooseFile(event: Event) {
  const input = event.target as HTMLInputElement
  const candidate = input.files?.[0] ?? null
  error.value = ''
  if (candidate && candidate.size > 5 * 1024 * 1024) {
    file.value = null
    input.value = ''
    error.value = 'Attachments must be no larger than 5 MB.'
    return
  }
  if (candidate && !/\.(png|jpe?g|pdf)$/i.test(candidate.name)) {
    file.value = null
    input.value = ''
    error.value = 'Choose a PNG, JPG or PDF file.'
    return
  }
  file.value = candidate
}

async function attachment() {
  if (!file.value) return null
  const selectedFile = file.value
  if (selectedFile.size > 5 * 1024 * 1024) throw new Error('Attachments must be no larger than 5 MB.')
  const data = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1] ?? '')
    reader.onerror = () => reject(new Error('The attachment could not be read.'))
    reader.readAsDataURL(selectedFile)
  })
  const extension = selectedFile.name.split('.').pop()?.toLowerCase()
  const mime = extension === 'png' ? 'image/png' : extension === 'pdf' ? 'application/pdf' : 'image/jpeg'
  return { name: selectedFile.name, mime, data }
}

async function createTicket() {
  busy.value = true
  error.value = ''
  success.value = ''
  try {
    const payload = { title: title.value.trim(), body: body.value.trim(), attachment: await attachment() }
    const result = await api<{ number: string }>('tickets', 'POST', payload)
    title.value = ''
    body.value = ''
    clearFile()
    success.value = 'Ticket ' + result.number + ' was created.'
    await loadTickets()
    await openTicket(result.number)
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}

async function sendReply() {
  if (!selected.value) return
  busy.value = true
  error.value = ''
  success.value = ''
  try {
    await api('tickets/' + encodeURIComponent(selected.value.number) + '/messages', 'POST', {
      body: reply.value.trim(),
      attachment: await attachment(),
    })
    reply.value = ''
    clearFile()
    const number = selected.value.number
    await openTicket(number)
    success.value = 'Message sent.'
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  await loadTickets()
  const number = new URLSearchParams(location.search).get('number')
  if (number) await openTicket(number)
})</script>

<template>
  <section class="tk-page" aria-labelledby="ticket-title">
    <header class="tk-header">
      <div>
        <p class="console-eyebrow">Support / Feedback</p>
        <h1 id="ticket-title">Ticket centre</h1>
        <p class="tk-subtitle">Report an issue, attach a screenshot or PDF, and track every reply by ticket number.</p>
      </div>
      <button v-if="!creating && !selected" type="button" class="tk-btn-primary" @click="startCreate">
        <Plus :size="16" aria-hidden="true" />
        <span>New ticket</span>
      </button>
    </header>

    <div v-if="error" class="tk-alert is-error" role="alert">
      <AlertCircle :size="17" aria-hidden="true" />
      <span>{{ error }}</span>
    </div>
    <div v-if="success" class="tk-alert is-success" role="status">
      <CheckCircle2 :size="17" aria-hidden="true" />
      <span>{{ success }}</span>
    </div>

    
    <div v-if="selected" class="tk-detail">
      <button type="button" class="tk-back-btn" @click="back">
        <ArrowLeft :size="16" aria-hidden="true" />
        <span>All tickets</span>
      </button>

      <article class="tk-detail-card">
        <header class="tk-detail-head">
          <div class="tk-detail-titles">
            <div class="tk-detail-meta">
              <span class="tk-num-badge">{{ selected.number }}</span>
              <span>Updated {{ formatDate(selected.updated) }} MYT</span>
            </div>
            <h2>{{ selected.title }}</h2>
          </div>
          <span class="tk-msg-count-pill">
            <MessageSquare :size="13" aria-hidden="true" />
            {{ selected.messages.length }} message{{ selected.messages.length === 1 ? '' : 's' }}
          </span>
        </header>

        <ol class="tk-thread">
          <li
            v-for="message in selected.messages"
            :key="message.id"
            class="tk-msg"
            :class="{ 'is-own': message.mine }"
          >
            <span class="tk-msg-avatar" :class="{ 'is-support': !message.mine && message.author === 'Support' }" aria-hidden="true">
              {{ message.mine ? 'Y' : message.author.slice(0, 1).toUpperCase() }}
            </span>
            <div class="tk-msg-body">
              <div class="tk-msg-head">
                <strong>{{ message.mine ? 'You' : message.author }}</strong>
                <time :datetime="normalize(message.created)">{{ formatDate(message.created) }}</time>
              </div>
              <div class="tk-msg-bubble">
                <p>{{ message.body }}</p>
                <a
                  v-if="message.attachment"
                  class="tk-attachment-chip"
                  :href="'/api/tickets/' + selected.number + '/files/' + message.attachment.id"
                  download
                >
                  <FileText :size="15" aria-hidden="true" />
                  <span class="tk-attach-name">{{ message.attachment.name }}</span>
                  <small>{{ formatSize(message.attachment.size) }}</small>
                </a>
              </div>
            </div>
          </li>
        </ol>

        <form class="tk-composer" @submit.prevent="sendReply">
          <label for="ticket-reply" class="sr-only">Reply message</label>
          <textarea
            id="ticket-reply"
            v-model="reply"
            required
            maxlength="4000"
            rows="3"
            placeholder="Write a reply or share extra details…"
          ></textarea>
          <div class="tk-composer-bar">
            <div class="tk-attach-controls">
              <label class="tk-file-btn">
                <Paperclip :size="15" aria-hidden="true" />
                <span>{{ file ? 'Change file' : 'Attach file' }}</span>
                <input
                  ref="fileInput"
                  type="file"
                  accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf"
                  @change="chooseFile"
                >
              </label>
              <span v-if="file" class="tk-file-pill">
                <FileText :size="13" aria-hidden="true" />
                <span>{{ file.name }}</span>
                <button type="button" aria-label="Remove attachment" @click="clearFile">
                  <X :size="13" aria-hidden="true" />
                </button>
              </span>
              <span v-else class="tk-file-hint">PNG, JPG or PDF · max 5 MB</span>
            </div>
            <button type="submit" class="tk-btn-primary" :disabled="busy || !reply.trim()">
              <SendHorizontal :size="15" aria-hidden="true" />
              <span>{{ busy ? 'Sending…' : 'Send reply' }}</span>
            </button>
          </div>
        </form>
      </article>
    </div>

    
    <div v-else-if="creating" class="tk-create">
      <button type="button" class="tk-back-btn" @click="back">
        <ArrowLeft :size="16" aria-hidden="true" />
        <span>All tickets</span>
      </button>

      <article class="tk-form-card">
        <header class="tk-form-head">
          <span class="tk-form-icon" aria-hidden="true"><LifeBuoy :size="19" /></span>
          <div>
            <h2>Submit a new ticket</h2>
            <p>Describe what happened so our team can investigate quickly.</p>
          </div>
        </header>

        <form class="tk-form-body" @submit.prevent="createTicket">
          <label class="tk-field">
            <span>Subject</span>
            <input
              v-model="title"
              required
              minlength="3"
              maxlength="120"
              placeholder="Briefly summarise the issue or feedback"
            >
          </label>

          <label class="tk-field">
            <span class="tk-field-label-row">
              <span>Description</span>
              <small v-if="body.length > 0">{{ body.length }} / 4000</small>
            </span>
            <textarea
              v-model="body"
              required
              minlength="3"
              maxlength="4000"
              rows="6"
              placeholder="Tell us what you were trying to do, what you expected, and what happened instead."
            ></textarea>
          </label>

          <div class="tk-field">
            <span>Attachment <small class="tk-opt-tag">Optional</small></span>
            <label class="tk-dropzone">
              <Paperclip :size="18" aria-hidden="true" />
              <div class="tk-drop-copy">
                <strong>{{ file ? file.name : 'Click to attach a screenshot or PDF' }}</strong>
                <small>{{ file ? formatSize(file.size) + ' · ready to upload' : 'PNG, JPG or PDF, up to 5 MB' }}</small>
              </div>
              <input
                ref="fileInput"
                type="file"
                accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf"
                @change="chooseFile"
              >
            </label>
            <button v-if="file" type="button" class="tk-remove-file" @click="clearFile">
              <X :size="13" aria-hidden="true" /> Remove attachment
            </button>
          </div>

          <div class="tk-form-foot">
            <button type="button" class="tk-btn-secondary" @click="back">Cancel</button>
            <button type="submit" class="tk-btn-primary" :disabled="busy || title.trim().length < 3 || body.trim().length < 3">
              <SendHorizontal :size="15" aria-hidden="true" />
              <span>{{ busy ? 'Submitting…' : 'Submit ticket' }}</span>
            </button>
          </div>
        </form>
      </article>
    </div>

    
    <div v-else class="tk-list-view">
      <div class="tk-kpis">
        <article class="tk-kpi-card">
          <div class="tk-kpi-top">
            <span>{{ scope === 'all' ? 'All tickets' : 'Your tickets' }}</span>
            <span class="tk-kpi-icon" aria-hidden="true"><TicketIcon :size="16" /></span>
          </div>
          <strong>{{ tickets.length }}</strong>
        </article>
        <article class="tk-kpi-card">
          <div class="tk-kpi-top">
            <span>Total messages</span>
            <span class="tk-kpi-icon tone-teal" aria-hidden="true"><MessageSquare :size="16" /></span>
          </div>
          <strong>{{ totalMessages }}</strong>
        </article>
        <article class="tk-kpi-card">
          <div class="tk-kpi-top">
            <span>Latest activity</span>
            <span class="tk-kpi-icon tone-amber" aria-hidden="true"><Clock3 :size="16" /></span>
          </div>
          <strong :class="{ 'is-date': Boolean(latestUpdated) }">{{ latestUpdated || '—' }}</strong>
        </article>
      </div>

      <section class="tk-panel">
        <div class="tk-toolbar">
          <label class="tk-search">
            <Search :size="15" aria-hidden="true" />
            <input
              v-model="search"
              type="search"
              placeholder="Search by ticket number or subject…"
              aria-label="Search tickets"
            >
            <button v-if="search" type="button" aria-label="Clear search" @click="search = ''">
              <X :size="14" aria-hidden="true" />
            </button>
          </label>

          <div v-if="props.admin" class="tk-segmented" role="group" aria-label="Ticket scope">
            <button type="button" :aria-pressed="scope === 'mine'" @click="switchScope('mine')">My tickets</button>
            <button type="button" :aria-pressed="scope === 'all'" @click="switchScope('all')">All tickets</button>
          </div>
        </div>

        <p v-if="loading" role="status" class="tk-loading">Loading tickets…</p>

        <div v-else-if="!tickets.length && !error" class="tk-empty">
          <div class="tk-empty-emblem">
            <span><LifeBuoy :size="24" aria-hidden="true" /></span>
          </div>
          <h2>No support tickets yet</h2>
          <p>Run into a bug, have a question about a session, or want to share feedback? Open a ticket and we will follow up here.</p>
          <button type="button" class="tk-btn-primary" @click="startCreate">
            <Plus :size="16" aria-hidden="true" />
            <span>Create your first ticket</span>
          </button>
        </div>

        <p v-else-if="!filteredTickets.length" class="tk-loading">
          No tickets match “{{ search }}”.
        </p>

        <ul v-else class="tk-list">
          <li v-for="ticket in filteredTickets" :key="ticket.number">
            <button type="button" class="tk-row" @click="openTicket(ticket.number)">
              <span class="tk-num-badge">{{ ticket.number }}</span>
              <span class="tk-row-copy">
                <strong>{{ ticket.title }}</strong>
                <small>Updated {{ formatDate(ticket.updated) }} MYT</small>
              </span>
              <span class="tk-row-count">
                <MessageSquare :size="13" aria-hidden="true" />
                {{ ticket.message_count }}
              </span>
              <ArrowRight :size="16" class="tk-row-arrow" aria-hidden="true" />
            </button>
          </li>
        </ul>
      </section>
    </div>
  </section>
</template>

<style scoped>
.tk-page {
  width: 100%;
  max-width: 60rem;
  margin-inline: auto;
}

.tk-header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 1rem;
  padding-bottom: 1.35rem;
  border-bottom: 1px solid #e1e8e4;
}

.tk-header h1 {
  margin-top: 0.3rem;
  color: #12211a;
  font-size: clamp(1.75rem, 2.8vw, 2.2rem);
  font-weight: 800;
  letter-spacing: -0.03em;
}

.tk-subtitle {
  margin-top: 0.3rem;
  max-width: 36rem;
  color: #5c6e64;
  font-size: 0.9rem;
}

.tk-alert {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  border-radius: 0.65rem;
  font-size: 0.82rem;
  font-weight: 550;
}

.tk-alert.is-error {
  border: 1px solid #ecc6bc;
  background: #fff4f1;
  color: #8f311d;
}

.tk-alert.is-success {
  border: 1px solid #b9e0cc;
  background: #f0faf4;
  color: #075f42;
}

.tk-list-view {
  display: grid;
  gap: 1.15rem;
  margin-top: 1.25rem;
}

.tk-kpis {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.9rem;
}

.tk-kpi-card {
  display: grid;
  gap: 0.55rem;
  padding: 1.05rem 1.2rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.85rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
}

.tk-kpi-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  color: #56675e;
  font-size: 0.77rem;
  font-weight: 600;
}

.tk-kpi-icon {
  display: grid;
  width: 1.95rem;
  height: 1.95rem;
  place-items: center;
  border-radius: 0.5rem;
  background: #e8f4ee;
  color: #06744f;
}

.tk-kpi-icon.tone-teal {
  background: #e6f4f2;
  color: #0d6f67;
}

.tk-kpi-icon.tone-amber {
  background: #fef5e2;
  color: #b45309;
}

.tk-kpi-card strong {
  color: #12211a;
  font-size: 1.65rem;
  font-weight: 800;
  letter-spacing: -0.025em;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.tk-kpi-card strong.is-date {
  font-size: 1.35rem;
}

.tk-panel {
  border: 1px solid #e1e8e4;
  border-radius: 0.9rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
  overflow: hidden;
}

.tk-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.9rem 1.15rem;
  border-bottom: 1px solid #eef2ef;
  background: #fcfdfc;
}

.tk-search {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex: 1;
  min-width: 14rem;
  max-width: 24rem;
  height: 2.3rem;
  padding: 0 0.7rem;
  border: 1px solid #dde6e0;
  border-radius: 0.55rem;
  background: #ffffff;
  color: #6b7a72;
}

.tk-search:focus-within {
  border-color: #0b7b56;
  box-shadow: 0 0 0 3px rgb(11 123 86 / 10%);
}

.tk-search input {
  flex: 1;
  min-width: 0;
  background: transparent;
  color: #14241c;
  font-size: 0.82rem;
  outline: none;
}

.tk-search button {
  display: grid;
  width: 1.35rem;
  height: 1.35rem;
  place-items: center;
  border-radius: 999px;
  color: #74827a;
}

.tk-segmented {
  display: inline-flex;
  gap: 0.2rem;
  padding: 0.2rem;
  border-radius: 0.55rem;
  background: #eff4f1;
}

.tk-segmented button {
  height: 1.9rem;
  padding: 0 0.75rem;
  border-radius: 0.42rem;
  color: #506158;
  font-size: 0.76rem;
  font-weight: 600;
}

.tk-segmented button[aria-pressed='true'] {
  background: #ffffff;
  color: #10241b;
  box-shadow: 0 1px 2px rgb(16 32 24 / 8%);
}

.tk-loading {
  padding: 2.5rem 1.25rem;
  color: #63736a;
  font-size: 0.84rem;
  text-align: center;
}

.tk-empty {
  display: grid;
  justify-items: center;
  gap: 0.5rem;
  padding: 3.5rem 1.5rem;
  text-align: center;
}

.tk-empty-emblem {
  display: grid;
  width: 4.25rem;
  height: 4.25rem;
  margin-bottom: 0.35rem;
  place-items: center;
  border: 1px solid #e2eae5;
  border-radius: 1.15rem;
  background: #fafcfb;
  box-shadow: 0 4px 16px rgb(15 41 28 / 5%);
}

.tk-empty-emblem span {
  display: grid;
  width: 2.85rem;
  height: 2.85rem;
  place-items: center;
  border-radius: 0.8rem;
  background: #e8f5ee;
  color: #06744f;
}

.tk-empty h2 {
  color: #13221b;
  font-size: 1.05rem;
  font-weight: 700;
}

.tk-empty p {
  max-width: 24rem;
  color: #63736a;
  font-size: 0.82rem;
  line-height: 1.5;
  margin-bottom: 0.65rem;
}

.tk-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.tk-list li + li {
  border-top: 1px solid #eef2ef;
}

.tk-row {
  display: flex;
  align-items: center;
  gap: 0.9rem;
  width: 100%;
  padding: 0.95rem 1.2rem;
  text-align: left;
  transition: background-color 0.12s ease;
}

.tk-row:hover {
  background: #f5faf7;
}

.tk-num-badge {
  display: inline-flex;
  align-items: center;
  flex: none;
  padding: 0.22rem 0.55rem;
  border: 1px solid #d5e5dc;
  border-radius: 0.45rem;
  background: #f2f9f5;
  color: #056343;
  font-size: 0.72rem;
  font-weight: 750;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.02em;
}

.tk-row-copy {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 0.16rem;
}

.tk-row-copy strong {
  overflow: hidden;
  color: #13221b;
  font-size: 0.88rem;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tk-row-copy small {
  color: #708077;
  font-size: 0.74rem;
}

.tk-row-count {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  flex: none;
  padding: 0.2rem 0.5rem;
  border-radius: 999px;
  background: #f1f5f3;
  color: #4a5f54;
  font-size: 0.72rem;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.tk-row-arrow {
  flex: none;
  color: #84948b;
}

.tk-back-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  margin-top: 1.15rem;
  margin-bottom: 0.75rem;
  padding: 0.35rem 0.65rem;
  border-radius: 0.45rem;
  color: #476054;
  font-size: 0.8rem;
  font-weight: 650;
}

.tk-back-btn:hover {
  background: #eef4f1;
  color: #066345;
}

.tk-form-card,
.tk-detail-card {
  border: 1px solid #e1e8e4;
  border-radius: 0.9rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
  overflow: hidden;
}

.tk-form-head,
.tk-detail-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  padding: 1.15rem 1.35rem;
  border-bottom: 1px solid #eef2ef;
  background: #fcfdfc;
}

.tk-form-head {
  justify-content: flex-start;
}

.tk-form-icon {
  display: grid;
  width: 2.35rem;
  height: 2.35rem;
  flex: none;
  place-items: center;
  border-radius: 0.6rem;
  background: #e8f4ee;
  color: #06744f;
}

.tk-form-head h2,
.tk-detail-head h2 {
  color: #13221b;
  font-size: 1.02rem;
  font-weight: 750;
  letter-spacing: -0.015em;
}

.tk-form-head p {
  margin-top: 0.14rem;
  color: #63736a;
  font-size: 0.78rem;
}

.tk-form-body {
  display: grid;
  gap: 1.1rem;
  padding: 1.3rem 1.35rem;
}

.tk-field {
  display: grid;
  gap: 0.42rem;
}

.tk-field > span {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  color: #22352c;
  font-size: 0.8rem;
  font-weight: 650;
}

.tk-field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.tk-field-label-row small {
  color: #7c8b83;
  font-size: 0.72rem;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.tk-field input,
.tk-field textarea {
  width: 100%;
  padding: 0.65rem 0.8rem;
  border: 1px solid #d5dfd9;
  border-radius: 0.6rem;
  background: #ffffff;
  color: #13221b;
  font: inherit;
  font-size: 0.85rem;
  outline: none;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.tk-field input:focus,
.tk-field textarea:focus {
  border-color: #0b7b56;
  box-shadow: 0 0 0 3px rgb(11 123 86 / 10%);
}

.tk-opt-tag {
  padding: 0.08rem 0.42rem;
  border-radius: 999px;
  background: #f1f4f2;
  color: #63736a;
  font-size: 0.65rem;
  font-weight: 650;
}

.tk-dropzone {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.85rem;
  padding: 0.95rem 1.05rem;
  border: 1.5px dashed #cbd8d0;
  border-radius: 0.7rem;
  background: #f9fbfa;
  color: #466053;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.tk-dropzone:hover {
  border-color: #0c7b57;
  background: #f2f9f5;
}

.tk-dropzone input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.tk-drop-copy {
  display: grid;
  gap: 0.12rem;
}

.tk-drop-copy strong {
  color: #16261f;
  font-size: 0.82rem;
  font-weight: 650;
}

.tk-drop-copy small {
  color: #6b7b72;
  font-size: 0.73rem;
}

.tk-remove-file {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  width: fit-content;
  color: #9b3421;
  font-size: 0.74rem;
  font-weight: 650;
}

.tk-form-foot {
  display: flex;
  justify-content: flex-end;
  gap: 0.6rem;
  padding-top: 0.85rem;
  border-top: 1px solid #eef2ef;
}

.tk-detail-titles {
  display: grid;
  gap: 0.35rem;
}

.tk-detail-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.65rem;
  color: #6b7b72;
  font-size: 0.74rem;
}

.tk-msg-count-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
  background: #eef4f1;
  color: #355447;
  font-size: 0.74rem;
  font-weight: 650;
}

.tk-thread {
  display: grid;
  gap: 1rem;
  list-style: none;
  margin: 0;
  padding: 1.35rem;
  background: #f8faf9;
}

.tk-msg {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
}

.tk-msg.is-own {
  flex-direction: row-reverse;
}

.tk-msg-avatar {
  display: grid;
  width: 2rem;
  height: 2rem;
  flex: none;
  place-items: center;
  border-radius: 999px;
  background: #e1f1e9;
  color: #066345;
  font-size: 0.76rem;
  font-weight: 750;
}

.tk-msg-avatar.is-support {
  background: #143628;
  color: #ffffff;
}

.tk-msg-body {
  display: grid;
  gap: 0.25rem;
  max-width: min(82%, 38rem);
}

.tk-msg.is-own .tk-msg-body {
  justify-items: end;
}

.tk-msg-head {
  display: flex;
  align-items: baseline;
  gap: 0.5rem;
  font-size: 0.73rem;
}

.tk-msg-head strong {
  color: #20332a;
  font-weight: 700;
}

.tk-msg-head time {
  color: #7d8c84;
  font-size: 0.69rem;
}

.tk-msg-bubble {
  display: grid;
  gap: 0.55rem;
  padding: 0.75rem 0.95rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.8rem;
  background: #ffffff;
  color: #16241d;
  font-size: 0.85rem;
  line-height: 1.5;
  box-shadow: 0 1px 2px rgb(15 41 28 / 4%);
}

.tk-msg.is-own .tk-msg-bubble {
  border-color: #cde3d7;
  background: #eff8f3;
}

.tk-msg-bubble p {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.tk-attachment-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  width: fit-content;
  max-width: 100%;
  padding: 0.4rem 0.7rem;
  border: 1px solid #d5e2da;
  border-radius: 0.5rem;
  background: #f9fbfa;
  color: #066345;
  font-size: 0.76rem;
  font-weight: 600;
}

.tk-attachment-chip:hover {
  background: #e9f5ee;
}

.tk-attach-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tk-attachment-chip small {
  color: #6b7b72;
  font-weight: 500;
  white-space: nowrap;
}

.tk-composer {
  display: grid;
  gap: 0.65rem;
  padding: 1rem 1.35rem 1.15rem;
  border-top: 1px solid #e6ebe8;
  background: #ffffff;
}

.tk-composer textarea {
  width: 100%;
  padding: 0.7rem 0.85rem;
  border: 1px solid #d5dfd9;
  border-radius: 0.65rem;
  background: #ffffff;
  color: #13221b;
  font: inherit;
  font-size: 0.85rem;
  resize: vertical;
  outline: none;
}

.tk-composer textarea:focus {
  border-color: #0b7b56;
  box-shadow: 0 0 0 3px rgb(11 123 86 / 10%);
}

.tk-composer-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.tk-attach-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem;
}

.tk-file-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 2.1rem;
  padding: 0 0.75rem;
  border: 1px solid #d5e0da;
  border-radius: 0.5rem;
  background: #f9fbfa;
  color: #214032;
  font-size: 0.76rem;
  font-weight: 600;
  cursor: pointer;
}

.tk-file-btn:hover {
  background: #edf5f0;
}

.tk-file-btn input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.tk-file-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.22rem 0.55rem;
  border-radius: 999px;
  background: #e6f4ee;
  color: #056343;
  font-size: 0.73rem;
  font-weight: 600;
}

.tk-file-hint {
  color: #7c8b83;
  font-size: 0.73rem;
}

.tk-btn-primary,
.tk-btn-secondary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  height: 2.35rem;
  padding: 0 1.05rem;
  border-radius: 0.55rem;
  font-size: 0.8rem;
  font-weight: 650;
  white-space: nowrap;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.tk-btn-primary {
  background: #06744f;
  color: #ffffff;
}

.tk-btn-primary:hover:not(:disabled) {
  background: #055f41;
}

.tk-btn-primary:disabled {
  background: #cfd9d3;
  color: #ffffff;
  cursor: not-allowed;
}

.tk-btn-secondary {
  border: 1px solid #d2ded7;
  background: #ffffff;
  color: #1c3227;
}

.tk-btn-secondary:hover {
  background: #f2f7f4;
}

@media (max-width: 720px) {
  .tk-kpis {
    grid-template-columns: 1fr;
  }
}
</style>
