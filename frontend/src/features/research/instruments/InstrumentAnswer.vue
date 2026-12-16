<script setup lang="ts">
import { computed } from 'vue'
import QuestionChoices from './QuestionChoices.vue'
import { type Question, type ResponseValue } from './instrument'

defineProps<{ question: Question }>()
const value = defineModel<ResponseValue | undefined>()
const codes = computed(() => Array.isArray(value.value) ? value.value : [])
const matrix = computed(() => value.value && typeof value.value === 'object' && !Array.isArray(value.value) ? value.value : {})
const single = computed({
  get: () => typeof value.value === 'number' ? value.value : undefined,
  set: v => { value.value = v ?? null },
})
function select(code: number) {
  value.value = codes.value.includes(code) ? codes.value.filter(item => item !== code) : [...codes.value, code]
}
function updateNumber(event: Event) {
  const input = event.target as HTMLInputElement
  value.value = input.value === '' ? null : input.valueAsNumber
}
function setCell(row: number, selection: string) {
  const next = { ...matrix.value }
  if (selection === '') delete next[String(row)]
  else next[String(row)] = Number(selection)
  value.value = next
}
</script>

<template>
  <QuestionChoices v-if="!question.kind || ['single', 'likert', 'semantic'].includes(question.kind)" v-model="single" :question="question"><slot /></QuestionChoices>
  <fieldset v-else>
    <legend tabindex="-1" dir="auto" class="mb-3 text-xl font-semibold">{{ question.title }}</legend>
    <slot />
    <template v-if="question.kind === 'multiple'">
      <label v-for="(option, code) in question.options" :key="code" class="survey-option">
        <input type="checkbox" :checked="codes.includes(code)" @change="select(code)"><span dir="auto">{{ option }}</span>
      </label>
    </template>
    <template v-else-if="question.kind === 'ranking'">
      <p class="mb-2 text-muted">Select the options in preference order. Select again to remove an option.</p>
      <button v-for="(option, code) in question.options" :key="code" type="button"
        class="secondary me-2 mb-2" :aria-pressed="codes.includes(code)" @click="select(code)">
        <span v-if="codes.includes(code)" class="me-2 font-bold">{{ codes.indexOf(code) + 1 }}.</span>{{ option }}
      </button>
    </template>
    <template v-else-if="question.kind === 'matrix'">
      <label v-for="(row, index) in question.rows" :key="index" class="mb-3 block">
        <span dir="auto">{{ row }}</span>
        <select class="field" :value="matrix[String(index)] ?? ''" @change="setCell(index, ($event.target as HTMLSelectElement).value)">
          <option value="">Select a response</option>
          <option v-for="(option, code) in question.options" :key="code" :value="code">{{ option }}</option>
        </select>
      </label>
    </template>
    <textarea v-else-if="question.kind === 'text'" class="field" dir="auto" :aria-label="question.title"
      maxlength="4000" :value="typeof value === 'string' ? value : ''" @input="value = ($event.target as HTMLTextAreaElement).value" />
    <div v-else-if="question.kind === 'number' || question.kind === 'slider'">
      <input v-if="question.kind === 'slider'" type="range" class="w-full accent-brand" :aria-label="question.title"
        :min="question.minimum ?? 0" :max="question.maximum ?? 100" :value="typeof value === 'number' ? value : question.minimum ?? 0"
        @input="updateNumber" @change="updateNumber">
      <input type="number" class="field" :aria-label="question.title" :min="question.minimum ?? undefined" :max="question.maximum ?? undefined"
        :step="question.kind === 'slider' ? 1 : 'any'" :value="typeof value === 'number' ? value : ''" @input="updateNumber">
    </div>
  </fieldset>
  <button v-if="question.required === false && value != null" type="button" class="text-link mt-2" @click="value = null">Clear answer</button>
</template>
