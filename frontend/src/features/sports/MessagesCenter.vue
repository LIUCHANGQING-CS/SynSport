<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  ArrowLeft,
  ArrowUpRight,
  CalendarDays,
  Compass,
  Info,
  Megaphone,
  MessageSquare,
  Search,
  SendHorizontal,
  SquarePen,
  Users,
  X,
} from 'lucide-vue-next'
import { api, errorText, label } from './sportsApi'

type Person = { account_code: string; display_name: string | null; avatar_url: string | null }
type Direct = { person: Person; last: { body: string; created: string } | null; unread: number }
type Group = {
  activity_id: number
  title: string
  sport: string
  starts_at: string
  status: 'published' | 'cancelled'
  unread: number
  member_count: number
  owned: boolean
  last: { body: string; created: string; kind: string } | null
}
type Message = {
  id: number
  body: string
  created: string
  mine: boolean
  sender_code?: string
  sender_name?: string | null
  kind?: string
}
type Selected = { kind: 'direct' | 'group'; key: string }
type DisplayMessage = Message & {
  dateKey: string
  dateLabel: string
  showDateDivider: boolean
  showSender: boolean
  groupedWithPrev: boolean
}

const props = defineProps<{ initialFocus: 'all' | 'groups' }>()
const emit = defineEmits<{ messagesChanged: [] }>()

const direct = ref<Direct[]>([])
const groups = ref<Group[]>([])
const filter = ref<'all' | 'direct' | 'groups'>(props.initialFocus)
const search = ref('')
const selected = ref<Selected | null>(null)
const activePerson = ref<Person | null>(null)
const messages = ref<Message[]>([])
const hasMore = ref(false)
const loadingOlder = ref(false)
const memberResults = ref<Person[]>([])
const connection = ref<'connecting' | 'live' | 'reconnecting'>('connecting')
const scrollArea = ref<HTMLElement>()
const searchInput = ref<HTMLInputElement>()
const composeInput = ref<HTMLTextAreaElement>()
const compose = ref('')
const announcement = ref(false)
const infoOpen = ref(false)
const loading = ref(true)
const threadLoading = ref(false)
const busy = ref(false)
const error = ref('')

let stream: EventSource | null = null
let searchTimer: number | undefined
let refreshBusy = false
let pendingSend: { target: string; body: string; announcement: boolean; nonce: string } | null = null

const CAMPUS_TZ = 'Asia/Kuala_Lumpur'
const timeFmt = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: CAMPUS_TZ })
const shortDateFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: CAMPUS_TZ })
const fullDateFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: CAMPUS_TZ })
const dayKeyFmt = new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: '2-digit', day: '2-digit', timeZone: CAMPUS_TZ })
const dateTimeFmt = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: CAMPUS_TZ })

function normalize(value: string) {
  return value.endsWith('Z') || value.includes('+') ? value : value.replace(' ', 'T') + 'Z'
}

function dayKey(value: string) {
  return dayKeyFmt.format(new Date(normalize(value)))
}

function formatDayLabel(value: string) {
  const target = new Date(normalize(value))
  const today = dayKeyFmt.format(new Date())
  const yesterday = dayKeyFmt.format(new Date(Date.now() - 86_400_000))
  const key = dayKeyFmt.format(target)
  if (key === today) return 'Today'
  if (key === yesterday) return 'Yesterday'
  return fullDateFmt.format(target)
}

function formatListTime(value: string) {
  const target = new Date(normalize(value))
  const today = dayKeyFmt.format(new Date())
  const yesterday = dayKeyFmt.format(new Date(Date.now() - 86_400_000))
  const key = dayKeyFmt.format(target)
  if (key === today) return timeFmt.format(target)
  if (key === yesterday) return 'Yesterday'
  return shortDateFmt.format(target)
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return '?'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
}

const totalUnread = computed(
  () =>
    direct.value.reduce((sum, item) => sum + item.unread, 0) +
    groups.value.reduce((sum, item) => sum + item.unread, 0),
)

const tabCounts = computed(() => ({
  all: direct.value.length + groups.value.length,
  direct: direct.value.length,
  groups: groups.value.length,
}))

const visible = computed(() => {
  const q = search.value.trim().toLocaleLowerCase()
  const entries = [
    ...(filter.value === 'groups'
      ? []
      : direct.value.map(item => ({
          kind: 'direct' as const,
          key: item.person.account_code,
          title: item.person.display_name || item.person.account_code,
          subtitle: item.last?.body || 'Start a conversation',
          created: item.last?.created || '',
          unread: item.unread,
          avatar: item.person.avatar_url,
          badge: null as string | null,
          isAnnouncement: false,
          isCancelled: false,
        }))),
    ...(filter.value === 'direct'
      ? []
      : groups.value.map(item => ({
          kind: 'group' as const,
          key: String(item.activity_id),
          title: item.title,
          subtitle: item.last?.body || (item.status === 'cancelled' ? 'Session cancelled · read only' : 'No messages yet'),
          created: item.last?.created || item.starts_at,
          unread: item.unread,
          avatar: null,
          badge: label(item.sport),
          isAnnouncement: item.last?.kind === 'announcement',
          isCancelled: item.status === 'cancelled',
        }))),
  ]
  return entries
    .filter(item => !q || [item.title, item.subtitle, item.key, item.badge || ''].some(value => value.toLocaleLowerCase().includes(q)))
    .sort(
      (a, b) =>
        Date.parse(normalize(b.created || '1970-01-01T00:00:00Z')) -
        Date.parse(normalize(a.created || '1970-01-01T00:00:00Z')),
    )
})

const displayMessages = computed<DisplayMessage[]>(() => {
  let prevDay = ''
  let prevSenderKey = ''
  let prevTime = 0
  return messages.value.map(message => {
    const dk = dayKey(message.created)
    const timestamp = Date.parse(normalize(message.created))
    const senderKey = message.mine ? '__me__' : message.sender_code || selected.value?.key || 'other'
    const showDateDivider = dk !== prevDay
    const isAnnouncement = message.kind === 'announcement'
    const groupedWithPrev =
      !showDateDivider && !isAnnouncement && senderKey === prevSenderKey && timestamp - prevTime < 5 * 60_000
    const showSender = selected.value?.kind === 'group' && !message.mine && (!groupedWithPrev || isAnnouncement)
    prevDay = dk
    prevSenderKey = isAnnouncement ? '' : senderKey
    prevTime = timestamp
    return {
      ...message,
      dateKey: dk,
      dateLabel: formatDayLabel(message.created),
      showDateDivider,
      showSender,
      groupedWithPrev,
    }
  })
})

