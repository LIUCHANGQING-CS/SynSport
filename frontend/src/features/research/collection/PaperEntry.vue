<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ParticipationFields from './ParticipationFields.vue'
import { identityPayload, type ParticipationPolicy } from '../instruments/experience'
import InstrumentAnswer from '../instruments/InstrumentAnswer.vue'
import { applicable, type Question, type ResponseValue } from '../instruments/instrument'

export type PaperRecord = { reference: string; consent: true; answers: ResponseValue[]; identity?: { fields: Record<string, string> } }
const props = defineProps<{ questions: Question[]; busy: boolean; instrument: string; saved: number; participation?: ParticipationPolicy }>()
const emit = defineEmits<{ save: [records: PaperRecord[]] }>()
const reference = ref('')
const answers = ref<(ResponseValue | undefined)[]>([])
const certified = ref(false)
const error = ref('')
const identified = ref(false)
const identity = ref<Record<string, string>>({})
const policy = computed<ParticipationPolicy>(() => props.participation ?? { mode: 'anonymous', fields: [] })
function reset() {
  reference.value = ''
  answers.value = []
  certified.value = false
  identified.value = false
  identity.value = {}
  error.value = ''
}
watch(() => [props.instrument, props.saved], reset)
function save() {
  if (!certified.value) return
  emit('save', [{ ...identityPayload(policy.value, identified.value, identity.value), reference: reference.value.trim(), consent: true,
    answers: props.questions.map((_, index) => applicable(props.questions[index], props.questions, answers.value) ? answers.value[index] ?? null : null) }])
}
async function importRecords(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || !certified.value) return
  error.value = ''
  try {
    if (file.size > 2_000_000) throw new Error()
    const records: unknown = JSON.parse(await file.text())
    if (!Array.isArray(records) || !records.length || records.length > 100 ||
        records.some(record => !record || typeof record.reference !== 'string' || record.consent !== true || !Array.isArray(record.answers))) throw new Error()
    emit('save', records as PaperRecord[])
  } catch {
    error.value = 'Choose a JSON list with 1–100 records. Each record needs a reference, consent set to true, and an answers array.'
  }
}
</script>

<template>
  <details class="my-5 rounded-control border border-rule bg-white p-4">
    <summary class="font-semibold">Transcribe paper responses</summary>
    <p class="mt-2 text-muted">Transcribe only responses collected with documented consent for this instrument version. Use a study-specific paper reference with no names or student IDs. Leave blank answers missing.</p>
    <form class="mt-4 grid gap-4" @submit.prevent="save">
      <label>Paper reference <input v-model="reference" class="field max-w-sm" required maxlength="100" pattern="[A-Za-z0-9][A-Za-z0-9._\-]*"></label>
      <ParticipationFields v-model="identity" v-model:identified="identified" :policy="policy" paper />
      <template v-for="(question, index) in questions" :key="index">
        <InstrumentAnswer v-if="applicable(question, questions, answers)" v-model="answers[index]" :question="{ ...question, required: false }" />
      </template>
      <label class="flex gap-2"><input v-model="certified" type="checkbox"> I checked consent and confirmed that the paper form matches this published version.</label>
      <button type="submit" :disabled="busy || !certified" class="primary justify-self-start">Save paper response</button>
      <label class="border-t border-rule pt-3">Import paper responses (JSON)
        <input type="file" class="field" accept=".json,application/json" :disabled="busy || !certified" @change="importRecords">
      </label>
      <p class="text-sm text-muted">Each row uses <code dir="ltr">{"reference":"P001","consent":true,"answers":[0,null]}</code>. Choice codes start at zero. Use the exact question order and codes from the research record. <span v-if="policy.mode !== 'anonymous'">For an identified batch, include <code>identity.fields</code> keyed by the configured field IDs. Use individual transcription if you do not have those IDs.</span></p>
      <p v-if="error" role="alert" class="text-red-800">{{ error }}</p>
    </form>
  </details>
</template>
