<script setup lang="ts">
import { ref, watch } from 'vue'
import { api, errorText } from './sportsApi'

type Chat = { activity_id: number; title: string; starts_at: string; status: 'published' | 'cancelled'; unread: number }
type Message = { id: number; body: string; created: string; sender_code: string; sender_name: string | null; mine: boolean }
type Thread = { activity_id: number; title: string; status: 'published' | 'cancelled'; messages: Message[] }
const chats = ref<Chat[]>([])
const thread = ref<Thread | null>(null)
const body = ref('')
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const requested = Number(new URLSearchParams(location.search).get('session'))
const campusDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })
function date(value: string) { return campusDate.format(new Date(value.endsWith('Z') || value.includes('+') ? value : value.replace(' ', 'T') + 'Z')) }
async function load() {
  loading.value = true
  error.value = ''
  try {
    chats.value = (await api<{ chats: Chat[] }>('sports/group-chats')).chats
    if (Number.isSafeInteger(requested) && requested > 0 && chats.value.some(chat => chat.activity_id === requested)) await open(requested)
  } catch (cause) { error.value = errorText(cause) }
  finally { loading.value = false }
}
async function open(id: number) {
  error.value = ''
  try {
    thread.value = await api<Thread>('sports/group-chats/' + id)
    await api('sports/group-chats/' + id + '/read', 'POST')
    const chat = chats.value.find(item => item.activity_id === id)
    if (chat) chat.unread = 0
    history.replaceState(null, '', '/messages?view=groups&session=' + id)
  } catch (cause) { error.value = errorText(cause) }
}
async function send() {
  if (!thread.value || !body.value.trim()) return
  busy.value = true
  error.value = ''
  try {
    const id = thread.value.activity_id
    await api('sports/group-chats/' + id, 'POST', { body: body.value.trim() })
    body.value = ''
    await open(id)
  } catch (cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}
watch(() => location.search, () => { void load() }, { immediate: true })
</script>

<template>
  <section class="community-page" :aria-busy="loading || busy">
    <header class="console-page-heading"><div><p class="console-eyebrow">Messages</p><h1>Session group chats</h1><p>Conversations for sessions you organise or have confirmed joining.</p></div></header>
    <p v-if="error" class="community-alert" role="alert">{{ error }} <button type="button" @click="load">Retry</button></p>
    <p v-if="loading" role="status" class="community-empty">Loading chats…</p>
    <p v-else-if="!chats.length && !error" class="community-empty">No session group chats yet. Join or organize a sports session to participate in its group conversation. <a href="/sports?view=discover">Discover sessions</a></p>
    <div v-else class="group-chat-layout">
      <ul class="group-chat-list">
        <li v-for="chat in chats" :key="chat.activity_id"><button type="button" :aria-current="thread?.activity_id === chat.activity_id ? 'page' : undefined" @click="open(chat.activity_id)"><strong>{{ chat.title }}</strong><small>{{ date(chat.starts_at) }} · {{ chat.status }}</small><span v-if="chat.unread" class="console-unread-badge" :aria-label="chat.unread + ' unread messages'">{{ chat.unread > 99 ? '99+' : chat.unread }}</span></button></li>
      </ul>
      <div class="group-chat-thread">
        <p v-if="!thread" class="community-empty">Choose a session conversation.</p>
        <template v-else>
          <h2>{{ thread.title }}</h2>
          <p v-if="thread.status === 'cancelled'" role="status">This session was cancelled. The chat is read only.</p>
          <ol class="group-chat-messages"><li v-for="message in thread.messages" :key="message.id" :class="{ mine: message.mine }"><strong>{{ message.mine ? 'You' : message.sender_name || message.sender_code }}</strong><p>{{ message.body }}</p><small>{{ date(message.created) }}</small></li></ol>
          <form v-if="thread.status === 'published'" @submit.prevent="send"><label for="group-message">Message the session</label><textarea id="group-message" v-model="body" maxlength="2000" required></textarea><button type="submit" class="primary" :disabled="busy || !body.trim()">Send</button></form>
        </template>
      </div>
    </div>
  </section>
</template>

<style scoped>
.group-chat-layout{display:grid;grid-template-columns:minmax(12rem,17rem) minmax(0,1fr);gap:1.25rem;margin-top:1.25rem}.group-chat-list{list-style:none;padding:0;margin:0;border:1px solid #c9d2ca}.group-chat-list li+li{border-top:1px solid #c9d2ca}.group-chat-list button{position:relative;display:block;width:100%;padding:.85rem;text-align:left}.group-chat-list button:hover,.group-chat-list button[aria-current=page]{background:#edf5f1}.group-chat-list strong,.group-chat-list small{display:block;padding-right:2rem}.group-chat-list small{margin-top:.2rem;color:#52615a}.group-chat-list .console-unread-badge{top:.8rem;right:.6rem}.group-chat-thread{min-width:0;border:1px solid #c9d2ca;padding:1.25rem}.group-chat-thread h2{font-size:1.25rem;font-weight:700}.group-chat-messages{list-style:none;max-height:28rem;overflow:auto;padding:0}.group-chat-messages li{max-width:85%;margin:.6rem 0;padding:.7rem;background:#edf2ee}.group-chat-messages li.mine{margin-left:auto;background:#dff0e8}.group-chat-messages p{white-space:pre-wrap;margin:.25rem 0}.group-chat-messages small{color:#52615a}.group-chat-thread form{display:grid;gap:.5rem}.group-chat-thread textarea{width:100%;min-height:5rem;border:1px solid #a9b4ae;padding:.6rem;background:white}.group-chat-thread form button{justify-self:end}@media(max-width:700px){.group-chat-layout{grid-template-columns:1fr}}
</style>