const selectedDirect = computed(() =>
  selected.value?.kind === 'direct'
    ? direct.value.find(item => item.person.account_code === selected.value?.key)
    : null,
)
const selectedGroup = computed(() =>
  selected.value?.kind === 'group'
    ? groups.value.find(item => String(item.activity_id) === selected.value?.key)
    : null,
)
const selectedTitle = computed(
  () =>
    selectedDirect.value?.person.display_name ||
    activePerson.value?.display_name ||
    selectedDirect.value?.person.account_code ||
    activePerson.value?.account_code ||
    selectedGroup.value?.title ||
    '',
)
const canSend = computed(() => selected.value?.kind === 'direct' || selectedGroup.value?.status === 'published')
const connectionLabel = computed(() =>
  connection.value === 'live' ? 'Live' : connection.value === 'reconnecting' ? 'Reconnecting' : 'Connecting',
)

watch(search, value => {
  window.clearTimeout(searchTimer)
  memberResults.value = []
  const q = value.trim()
  if (q.length < 2) return
  searchTimer = window.setTimeout(async () => {
    try {
      const result = await api<{
        people: { account_code: string; profile: { display_name: string | null; avatar_url: string | null }; can_message: boolean }[]
      }>('community/partners?q=' + encodeURIComponent(q))
      if (search.value.trim() !== q) return
      memberResults.value = result.people
        .filter(item => item.can_message && !direct.value.some(row => row.person.account_code === item.account_code))
        .slice(0, 8)
        .map(item => ({
          account_code: item.account_code,
          display_name: item.profile.display_name,
          avatar_url: item.profile.avatar_url,
        }))
    } catch {
      memberResults.value = []
    }
  }, 250)
})

function resizeComposer() {
  const el = composeInput.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 144) + 'px'
}

watch(compose, () => {
  void nextTick(resizeComposer)
})

function focusSearch() {
  searchInput.value?.focus()
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [directData, groupData] = await Promise.allSettled([
      api<{ conversations: Direct[] }>('community/messages'),
      api<{ chats: Group[] }>('sports/group-chats'),
    ])
    direct.value = directData.status === 'fulfilled' ? directData.value.conversations : []
    groups.value = groupData.status === 'fulfilled' ? groupData.value.chats : []
    if (directData.status === 'rejected' || groupData.status === 'rejected') {
      error.value = 'Some conversations could not be loaded.'
    }
    const params = new URLSearchParams(location.search)
    const withCode = params.get('with')
    const session = params.get('session')
    if (withCode) await open({ kind: 'direct', key: withCode })
    else if (session && groups.value.some(item => String(item.activity_id) === session)) {
      await open({ kind: 'group', key: session })
    }
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    loading.value = false
  }
}

async function open(item: Selected) {
  threadLoading.value = true
  error.value = ''
  selected.value = item
  hasMore.value = false
  announcement.value = false
  infoOpen.value = false
  try {
    if (item.kind === 'direct') {
      const result = await api<{ person: Person; messages: Message[]; has_more: boolean }>(
        'community/messages/' + encodeURIComponent(item.key),
      )
      messages.value = result.messages
      hasMore.value = result.has_more
      activePerson.value = result.person
      const existing = direct.value.find(row => row.person.account_code === item.key)
      if (existing) existing.unread = 0
      history.replaceState(null, '', '/messages?with=' + encodeURIComponent(item.key))
    } else {
      activePerson.value = null
      const id = Number(item.key)
      const result = await api<{ messages: Message[]; has_more: boolean }>('sports/group-chats/' + id)
      messages.value = result.messages
      hasMore.value = result.has_more
      await api('sports/group-chats/' + id + '/read', 'POST')
      const existing = groups.value.find(row => row.activity_id === id)
      if (existing) existing.unread = 0
      history.replaceState(null, '', '/messages?view=groups&session=' + id)
    }
    emit('messagesChanged')
    await nextTick()
    scrollArea.value?.scrollTo({ top: scrollArea.value.scrollHeight })
    composeInput.value?.focus()
    resizeComposer()
  } catch (cause) {
    error.value = errorText(cause)
    selected.value = null
    messages.value = []
  } finally {
    threadLoading.value = false
  }
}

async function older() {
  if (!selected.value || !hasMore.value || !messages.value.length) return
  loadingOlder.value = true
  error.value = ''
  try {
    const item = selected.value
    const path =
      item.kind === 'direct'
        ? 'community/messages/' + encodeURIComponent(item.key)
        : 'sports/group-chats/' + item.key
    const result = await api<{ messages: Message[]; has_more: boolean }>(
      path + '?before_id=' + messages.value[0].id,
    )
    const oldHeight = scrollArea.value?.scrollHeight || 0
    messages.value = [...result.messages, ...messages.value]
    hasMore.value = result.has_more
    await nextTick()
    if (scrollArea.value) scrollArea.value.scrollTop += scrollArea.value.scrollHeight - oldHeight
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    loadingOlder.value = false
  }
}

async function refresh() {
  if (refreshBusy || document.hidden) return
  refreshBusy = true
  try {
    const [directData, groupData] = await Promise.all([
      api<{ conversations: Direct[] }>('community/messages'),
      api<{ chats: Group[] }>('sports/group-chats'),
    ])
    direct.value = directData.conversations
    groups.value = groupData.chats
    if (selected.value) {
      const item = selected.value
      const path =
        item.kind === 'direct'
          ? 'community/messages/' + encodeURIComponent(item.key)
          : 'sports/group-chats/' + item.key
      const result = await api<{ messages: Message[] }>(path)
      if (selected.value.kind === item.kind && selected.value.key === item.key) {
        const seen = new Set(messages.value.map(message => message.id))
        const incoming = result.messages.filter(message => !seen.has(message.id))
        if (incoming.length) {
          const atBottom =
            !scrollArea.value ||
            scrollArea.value.scrollHeight - scrollArea.value.scrollTop - scrollArea.value.clientHeight < 90
          messages.value = [...messages.value, ...incoming]
          await nextTick()
          if (atBottom) scrollArea.value?.scrollTo({ top: scrollArea.value.scrollHeight })
        }
        if (item.kind === 'group') await api('sports/group-chats/' + item.key + '/read', 'POST')
      }
    }
    emit('messagesChanged')
  } catch {
    connection.value = 'reconnecting'
  } finally {
    refreshBusy = false
  }
}

