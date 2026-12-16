<script setup lang="ts">
import { workspaceFetch } from '../workspace/workspaceSession'
import { computed, ref, watch } from 'vue'
import type { ParticipationPolicy } from '../instruments/experience'
import PaperEntry, { type PaperRecord } from './PaperEntry.vue'
import { present, type Question, type ResponseValue } from '../instruments/instrument'
import { statusLabel, type InstrumentSummary, type InstrumentType, type QuizScore } from '../workspace/workspace'

type RecordSummary = { participant_id: string | null; anonymous_label?: string | null; created: string; disposition: string; reason: string | null; answers: ResponseValue[]; source?: string | null; paper_reference?: string | null; has_identity?: boolean; timed_out?: number[]; score?: QuizScore }
const props = defineProps<{
  type: InstrumentType; participation?: ParticipationPolicy; instruments: InstrumentSummary[]; selected: string; records: RecordSummary[]; questions: Question[]; paperSaved: number; offset: number; more: boolean; busy: boolean
}>()
const emit = defineEmits<{
  paper: [records: PaperRecord[]]; select: [slug: string, offset: number]; disposition: [participant: string, action: 'exclude' | 'include', reason: string]
}>()
const selectedParticipant = ref('')
const reason = ref('')
const reviewed = computed(() => props.records.find(record => record.participant_id === selectedParticipant.value))
const identity = ref<{ label: string; value: string }[]>()
type IdentityResult = { name: string; student_id: string } | { fields: { label: string; value: string }[] }
const identityError = ref('')
const identityBusy = ref(false)
watch([selectedParticipant, () => props.selected], () => { identity.value = undefined; identityError.value = '' })
async function revealIdentity() {
  const slug = props.selected
  const participant = selectedParticipant.value
  if (!participant || identityBusy.value) return
  if (identity.value) { identity.value = undefined; return }
  identityError.value = ''
  identityBusy.value = true
  try {
    const response = await workspaceFetch('/api/admin/surveys/' + encodeURIComponent(slug) + '/participants/' + encodeURIComponent(participant) + '/identity')
    if (!response.ok) throw new Error()
    const data: IdentityResult = await response.json()
    if (slug === props.selected && participant === selectedParticipant.value) identity.value = 'fields' in data ? data.fields : [
      { label: 'Name', value: data.name }, { label: 'Student ID', value: data.student_id },
    ]
  } catch {
    if (participant === selectedParticipant.value) identityError.value = 'Identity could not be loaded.'
  } finally {
    identityBusy.value = false
  }
}
</script>

<template>
  <section>
    <h1 class="text-3xl font-semibold">{{ type === 'quiz' ? 'Quiz attempts' : 'Data collection' }}</h1>
    <p class="mt-2 text-muted">Review submitted records and document exclusion decisions. Original responses remain in the research record.</p>
    <p v-if="!instruments.length" class="directory-state mt-5">There are no instruments in this workspace.</p>
    <label v-else class="mt-5 block max-w-lg">Instrument
      <select :value="selected" class="field" :disabled="busy" @change="selectedParticipant = ''; emit('select', ($event.target as HTMLSelectElement).value, 0)">
        <option value="">Select an instrument</option>
        <option v-for="item in instruments" :key="item.slug" :value="item.slug">{{ item.title }} · {{ statusLabel[item.status] }}</option>
      </select>
    </label>
    <template v-if="selected">
      <PaperEntry v-if="questions.length && instruments.some(item => item.slug === selected && item.published && ['open', 'paused', 'closed'].includes(item.status))"
        :questions="questions" :participation="participation" :instrument="selected" :busy="busy" :saved="paperSaved" @save="emit('paper', $event)" />
      <p v-if="!records.length && !busy" class="directory-state mt-5">No responses on this page.</p>
      <div v-else class="mt-5 overflow-x-auto">
        <table class="data-table">
          <caption class="sr-only">Submitted records</caption>
          <thead><tr><th scope="col">Participant ID</th><th scope="col">Recorded (UTC)</th><th scope="col">Source</th><th scope="col">Analysis status</th><th v-if="type === 'quiz'" scope="col">Score</th><th scope="col">Review</th></tr></thead>
          <tbody>
            <tr v-for="(record, index) in records" :key="record.participant_id ?? index">
              <th scope="row" class="break-all font-normal">{{ record.anonymous_label ?? record.participant_id ?? 'Unavailable' }}</th>
              <td>{{ record.created }}</td><td>{{ record.source ?? "Legacy" }}<p v-if="record.paper_reference" class="text-sm text-muted">{{ record.paper_reference }}</p></td>
              <td>{{ record.disposition === 'withdrawn' ? 'Withdrawn' : record.disposition === 'exclude' ? 'Excluded' : 'Included' }}<p v-if="record.reason" class="mt-1 text-sm text-muted">{{ record.reason }}</p></td>
              <td v-if="type === 'quiz'">{{ record.score ? record.score.earned + ' / ' + record.score.possible : '—' }}</td>
              <td><button v-if="record.participant_id" class="text-link" :disabled="busy"
                @click="selectedParticipant = record.participant_id; reason = ''">Review</button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="offset || more" class="mt-4 flex gap-2">
        <button class="secondary" :disabled="busy || !offset" @click="selectedParticipant = ''; emit('select', selected, offset - 50)">Previous page</button>
        <button class="secondary" :disabled="busy || !more" @click="selectedParticipant = ''; emit('select', selected, offset + 50)">Next page</button>
      </div>
      <form v-if="reviewed" class="mt-5 grid max-w-lg gap-3 border border-rule bg-white p-4"
        @submit.prevent="emit('disposition', selectedParticipant, reviewed.disposition === 'exclude' ? 'include' : 'exclude', reason.trim())">
        <h2 class="font-semibold">Review response</h2>
        <div v-if="reviewed.has_identity">
          <button type="button" class="secondary" :disabled="identityBusy" @click="revealIdentity">{{ identity ? 'Hide identity' : 'Show recorded identity' }}</button>
          <dl v-if="identity" class="definition-list">
            <div v-for="field in identity" :key="field.label"><dt dir="auto">{{ field.label }}</dt><dd dir="auto" class="break-words">{{ field.value }}</dd></div>
          </dl>
          <p v-if="identityError" role="alert" class="text-red-800">{{ identityError }}</p>
        </div>
        <dl class="divide-y divide-rule">
          <div v-for="(question, index) in questions" :key="index" class="py-2">
            <dt class="font-medium">{{ question.title }}</dt>
            <dd class="text-muted">{{ reviewed.timed_out?.includes(index) ? 'Time expired · No answer recorded' : present(question, reviewed.answers[index]) }}</dd>
          </div>
        </dl>
        <label v-if="reviewed.disposition !== 'withdrawn'">Reason <textarea v-model="reason" class="field" required maxlength="4000"></textarea></label>
        <button v-if="reviewed.disposition !== 'withdrawn'" class="primary justify-self-start" :disabled="busy || !reason.trim()">{{ reviewed.disposition === 'exclude' ? 'Include in analysis' : 'Exclude from analysis' }}</button>
      </form>
    </template>
  </section>
</template>
