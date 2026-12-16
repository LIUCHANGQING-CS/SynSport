<script setup lang="ts">
import { workspaceFetch } from '../workspace/workspaceSession'
import { computed, ref } from 'vue'
import type { Question } from '../instruments/instrument'

const props = defineProps<{ slug: string; questions: Question[]; source?: string | null }>()
const items = computed(() => props.questions.map((q, index) => ({ index, q })).filter(({ q }) => q.kind === 'likert' && q.scale === 'ordinal'))
const selected = ref<number[]>([])
const reverse = ref<number[]>([])
const customScoring = ref<number[]>([])
const unscoredOptions = ref<Record<number, number[]>>({})
const confirmed = ref(false)
const busy = ref(false)
const error = ref('')
const result = ref<{ alpha: number | null; complete: number; missing: number; not_applicable: number;
  unscored: number; unscored_options: Record<number, number[]> }>()
const exclusions = computed(() => Object.entries(result.value?.unscored_options ?? {}).flatMap(([index, codes]) => {
  const question = props.questions[Number(index)]
  return codes.length ? [{ index, question, labels: codes.map(code => question.options[code]) }] : []
}))
async function calculate() {
  if (!confirmed.value || selected.value.length < 2 || busy.value) return
  busy.value = true
  result.value = undefined
  error.value = ''
  try {
    const response = await workspaceFetch('/api/admin/surveys/' + encodeURIComponent(props.slug) + '/reliability' +
      (props.source ? '?' + new URLSearchParams({ source: props.source }) : ''), {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-SynSport-Request': '1' },
      body: JSON.stringify({
        items: selected.value, reverse: reverse.value.filter(item => selected.value.includes(item)),
        unscored_options: Object.fromEntries(selected.value.filter(item => customScoring.value.includes(item))
          .map(item => [item, unscoredOptions.value[item] ?? []])),
        confirm_construct: true,
      }),
    })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Reliability could not be calculated.')
    result.value = data
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Reliability could not be calculated.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <details v-if="items.length >= 2" class="my-5 border border-rule p-4">
    <summary class="font-semibold">Internal consistency</summary>
    <p class="my-2 text-muted">Cronbach’s alpha uses complete cases from the selected response source. Scored levels follow option order. Common labels such as “Unable to judge” are excluded by default. Check the scoring against your analysis plan.</p>
    <form class="grid gap-3" @submit.prevent="calculate" @change="result = undefined">
      <fieldset :disabled="busy" class="divide-y divide-rule">
        <legend class="font-semibold">Select Likert items</legend>
        <div v-for="{ index, q } in items" :key="index" class="py-2">
          <div class="flex flex-wrap gap-3">
            <label class="flex items-start gap-2"><input v-model="selected" type="checkbox" :value="index"> {{ q.title }}</label>
            <label v-if="selected.includes(index)" class="flex items-start gap-2"><input v-model="reverse" type="checkbox" :value="index"> Reverse score</label>
          </div>
          <details v-if="selected.includes(index)" class="mt-2 ps-6">
            <summary class="cursor-pointer">Option scoring</summary>
            <label class="my-2 flex items-start gap-2"><input v-model="customScoring" type="checkbox" :value="index"> Choose unscored options manually</label>
            <fieldset v-if="customScoring.includes(index)" class="grid gap-2">
              <legend class="text-sm text-muted">Select every option that should be excluded. Leave all unchecked to score every option.</legend>
              <label v-for="(option, code) in q.options" :key="code" class="flex items-start gap-2">
                <input type="checkbox" :checked="unscoredOptions[index]?.includes(code)"
                  @change="unscoredOptions[index] = ($event.target as HTMLInputElement).checked
                    ? [...(unscoredOptions[index] ?? []), code] : (unscoredOptions[index] ?? []).filter(value => value !== code)">
                {{ option }}
              </label>
            </fieldset>
          </details>
        </div>
      </fieldset>
      <label class="flex gap-2"><input v-model="confirmed" type="checkbox" :disabled="busy"> These items measure the same construct and their response levels are comparable.</label>
      <button class="secondary justify-self-start" :disabled="busy || !confirmed || selected.length < 2">{{ busy ? 'Calculating…' : 'Calculate Cronbach’s alpha' }}</button>
    </form>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <div v-if="result" class="notice" role="status">
      <p>{{ result.alpha === null ? 'Coefficient undefined for these scores.' : 'Cronbach’s alpha: ' + result.alpha.toFixed(3) }}</p>
      <p>{{ result.complete }} complete cases · {{ result.missing }} missing · {{ result.unscored }} unscored · {{ result.not_applicable }} not applicable.</p>
      <ul v-if="exclusions.length" class="mt-2 list-disc ps-5">
        <li v-for="item in exclusions" :key="item.index">{{ item.question.title }} — unscored: {{ item.labels.join(', ') }}</li>
      </ul>
    </div>
  </details>
</template>