function connect() {
  stream?.close()
  connection.value = 'connecting'
  stream = new EventSource('/api/community/message-events')
  stream.onopen = () => {
    connection.value = 'live'
  }
  stream.onmessage = () => {
    void refresh()
  }
  stream.onerror = () => {
    connection.value = 'reconnecting'
  }
}

function close() {
  selected.value = null
  messages.value = []
  history.replaceState(null, '', '/messages')
}

function onComposerKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    void send()
  }
}

async function send() {
  if (!selected.value || !canSend.value || !compose.value.trim()) return
  busy.value = true
  error.value = ''
  const target = { ...selected.value }
  try {
    const path =
      target.kind === 'direct'
        ? 'community/messages/' + encodeURIComponent(target.key)
        : 'sports/group-chats/' + target.key
    const text = compose.value.trim()
    if (
      !pendingSend ||
      pendingSend.target !== path ||
      pendingSend.body !== text ||
      pendingSend.announcement !== announcement.value
    ) {
      pendingSend = { target: path, body: text, announcement: announcement.value, nonce: crypto.randomUUID() }
    }
    await api(path, 'POST', {
      body: text,
      client_nonce: pendingSend.nonce,
      ...(target.kind === 'group' ? { announcement: announcement.value } : {}),
    })
    pendingSend = null
    compose.value = ''
    announcement.value = false
    await nextTick()
    resizeComposer()
    await open(target)
    const [directData, groupData] = await Promise.all([
      api<{ conversations: Direct[] }>('community/messages'),
      api<{ chats: Group[] }>('sports/group-chats'),
    ])
    direct.value = directData.conversations
    groups.value = groupData.chats
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}

watch(
  () => props.initialFocus,
  value => {
    filter.value = value
    selected.value = null
    messages.value = []
    void load()
  },
)
onMounted(() => {
  void load()
  connect()
})
onUnmounted(() => {
  stream?.close()
  window.clearTimeout(searchTimer)
})</script>

<template>
  <section class="inbox-shell" :aria-busy="loading || busy" aria-label="Messages workspace">
    <aside class="inbox-rail" :class="{ 'is-hidden-mobile': selected }" aria-label="Conversations">
      <div class="inbox-rail-head">
        <div class="inbox-rail-title">
          <h1>Inbox</h1>
          <span v-if="totalUnread" class="inbox-total-badge">{{ totalUnread > 99 ? '99+' : totalUnread }}</span>
          <span class="inbox-status-dot" :class="connection" :title="connectionLabel">
            <span class="inbox-status-pulse" aria-hidden="true"></span>
            <span class="sr-only">{{ connectionLabel }}</span>
          </span>
        </div>
        <button
          type="button"
          class="inbox-icon-btn"
          title="Find a partner to message"
          aria-label="New message — search members"
          @click="focusSearch"
        >
          <SquarePen :size="17" aria-hidden="true" />
        </button>
      </div>

      <div class="inbox-search-wrap">
        <label class="inbox-search">
          <Search :size="15" aria-hidden="true" />
          <input
            ref="searchInput"
            v-model="search"
            type="search"
            placeholder="Search chats or members…"
            aria-label="Search conversations or members"
          >
          <button
            v-if="search"
            type="button"
            class="inbox-search-clear"
            aria-label="Clear search"
            @click="search = ''"
          >
            <X :size="14" aria-hidden="true" />
          </button>
        </label>
      </div>

      <div class="inbox-segmented" role="group" aria-label="Conversation type">
        <button
          v-for="option in (['all', 'direct', 'groups'] as const)"
          :key="option"
          type="button"
          :aria-pressed="filter === option"
          @click="filter = option"
        >
          <span>{{ option === 'all' ? 'All' : option === 'direct' ? 'Direct' : 'Groups' }}</span>
          <small>{{ tabCounts[option] }}</small>
        </button>
      </div>

      <div v-if="error" class="inbox-banner-error" role="alert">
        <span>{{ error }}</span>
        <button type="button" @click="load">Retry</button>
      </div>

      <div class="inbox-list-scroll">
        <div v-if="loading" class="inbox-skeleton-list" role="status" aria-label="Loading conversations">
          <div v-for="n in 4" :key="n" class="inbox-skeleton-row">
            <span class="inbox-skel-avatar"></span>
            <span class="inbox-skel-lines">
              <span class="inbox-skel-line wide"></span>
              <span class="inbox-skel-line short"></span>
            </span>
          </div>
        </div>

        <ul v-else-if="visible.length" class="inbox-convo-list">
          <li v-for="item in visible" :key="item.kind + item.key">
            <button
              type="button"
              class="inbox-convo-item"
              :class="{ 'is-active': selected?.kind === item.kind && selected.key === item.key }"
              :aria-current="selected?.kind === item.kind && selected.key === item.key ? 'true' : undefined"
              @click="open({ kind: item.kind, key: item.key })"
            >
              <span class="inbox-avatar" :class="{ 'is-group': item.kind === 'group', 'is-muted': item.isCancelled }">
                <Users v-if="item.kind === 'group'" :size="18" aria-hidden="true" />
                <img v-else-if="item.avatar" :src="item.avatar" alt="">
                <span v-else>{{ initials(item.title) }}</span>
              </span>
              <span class="inbox-convo-main">
                <span class="inbox-convo-top">
                  <strong>{{ item.title }}</strong>
                  <time v-if="item.created">{{ formatListTime(item.created) }}</time>
                </span>
                <span class="inbox-convo-bottom">
                  <span class="inbox-convo-preview">
                    <span v-if="item.isAnnouncement" class="inbox-tag-mini">Announcement</span>
                    <span v-else-if="item.badge && item.kind === 'group' && !item.isCancelled" class="inbox-tag-sport">{{ item.badge }}</span>
                    <span class="inbox-preview-text">{{ item.subtitle }}</span>
                  </span>
                  <em v-if="item.unread" class="inbox-unread-pill">{{ item.unread > 99 ? '99+' : item.unread }}</em>
                </span>
              </span>
            </button>
          </li>
        </ul>

        <div v-else class="inbox-rail-empty">
          <div class="inbox-rail-empty-icon">
            <MessageSquare :size="20" aria-hidden="true" />
          </div>
          <strong>{{ search ? 'No matching chats' : 'Your inbox is clear' }}</strong>
          <p>
            {{
              search
                ? 'Try a different name, sport, or member code.'
                : 'Start a direct message with a partner or join a session group chat.'
            }}
          </p>
          <a v-if="!search" href="/partners" class="inbox-rail-cta">Find partners</a>
        </div>

        <div v-if="memberResults.length" class="inbox-members">
          <h2>Start a conversation</h2>
          <button
            v-for="person in memberResults"
            :key="person.account_code"
            type="button"
            class="inbox-member-row"
            @click="open({ kind: 'direct', key: person.account_code })"
          >
            <span class="inbox-avatar is-sm">
              <img v-if="person.avatar_url" :src="person.avatar_url" alt="">
              <span v-else>{{ initials(person.display_name || person.account_code) }}</span>
            </span>
            <span class="inbox-member-copy">
              <strong>{{ person.display_name || person.account_code }}</strong>
              <small>{{ person.account_code }} · Message</small>
            </span>
            <ArrowUpRight :size="15" class="inbox-member-arrow" aria-hidden="true" />
          </button>
        </div>
      </div>

      <footer class="inbox-rail-footer">
        <span class="inbox-live-caption" :class="connection">
          <span class="inbox-status-pulse" aria-hidden="true"></span>
          {{ connection === 'live' ? 'Real-time sync active' : connection === 'reconnecting' ? 'Reconnecting to live updates…' : 'Connecting…' }}
        </span>
      </footer>
    </aside>

    <div class="inbox-stage" :class="{ 'is-hidden-mobile': !selected }">
      <div v-if="!selected" class="inbox-stage-empty">
        <div class="inbox-empty-emblem">
          <span><MessageSquare :size="26" aria-hidden="true" /></span>
        </div>
        <h2>Select a conversation</h2>
        <p>Pick a direct message or session group chat from the left to read messages, coordinate courts, and send updates.</p>
        <div class="inbox-empty-actions">
          <a href="/partners" class="inbox-btn-primary">
            <Users :size="16" aria-hidden="true" />
            Find partners
          </a>
          <a href="/sports?view=discover" class="inbox-btn-secondary">
            <Compass :size="16" aria-hidden="true" />
            Browse sessions
          </a>
        </div>
      </div>

      <template v-else>
        <header class="inbox-thread-header">
          <button type="button" class="inbox-back-btn" aria-label="Back to conversations" @click="close">
            <ArrowLeft :size="18" aria-hidden="true" />
          </button>
          <span class="inbox-avatar" :class="{ 'is-group': selected.kind === 'group' }">
            <Users v-if="selected.kind === 'group'" :size="18" aria-hidden="true" />
            <img
              v-else-if="selectedDirect?.person.avatar_url || activePerson?.avatar_url"
              :src="selectedDirect?.person.avatar_url || activePerson?.avatar_url || ''"
              alt=""
            >
            <span v-else>{{ initials(selectedTitle) }}</span>
          </span>
          <div class="inbox-thread-identity">
            <h2>{{ selectedTitle }}</h2>
            <p v-if="selected.kind === 'group' && selectedGroup">
              <span>{{ label(selectedGroup.sport) }}</span>
              <span aria-hidden="true">·</span>
              <span>{{ selectedGroup.member_count }} members</span>
              <span v-if="selectedGroup.status === 'cancelled'" class="inbox-pill-cancelled">Cancelled</span>
            </p>
            <p v-else>
              <span>{{ selectedDirect?.person.account_code || activePerson?.account_code }}</span>
              <span aria-hidden="true">·</span>
              <span>Direct message</span>
            </p>
          </div>
          <div class="inbox-thread-actions">
            <a
              v-if="selectedGroup && selectedGroup.status === 'published'"
              :href="'/sports?view=discover&activity=' + selected.key"
              class="inbox-header-link"
              title="Open session details"
            >
              <span>View session</span>
              <ArrowUpRight :size="15" aria-hidden="true" />
            </a>
            <button
              type="button"
              class="inbox-icon-btn"
              :class="{ 'is-active': infoOpen }"
              :aria-expanded="infoOpen"
              aria-label="Conversation details"
              @click="infoOpen = !infoOpen"
            >
              <Info :size="18" aria-hidden="true" />
            </button>
          </div>
        </header>

        <div v-if="infoOpen" class="inbox-info-strip">
          <template v-if="selectedGroup">
            <div class="inbox-info-meta">
              <span class="inbox-info-chip">{{ label(selectedGroup.sport) }}</span>
              <span><CalendarDays :size="14" aria-hidden="true" /> {{ dateTimeFmt.format(new Date(selectedGroup.starts_at)) }} MYT</span>
              <span><Users :size="14" aria-hidden="true" /> {{ selectedGroup.member_count }} participants</span>
            </div>
            <a v-if="selectedGroup.status === 'published'" :href="'/sports?view=discover&activity=' + selected.key">
              Session details <ArrowUpRight :size="14" aria-hidden="true" />
            </a>
          </template>
          <template v-else>
            <div class="inbox-info-meta">
              <strong>{{ selectedTitle }}</strong>
              <span>Member ID: {{ activePerson?.account_code || selectedDirect?.person.account_code }}</span>
            </div>
          </template>
        </div>

        <p v-if="selectedGroup?.status === 'cancelled'" class="inbox-closed-bar" role="status">
          This session has been cancelled. Previous messages remain available in read-only mode.
        </p>

        <div ref="scrollArea" class="inbox-messages-area">
          <div class="inbox-messages-inner">
            <button
              v-if="hasMore"
              type="button"
              class="inbox-load-older"
              :disabled="loadingOlder"
              @click="older"
            >
              {{ loadingOlder ? 'Loading earlier messages…' : 'Load earlier messages' }}
            </button>

            <p v-if="threadLoading" class="inbox-thread-status" role="status">Loading conversation…</p>
            <div v-else-if="!messages.length" class="inbox-thread-empty">
              <p>No messages yet</p>
              <span>Say hello to coordinate times, courts, or equipment.</span>
            </div>

            <ol v-else class="inbox-message-list">
              <li
                v-for="message in displayMessages"
                :key="message.id"
                class="inbox-message-entry"
                :class="{ 'is-grouped': message.groupedWithPrev }"
              >
                <div v-if="message.showDateDivider" class="inbox-date-divider">
                  <span>{{ message.dateLabel }}</span>
                </div>

                <div
                  class="inbox-message-row"
                  :class="{
                    'is-mine': message.mine,
                    'is-announcement': message.kind === 'announcement',
                  }"
                >
                  <span
                    v-if="!message.mine"
                    class="inbox-msg-avatar"
                    :class="{ 'is-spacer': message.groupedWithPrev && message.kind !== 'announcement' }"
                    aria-hidden="true"
                  >
                    {{ initials(message.sender_name || message.sender_code || selectedTitle) }}
                  </span>

                  <div class="inbox-msg-stack">
                    <span v-if="message.showSender" class="inbox-msg-sender">
                      {{ message.sender_name || message.sender_code }}
                    </span>
                    <div class="inbox-bubble">
                      <span v-if="message.kind === 'announcement'" class="inbox-announce-label">
                        <Megaphone :size="13" aria-hidden="true" />
                        Organiser announcement
                      </span>
                      <p>{{ message.body }}</p>
                    </div>
                    <time class="inbox-msg-time" :datetime="normalize(message.created)">
                      {{ timeFmt.format(new Date(normalize(message.created))) }}
                    </time>
                  </div>
                </div>
              </li>
            </ol>
          </div>
        </div>

        <form v-if="canSend" class="inbox-composer-wrap" @submit.prevent="send">
          <div class="inbox-composer-box" :class="{ 'is-announcement': announcement }">
            <div v-if="selectedGroup?.owned" class="inbox-composer-top">
              <label class="inbox-announce-chip" :class="{ 'is-checked': announcement }">
                <input v-model="announcement" type="checkbox">
                <Megaphone :size="13" aria-hidden="true" />
                <span>Send as announcement</span>
              </label>
            </div>
            <label class="sr-only" for="message-compose">Type a message</label>
            <textarea
              id="message-compose"
              ref="composeInput"
              v-model="compose"
              maxlength="2000"
              rows="1"
              :placeholder="announcement ? 'Share an announcement with everyone in this session…' : `Message ${selectedTitle}…`"
              @keydown="onComposerKeydown"
            ></textarea>
            <div class="inbox-composer-bar">
              <span class="inbox-composer-hint">
                <kbd>Enter</kbd> to send · <kbd>Shift</kbd>+<kbd>Enter</kbd> for new line
              </span>
              <div class="inbox-composer-right">
                <span v-if="compose.length > 1500" class="inbox-char-count">{{ compose.length }}/2000</span>
                <button
                  type="submit"
                  class="inbox-send-btn"
                  :disabled="busy || !compose.trim()"
                  aria-label="Send message"
                >
                  <SendHorizontal :size="17" aria-hidden="true" />
                </button>
              </div>
            </div>
          </div>
        </form>
      </template>
    </div>
  </section>
