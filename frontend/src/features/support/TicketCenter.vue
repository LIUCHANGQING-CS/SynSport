<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowLeft, FileText, MessageSquare, Paperclip, Plus, Send } from 'lucide-vue-next'
import { api, errorText } from '../sports/sportsApi'

const props = defineProps<{ admin: boolean }>()
type Attachment = { id: number; name: string; mime: string; size: number }
type TicketSummary = { number: string; title: string; created: string; updated: string; message_count: number }
type Ticket = TicketSummary & { owner: boolean; messages: { id: number; body: string; created: string; author: string; mine: boolean; attachment: Attachment | null }[] }
const tickets = ref<TicketSummary[]>([])
const selected = ref<Ticket>()
const scope = ref<'mine' | 'all'>('mine')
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
const date = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })
const ticketCount = computed(() => tickets.value.length)

async function loadTickets() {
  loading.value = true
  error.value = ''
  try {
    const data = await api<{ tickets: TicketSummary[] }>('tickets?scope=' + scope.value)
    tickets.value = data.tickets
  } catch (cause) { error.value = errorText(cause) }
  finally { loading.value = false }
}

async function openTicket(number: string) {
  loading.value = true
  error.value = ''
  try {
    selected.value = await api<Ticket>('tickets/' + encodeURIComponent(number))
    creating.value = false
    history.replaceState(null, '', '/ticket?number=' + encodeURIComponent(number))
  } catch (cause) { error.value = errorText(cause) }
  finally { loading.value = false }
}

function back() {
  selected.value = undefined
  creating.value = false
  file.value = null
  reply.value = ''
  error.value = ''
  history.replaceState(null, '', '/ticket')
  void loadTickets()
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
    file.value = null
    if (fileInput.value) fileInput.value.value = ''
    success.value = 'Ticket ' + result.number + ' was created.'
    await loadTickets()
    await openTicket(result.number)
  } catch (cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}

async function sendReply() {
  if (!selected.value) return
  busy.value = true
  error.value = ''
  success.value = ''
  try {
    await api('tickets/' + encodeURIComponent(selected.value.number) + '/messages', 'POST',
      { body: reply.value.trim(), attachment: await attachment() })
    reply.value = ''
    file.value = null
    if (fileInput.value) fileInput.value.value = ''
    const number = selected.value.number
    await openTicket(number)
    success.value = 'Message sent.'
  } catch (cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}

onMounted(async () => {
  await loadTickets()
  const number = new URLSearchParams(location.search).get('number')
  if (number) await openTicket(number)
})
</script>

<template>
  <section class="ticket-center" aria-labelledby="ticket-title">
    <div class="console-page-heading"><div><p class="console-eyebrow">Support / Feedback</p><h1 id="ticket-title">Ticket centre</h1>
      <p>Report an issue, add a screenshot or document, and follow the conversation by ticket number.</p></div></div>
    <p v-if="error" class="notice notice-error mt-5" role="alert">{{ error }}</p>
    <p v-if="success" class="notice notice-success mt-5" role="status">{{ success }}</p>
    <div v-if="selected" class="ticket-detail">
      <button type="button" class="ticket-back" @click="back"><ArrowLeft :size="17" aria-hidden="true" /> All tickets</button>
      <div class="ticket-detail-head"><div><p class="console-eyebrow">{{ selected.number }}</p><h2>{{ selected.title }}</h2></div><span>{{ selected.messages.length }} message{{ selected.messages.length === 1 ? '' : 's' }}</span></div>
      <ol class="ticket-thread"><li v-for="message in selected.messages" :key="message.id" :class="{ 'ticket-message-own': message.mine }">
        <div class="ticket-message-meta"><strong>{{ message.mine ? 'You' : message.author }}</strong><time :datetime="message.created">{{ date.format(new Date(message.created + 'Z')) }}</time></div>
        <p>{{ message.body }}</p>
        <a v-if="message.attachment" class="ticket-attachment" :href="'/api/tickets/' + selected.number + '/files/' + message.attachment.id" download>
          <FileText :size="17" aria-hidden="true" />{{ message.attachment.name }} <small>({{ Math.ceil(message.attachment.size / 1024) }} KB)</small></a>
      </li></ol>
      <form class="ticket-compose" @submit.prevent="sendReply"><h3>Leave a message</h3><label for="ticket-reply" class="sr-only">Message</label>
        <textarea id="ticket-reply" v-model="reply" required maxlength="4000" rows="4" placeholder="Write a reply…"></textarea>
        <div class="ticket-form-actions"><label class="ticket-file-label"><Paperclip :size="17" aria-hidden="true" />{{ file?.name || 'Attach PNG, JPG or PDF' }}
          <input ref="fileInput" type="file" accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf" @change="chooseFile"></label>
          <span>Max 5 MB</span><button type="submit" class="ticket-primary" :disabled="busy || !reply.trim()"><Send :size="16" aria-hidden="true" />{{ busy ? 'Sending…' : 'Send message' }}</button></div>
      </form>
    </div>
    <div v-else-if="creating" class="ticket-create"><button type="button" class="ticket-back" @click="back"><ArrowLeft :size="17" aria-hidden="true" /> All tickets</button>
      <h2>New ticket</h2><form @submit.prevent="createTicket"><label>Subject<input v-model="title" required minlength="3" maxlength="120" placeholder="Briefly describe the issue"></label>
        <label>What happened?<textarea v-model="body" required minlength="3" maxlength="4000" rows="7" placeholder="Tell us what you expected and what happened instead."></textarea></label>
        <label class="ticket-file-label"><Paperclip :size="17" aria-hidden="true" />{{ file?.name || 'Attach a screenshot or PDF' }}
          <input ref="fileInput" type="file" accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf" @change="chooseFile"></label>
        <p class="ticket-help">One PNG, JPG or PDF file, up to 5 MB. You can add another file in a later message.</p>
        <button type="submit" class="ticket-primary" :disabled="busy">{{ busy ? 'Submitting…' : 'Submit ticket' }}</button></form>
    </div>
    <div v-else class="ticket-list-view"><div class="ticket-list-heading"><div><h2>{{ scope === 'all' ? 'All tickets' : 'Your tickets' }}</h2><p>{{ ticketCount }} ticket{{ ticketCount === 1 ? '' : 's' }}</p></div>
      <div class="ticket-list-controls"><button v-if="props.admin" type="button" class="ticket-scope" @click="scope = scope === 'mine' ? 'all' : 'mine'; loadTickets()">{{ scope === 'mine' ? 'View all tickets' : 'View my tickets' }}</button>
        <button type="button" class="ticket-primary" @click="creating = true"><Plus :size="16" aria-hidden="true" />New ticket</button></div></div>
      <p v-if="loading" role="status" class="console-empty">Loading tickets…</p>
      <p v-else-if="!tickets.length && !error" class="ticket-empty"><MessageSquare :size="24" aria-hidden="true" />No tickets yet. Create one to report an issue or share feedback.</p>
      <ul v-else class="ticket-list"><li v-for="ticket in tickets" :key="ticket.number"><button type="button" @click="openTicket(ticket.number)"><span class="ticket-number">{{ ticket.number }}</span>
        <span class="ticket-list-title">{{ ticket.title }}</span><span class="ticket-list-meta">{{ ticket.message_count }} messages · {{ date.format(new Date(ticket.updated + 'Z')) }}</span></button></li></ul>
    </div>
  </section>
</template>
