<script setup lang="ts">
import { workspaceFetch } from '../workspace/workspaceSession'
import { computed, ref, watch } from 'vue'
import type { Question } from '../instruments/instrument'

const props = defineProps<{ slug: string; questions: Question[]; source?: string | null }>()
type CrossTab = {
  axes: { title: string; options: string[] }[]
  counts: number[][]
  complete_pairs: number
  missing_pairs: number
  not_applicable_pairs: number
}
const eligible = computed(() => props.questions.map((item, index) => ({ item, index }))
  .filter(({ item }) => ['single', 'likert', 'semantic'].includes(item.kind ?? 'single')))
const row = ref<number>()
const column = ref<number>()
const result = ref<CrossTab>()
const error = ref('')
const loading = ref(false)
watch([row, column], () => { result.value = undefined; error.value = '' })
async function calculate() {
  if (row.value == null || column.value == null || row.value === column.value || loading.value) return
  loading.value = true
  error.value = ''
  result.value = undefined
  try {
    const response = await workspaceFetch('/api/admin/surveys/' + encodeURIComponent(props.slug) + '/cross-tabulation?' +
      new URLSearchParams({ row: String(row.value), column: String(column.value), ...(props.source ? { source: props.source } : {}) }))
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Cross-tabulation was unavailable.')
    result.value = data
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Cross-tabulation was unavailable.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <details v-if="eligible.length > 1" class="my-5 border border-rule p-4">
    <summary class="font-semibold">Cross-tabulation</summary>
    <p class="my-2 text-muted">Counts use the selected source and included records with answers to both categorical items.</p>
    <form class="grid gap-3 sm:grid-cols-2" @submit.prevent="calculate">
      <label>Row question
        <select v-model.number="row" class="field" :disabled="loading">
          <option :value="undefined">Select question</option>
          <option v-for="{ item, index } in eligible" :key="index" :value="index">{{ item.title }}</option>
        </select>
      </label>
      <label>Column question
        <select v-model.number="column" class="field" :disabled="loading">
          <option :value="undefined">Select question</option>
          <option v-for="{ item, index } in eligible" :key="index" :value="index" :disabled="row === index">{{ item.title }}</option>
        </select>
      </label>
      <button class="secondary justify-self-start" :disabled="loading || row == null || column == null || row === column">{{ loading ? 'Calculating…' : 'Calculate cross-tabulation' }}</button>
    </form>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <div v-if="result" class="mt-4 overflow-x-auto">
      <table class="data-table">
        <caption class="pb-2 text-start text-sm text-muted">{{ result.complete_pairs }} complete pairs · {{ result.missing_pairs }} missing pairs · {{ result.not_applicable_pairs }} not applicable</caption>
        <thead><tr><th scope="col">{{ result.axes[0].title }} / {{ result.axes[1].title }}</th>
          <th v-for="option in result.axes[1].options" :key="option" scope="col">{{ option }}</th></tr></thead>
        <tbody><tr v-for="(option, index) in result.axes[0].options" :key="option">
          <th scope="row">{{ option }}</th><td v-for="(count, columnIndex) in result.counts[index]" :key="columnIndex">{{ count }}</td>
        </tr></tbody>
      </table>
    </div>
  </details>
</template>