</template>

<style scoped>
.inbox-shell {
  display: grid;
  grid-template-columns: minmax(19rem, 22.5rem) minmax(0, 1fr);
  width: 100%;
  height: 100%;
  min-height: 0;
  background: #ffffff;
}

.inbox-rail {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  border-right: 1px solid #e6ebe8;
  background: #ffffff;
}

.inbox-rail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  height: 4rem;
  padding: 0 1rem 0 1.25rem;
  border-bottom: 1px solid #eef2ef;
}

.inbox-rail-title {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  min-width: 0;
}

.inbox-rail-title h1 {
  font-size: 1.125rem;
  font-weight: 750;
  letter-spacing: -0.02em;
  color: #12211a;
}

.inbox-total-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 1.35rem;
  height: 1.35rem;
  padding: 0 0.4rem;
  border-radius: 999px;
  background: #e6f4ee;
  color: #056b49;
  font-size: 0.72rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.inbox-status-dot {
  display: inline-flex;
  align-items: center;
  margin-left: 0.1rem;
}

.inbox-status-pulse {
  width: 0.45rem;
  height: 0.45rem;
  border-radius: 999px;
  background: #9ca7a1;
}

.live .inbox-status-pulse {
  background: #10b981;
  box-shadow: 0 0 0 3px rgb(16 185 129 / 18%);
}

