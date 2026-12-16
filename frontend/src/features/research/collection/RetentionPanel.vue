<script setup lang="ts">
import { workspaceFetch } from '../workspace/workspaceSession'
import { onMounted, ref } from 'vue'

const props = defineProps<{ slug: string; archived: boolean }>()
type RequestRow = { id: number; due: string; reason: string; status: string; can_approve: boolean }
const rows = ref<RequestRow[]>([])
const due = ref('')
const reason = ref('')
const decisionReason = ref('')
const busy = ref(false)
const error = ref('')
const endpoint = '/api/admin/surveys/' + encodeURIComponent(props.slug) + '/retention'

async function load() {
  const response = await workspaceFetch(endpoint)
  if (!response.ok) throw new Error('Unable to load retention requests.')
  rows.value = await response.json()
}

async function perform(task: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await task() }
  catch (err) { error.value = err instanceof Error ? err.message : 'Request failed.' }
  finally { busy.value = false }
}

async function send(method: string, path: string, payload: object) {
  const response = await workspaceFetch(path, {
    method, headers: { 'Content-Type': 'application/json', 'X-SynSport-Request': '1' }, body: JSON.stringify(payload),
  })
  const result = await response.json()
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'The retention request could not be saved.')
  await load()
}

async function submitRequest() {
  await send('POST', endpoint, { due: due.value, reason: reason.value.trim() })
  due.value = ''
  reason.value = ''
}
async function decide(id: number, decision: 'approve' | 'cancel') {
  if (!decisionReason.value.trim()) return
  await send('PATCH', endpoint + '/' + id, { decision, reason: decisionReason.value.trim() })
  decisionReason.value = ''
}
onMounted(() => perform(load))
</script>

<template>
  <section class="mt-6 border-t border-rule pt-4">
    <h3 class="text-lg font-semibold">Retention and authorised deletion</h3>
    <p class="mt-2 text-muted">Due dates use UTC. A separate administrator must approve deletion of response and pilot records. Instrument versions and audit records are retained. Backups and copies already exported require separate handling.</p>
    <p v-if="busy" role="status" class="mt-2 text-muted">Loading retention records…</p>
    <p v-if="error" role="alert" class="notice notice-error">{{ error }}</p>
    <ul v-if="rows.length" class="mt-3 divide-y divide-rule">
      <li v-for="row in rows" :key="row.id" class="py-3">
        <p>{{ row.due }} · {{ row.status }}</p><p class="text-muted">{{ row.reason }}</p>
        <form v-if="['requested', 'approved'].includes(row.status)" class="mt-2 flex flex-wrap items-end gap-2"
          @submit.prevent="perform(() => decide(row.id, 'cancel'))">
          <label>Decision reason <input v-model="decisionReason" class="field" required maxlength="4000"></label>
          <button v-if="row.can_approve" class="primary" type="button" :disabled="busy || !decisionReason.trim()" @click="perform(() => decide(row.id, 'approve'))">Approve deletion</button>
          <button class="secondary" :disabled="busy || !decisionReason.trim()">Cancel request</button>
        </form>
      </li>
    </ul>
    <form v-if="archived && !rows.some(row => ['requested', 'approved'].includes(row.status))" class="mt-4 grid max-w-lg gap-3"
      @submit.prevent="perform(submitRequest)">
      <label>Eligible for deletion on or after (UTC) <input v-model="due" class="field" type="date" required></label>
      <label>Policy basis and deletion reason <textarea v-model="reason" class="field" required maxlength="4000"></textarea></label>
      <button class="secondary justify-self-start" :disabled="busy || !reason.trim()">Request scheduled deletion</button>
    </form>
    <p v-else-if="!archived" class="mt-3 text-muted">Archive the instrument before requesting deletion.</p>
  </section>
</template>