.reconnecting .inbox-status-pulse {
  background: #d97706;
  box-shadow: 0 0 0 3px rgb(217 119 6 / 18%);
}

.inbox-icon-btn {
  display: grid;
  width: 2.15rem;
  height: 2.15rem;
  flex: none;
  place-items: center;
  border: 1px solid transparent;
  border-radius: 0.5rem;
  color: #4f5f57;
  transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.inbox-icon-btn:hover,
.inbox-icon-btn.is-active {
  background: #f0f5f2;
  color: #0a6346;
  border-color: #dde6e1;
}

.inbox-search-wrap {
  padding: 0.75rem 1rem 0.5rem;
}

.inbox-search {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  height: 2.3rem;
  padding: 0 0.65rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.55rem;
  background: #f7f9f8;
  color: #6b7a72;
  transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;
}

.inbox-search:focus-within {
  border-color: #0c7b57;
  background: #ffffff;
  box-shadow: 0 0 0 3px rgb(12 123 87 / 10%);
}

.inbox-search input {
  flex: 1;
  min-width: 0;
  background: transparent;
  color: #16241d;
  font-size: 0.82rem;
  outline: none;
}

.inbox-search input::placeholder {
  color: #84928a;
}

.inbox-search-clear {
  display: grid;
  width: 1.35rem;
  height: 1.35rem;
  place-items: center;
  border-radius: 999px;
  color: #74827a;
}

.inbox-search-clear:hover {
  background: #e6ece8;
  color: #1b2c23;
}

.inbox-segmented {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.2rem;
  margin: 0.25rem 1rem 0.75rem;
  padding: 0.2rem;
  border-radius: 0.6rem;
  background: #f1f5f3;
}

.inbox-segmented button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.35rem;
  height: 1.95rem;
  border-radius: 0.45rem;
  color: #53635b;
  font-size: 0.78rem;
  font-weight: 600;
  transition: background-color 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
}

.inbox-segmented button small {
  color: #809088;
  font-size: 0.69rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.inbox-segmented button[aria-pressed='true'] {
  background: #ffffff;
  color: #0e241a;
  box-shadow: 0 1px 2px rgb(16 32 24 / 8%), 0 0 0 1px rgb(16 32 24 / 4%);
}

.inbox-segmented button[aria-pressed='true'] small {
  color: #056b49;
}

.inbox-banner-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  margin: 0 1rem 0.6rem;
  padding: 0.55rem 0.75rem;
  border: 1px solid #f0cbc1;
  border-radius: 0.5rem;
  background: #fff5f2;
  color: #8f311d;
  font-size: 0.78rem;
}

.inbox-banner-error button {
  font-weight: 700;
  text-decoration: underline;
  white-space: nowrap;
}

.inbox-list-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 0 0.5rem 0.75rem;
}

.inbox-convo-list {
  display: grid;
  gap: 0.15rem;
}

.inbox-convo-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.7rem;
  width: 100%;
  padding: 0.7rem 0.75rem;
  border-radius: 0.6rem;
  text-align: left;
  transition: background-color 0.12s ease;
}

.inbox-convo-item:hover {
  background: #f5f8f6;
}

.inbox-convo-item.is-active {
  background: #ecf6f1;
}

.inbox-convo-item.is-active::before {
  position: absolute;
  top: 0.6rem;
  bottom: 0.6rem;
  left: 0;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: #06744f;
  content: '';
}

.inbox-avatar {
  display: grid;
  width: 2.5rem;
  height: 2.5rem;
  flex: none;
  place-items: center;
  overflow: hidden;
  border-radius: 999px;
  background: #e1f1e9;
  color: #056546;
  font-size: 0.8rem;
  font-weight: 750;
  letter-spacing: -0.02em;
}

.inbox-avatar.is-group {
  border-radius: 0.65rem;
  background: #e4f1ed;
  color: #085f45;
}

.inbox-avatar.is-muted {
  background: #eef1ef;
  color: #6b7670;
}

.inbox-avatar.is-sm {
  width: 2.1rem;
  height: 2.1rem;
  font-size: 0.72rem;
}

.inbox-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.inbox-convo-main {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 0.22rem;
}

.inbox-convo-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem;
}

.inbox-convo-top strong {
  overflow: hidden;
  color: #13221b;
  font-size: 0.84rem;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.inbox-convo-top time {
  flex: none;
  color: #7c8b83;
  font-size: 0.7rem;
  font-variant-numeric: tabular-nums;
}

.inbox-convo-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.inbox-convo-preview {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  min-width: 0;
  flex: 1;
}

.inbox-preview-text {
  overflow: hidden;
  color: #607067;
  font-size: 0.76rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.inbox-tag-mini,
.inbox-tag-sport {
  flex: none;
  padding: 0.08rem 0.38rem;
  border-radius: 0.28rem;
  font-size: 0.64rem;
  font-weight: 700;
  text-transform: capitalize;
}

.inbox-tag-mini {
  background: #fef3c7;
  color: #92400e;
}

.inbox-tag-sport {
  background: #eef4f1;
  color: #315948;
}

.inbox-unread-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  min-width: 1.2rem;
  height: 1.2rem;
  padding: 0 0.35rem;
  border-radius: 999px;
  background: #06744f;
  color: #ffffff;
  font-size: 0.68rem;
  font-style: normal;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.inbox-skeleton-list {
  display: grid;
  gap: 0.4rem;
  padding: 0.5rem 0.5rem;
}

.inbox-skeleton-row {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  padding: 0.55rem 0.5rem;
}

.inbox-skel-avatar {
  width: 2.5rem;
  height: 2.5rem;
  border-radius: 999px;
  background: linear-gradient(90deg, #eff3f0 25%, #e5ebe7 50%, #eff3f0 75%);
}

.inbox-skel-lines {
  display: grid;
  flex: 1;
  gap: 0.4rem;
}

.inbox-skel-line {
  height: 0.65rem;
  border-radius: 0.3rem;
  background: #edf2ef;
}

.inbox-skel-line.wide {
  width: 65%;
}

.inbox-skel-line.short {
  width: 45%;
}

.inbox-rail-empty {
  display: grid;
  justify-items: center;
  gap: 0.4rem;
  padding: 2.5rem 1.25rem;
  text-align: center;
}

.inbox-rail-empty-icon {
  display: grid;
  width: 2.6rem;
  height: 2.6rem;
  margin-bottom: 0.25rem;
  place-items: center;
  border: 1px solid #e2e9e5;
  border-radius: 0.7rem;
  background: #f6f9f7;
  color: #5d7367;
}

.inbox-rail-empty strong {
  color: #16261f;
  font-size: 0.86rem;
  font-weight: 650;
}

.inbox-rail-empty p {
  max-width: 15rem;
  color: #6b7b72;
  font-size: 0.76rem;
  line-height: 1.45;
}

.inbox-rail-cta {
  display: inline-flex;
  align-items: center;
  margin-top: 0.55rem;
  padding: 0.42rem 0.85rem;
  border: 1px solid #cfe0d7;
  border-radius: 0.5rem;
  background: #f3f9f6;
  color: #066948;
  font-size: 0.76rem;
  font-weight: 650;
  transition: background-color 0.15s ease;
}

.inbox-rail-cta:hover {
  background: #e4f3ec;
}

.inbox-members {
  margin-top: 0.75rem;
  padding: 0.75rem 0.5rem 0.25rem;
  border-top: 1px solid #edf1ee;
}

.inbox-members h2 {
  padding: 0 0.5rem 0.45rem;
  color: #718178;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.inbox-member-row {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  width: 100%;
  padding: 0.5rem;
  border-radius: 0.55rem;
  text-align: left;
}

.inbox-member-row:hover {
  background: #f4f8f5;
}

.inbox-member-copy {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 0.1rem;
}

.inbox-member-copy strong {
  overflow: hidden;
  color: #16241d;
  font-size: 0.8rem;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.inbox-member-copy small {
  color: #718178;
  font-size: 0.7rem;
}

.inbox-member-arrow {
  color: #8b9a91;
}

.inbox-rail-footer {
  display: flex;
  align-items: center;
  height: 2.6rem;
  padding: 0 1.1rem;
  border-top: 1px solid #eef2ef;
  background: #fbfcfb;
}

.inbox-live-caption {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  color: #6b7a72;
  font-size: 0.71rem;
  font-weight: 550;
}

.inbox-live-caption.live {
  color: #2f6852;
}

.inbox-live-caption.reconnecting {
  color: #9a5b0c;
}

.inbox-stage {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background: #f8faf9;
}

.inbox-stage-empty {
  display: grid;
  flex: 1;
  place-content: center;
  justify-items: center;
  gap: 0.55rem;
  padding: 2rem;
  text-align: center;
}

.inbox-empty-emblem {
  display: grid;
  width: 4.5rem;
  height: 4.5rem;
  margin-bottom: 0.4rem;
  place-items: center;
  border: 1px solid #e2eae5;
  border-radius: 1.25rem;
  background: #ffffff;
  box-shadow: 0 6px 20px rgb(15 41 28 / 6%);
}

.inbox-empty-emblem span {
  display: grid;
  width: 3rem;
  height: 3rem;
  place-items: center;
  border-radius: 0.85rem;
  background: #edf7f2;
  color: #06744f;
}

.inbox-stage-empty h2 {
  color: #13221b;
  font-size: 1.125rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.inbox-stage-empty p {
  max-width: 24rem;
  color: #63736a;
  font-size: 0.84rem;
  line-height: 1.5;
}

.inbox-empty-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.6rem;
  margin-top: 0.8rem;
}

.inbox-btn-primary,
.inbox-btn-secondary {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  height: 2.35rem;
  padding: 0 1rem;
  border-radius: 0.55rem;
  font-size: 0.8rem;
  font-weight: 650;
  white-space: nowrap;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.inbox-btn-primary {
  background: #06744f;
  color: #ffffff;
}

.inbox-btn-primary:hover {
  background: #055f41;
}

.inbox-btn-secondary {
  border: 1px solid #d5e0da;
  background: #ffffff;
  color: #1e3328;
}

.inbox-btn-secondary:hover {
  border-color: #b7c8bf;
  background: #f3f7f5;
}

.inbox-thread-header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  height: 4rem;
  flex: none;
  padding: 0 1.25rem;
  border-bottom: 1px solid #e6ebe8;
  background: #ffffff;
}

.inbox-back-btn {
  display: none;
}

.inbox-thread-identity {
  min-width: 0;
  flex: 1;
}

.inbox-thread-identity h2 {
  overflow: hidden;
  color: #12211a;
  font-size: 0.94rem;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.inbox-thread-identity p {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  margin-top: 0.1rem;
  color: #67776e;
  font-size: 0.74rem;
  text-transform: capitalize;
}

.inbox-pill-cancelled {
  padding: 0.05rem 0.4rem;
  border-radius: 999px;
  background: #fee9e4;
  color: #9b3421;
  font-size: 0.66rem;
  font-weight: 700;
}

.inbox-thread-actions {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.inbox-header-link {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  height: 2rem;
  padding: 0 0.7rem;
  border: 1px solid #dce5df;
  border-radius: 0.5rem;
  background: #f9fbfa;
  color: #214032;
  font-size: 0.75rem;
  font-weight: 600;
  white-space: nowrap;
}

.inbox-header-link:hover {
  background: #ecf5f0;
  border-color: #c6d8ce;
}

.inbox-info-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.65rem 1.25rem;
  border-bottom: 1px solid #e6ebe8;
  background: #f4f8f6;
  font-size: 0.76rem;
}

.inbox-info-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.8rem;
  color: #4d5f56;
}

.inbox-info-meta span {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}

.inbox-info-chip {
  padding: 0.14rem 0.5rem;
  border-radius: 999px;
  background: #e1f1e9;
  color: #066345;
  font-weight: 650;
  text-transform: capitalize;
}

.inbox-info-strip a {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: #06744f;
  font-weight: 650;
}

.inbox-closed-bar {
  padding: 0.55rem 1.25rem;
  border-bottom: 1px solid #f2dfc0;
  background: #fff8eb;
  color: #825210;
  font-size: 0.76rem;
  font-weight: 550;
}

.inbox-messages-area {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 1.25rem 1.5rem;
}

.inbox-messages-inner {
  display: flex;
  flex-direction: column;
  max-width: 52rem;
  margin-inline: auto;
}

.inbox-load-older {
  align-self: center;
  margin-bottom: 1rem;
  padding: 0.35rem 0.85rem;
  border: 1px solid #d9e3dd;
  border-radius: 999px;
  background: #ffffff;
  color: #355447;
  font-size: 0.73rem;
  font-weight: 600;
  box-shadow: 0 1px 2px rgb(16 32 24 / 4%);
}

.inbox-load-older:hover {
  background: #f2f7f4;
}

.inbox-thread-status {
  padding: 2rem 0;
  color: #6b7a72;
  font-size: 0.82rem;
  text-align: center;
}

.inbox-thread-empty {
  padding: 3.5rem 1rem;
  text-align: center;
}

.inbox-thread-empty p {
  color: #1f3329;
  font-size: 0.9rem;
  font-weight: 650;
}

.inbox-thread-empty span {
  display: block;
  margin-top: 0.25rem;
  color: #718178;
  font-size: 0.78rem;
}

.inbox-message-list {
  display: grid;
  gap: 0.85rem;
}

.inbox-message-entry.is-grouped {
  margin-top: -0.55rem;
}

.inbox-date-divider {
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0.65rem 0 0.35rem;
}

.inbox-date-divider span {
  padding: 0.2rem 0.65rem;
  border: 1px solid #e2e9e5;
  border-radius: 999px;
  background: #ffffff;
  color: #64746b;
  font-size: 0.69rem;
  font-weight: 600;
}

.inbox-message-row {
  display: flex;
  align-items: flex-end;
  gap: 0.55rem;
}

.inbox-message-row.is-mine {
  justify-content: flex-end;
}

.inbox-msg-avatar {
  display: grid;
  width: 1.85rem;
  height: 1.85rem;
  flex: none;
  place-items: center;
  border-radius: 999px;
  background: #deefe7;
  color: #076345;
  font-size: 0.68rem;
  font-weight: 700;
}

.inbox-msg-avatar.is-spacer {
  visibility: hidden;
}

.inbox-msg-stack {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  max-width: min(76%, 34rem);
  gap: 0.2rem;
}

.inbox-message-row.is-mine .inbox-msg-stack {
  align-items: flex-end;
}

.inbox-msg-sender {
  margin-left: 0.2rem;
  color: #53645b;
  font-size: 0.72rem;
  font-weight: 650;
}

.inbox-bubble {
  padding: 0.62rem 0.85rem;
  border: 1px solid #e2e9e5;
  border-radius: 0.9rem 0.9rem 0.9rem 0.25rem;
  background: #ffffff;
  color: #16241d;
  font-size: 0.855rem;
  line-height: 1.48;
  box-shadow: 0 1px 2px rgb(15 41 28 / 4%);
}

.inbox-bubble p {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.inbox-message-row.is-mine .inbox-bubble {
  border-color: #06744f;
  border-radius: 0.9rem 0.9rem 0.25rem 0.9rem;
  background: #06744f;
  color: #ffffff;
  box-shadow: 0 1px 3px rgb(6 116 79 / 18%);
}

.inbox-message-row.is-announcement .inbox-bubble {
  border-color: #efd08d;
  border-left: 3px solid #d97706;
  border-radius: 0.6rem;
  background: #fffcf3;
  color: #2f2410;
}

.inbox-announce-label {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  margin-bottom: 0.3rem;
  color: #b45309;
  font-size: 0.68rem;
  font-weight: 750;
  letter-spacing: 0.03em;
  text-transform: uppercase;
}

.inbox-msg-time {
  margin: 0 0.2rem;
  color: #84928a;
  font-size: 0.66rem;
  font-variant-numeric: tabular-nums;
}

.inbox-composer-wrap {
  flex: none;
  padding: 0.85rem 1.25rem 1rem;
  border-top: 1px solid #e6ebe8;
  background: #ffffff;
}

.inbox-composer-box {
  display: flex;
  flex-direction: column;
  max-width: 52rem;
  margin-inline: auto;
  border: 1px solid #d5e0da;
  border-radius: 0.8rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.inbox-composer-box:focus-within {
  border-color: #0b7b56;
  box-shadow: 0 0 0 3px rgb(11 123 86 / 10%);
}

.inbox-composer-box.is-announcement {
  border-color: #e5b864;
  background: #fffdf7;
}

.inbox-composer-top {
  display: flex;
  padding: 0.55rem 0.75rem 0;
}

.inbox-announce-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.2rem 0.55rem;
  border: 1px solid #dce5df;
  border-radius: 999px;
  background: #f6f9f7;
  color: #4f6158;
  font-size: 0.71rem;
  font-weight: 600;
  cursor: pointer;
}

.inbox-announce-chip input {
  width: 0.85rem;
  height: 0.85rem;
}

.inbox-announce-chip.is-checked {
  border-color: #e5b864;
  background: #fef3c7;
  color: #92400e;
}

.inbox-composer-box textarea {
  width: 100%;
  min-height: 2.85rem;
  max-height: 9rem;
  padding: 0.7rem 0.9rem 0.45rem;
  border: 0;
  background: transparent;
  color: #13221b;
  font: inherit;
  font-size: 0.86rem;
  line-height: 1.45;
  resize: none;
  outline: none;
}

.inbox-composer-box textarea::placeholder {
  color: #88968e;
}

.inbox-composer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.45rem 0.65rem 0.55rem 0.9rem;
}

.inbox-composer-hint {
  color: #89968f;
  font-size: 0.7rem;
}

.inbox-composer-hint kbd {
  padding: 0.05rem 0.3rem;
  border: 1px solid #dde5e0;
  border-radius: 0.25rem;
  background: #f6f9f7;
  color: #5b6b62;
  font-family: inherit;
  font-size: 0.66rem;
}

.inbox-composer-right {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.inbox-char-count {
  color: #7c8a82;
  font-size: 0.7rem;
  font-variant-numeric: tabular-nums;
}

.inbox-send-btn {
  display: grid;
  width: 2.2rem;
  height: 2.2rem;
  place-items: center;
  border-radius: 0.55rem;
  background: #06744f;
  color: #ffffff;
  transition: background-color 0.15s ease, opacity 0.15s ease;
}

.inbox-send-btn:hover:not(:disabled) {
  background: #055f41;
}

.inbox-send-btn:disabled {
  background: #cfd9d3;
  color: #ffffff;
  cursor: not-allowed;
}

@media (max-width: 900px) {
  .inbox-shell {
    grid-template-columns: minmax(16rem, 19rem) minmax(0, 1fr);
  }
  .inbox-header-link span {
    display: none;
  }
}

@media (max-width: 640px) {
  .inbox-shell {
    display: block;
  }
  .inbox-rail,
  .inbox-stage {
    height: 100%;
    border-right: 0;
  }
  .inbox-rail.is-hidden-mobile,
  .inbox-stage.is-hidden-mobile {
    display: none;
  }
  .inbox-back-btn {
    display: grid;
    width: 2rem;
    height: 2rem;
    flex: none;
    place-items: center;
    border-radius: 0.45rem;
    color: #365044;
  }
  .inbox-back-btn:hover {
    background: #f0f5f2;
  }
  .inbox-composer-hint {
    display: none;
  }
  .inbox-messages-area {
    padding: 1rem;
  }
}
</style>
