<script setup lang="ts">
import { useId } from 'vue'
import type { Question } from '../instruments/instrument'

const answerGroup = useId()
const question = defineModel<Question>({ required: true })
function enable(event: Event) {
  question.value = { ...question.value, grading: (event.target as HTMLInputElement).checked ? { points: 1, answers: [] } : null }
}
function setCorrect(code: number, checked: boolean) {
  const grading = question.value.grading
  if (!grading) return
  grading.answers = question.value.kind === 'multiple'
    ? checked ? [...grading.answers, code] : grading.answers.filter(item => item !== code)
    : [code]
}
</script>

<template>
  <fieldset class="mt-2 grid gap-3 rounded-control border border-rule bg-surface p-3">
    <legend class="px-2 font-semibold">Quiz scoring</legend>
    <template v-if="(!question.kind || ['single', 'multiple'].includes(question.kind)) && !question.show_if">
      <label class="flex items-center gap-2"><input type="checkbox" :checked="!!question.grading" @change="enable"> Grade this question</label>
      <template v-if="question.grading">
        <label class="max-w-32">Points <input v-model.number="question.grading.points" class="field" type="number" min="1" max="100" required></label>
        <fieldset class="grid gap-2">
          <legend class="mb-1 font-medium">{{ question.kind === 'multiple' ? 'Correct options' : 'Correct option' }}</legend>
          <label v-for="(option, index) in question.options" :key="index" class="flex items-center gap-2">
            <input :type="question.kind === 'multiple' ? 'checkbox' : 'radio'" :name="answerGroup"
              :checked="question.grading.answers.includes(index)"
              @change="setCorrect(index, ($event.target as HTMLInputElement).checked)">
            <span dir="auto">{{ option || 'Option ' + (index + 1) }}</span>
          </label>
        </fieldset>
        <p class="text-sm text-muted">Award the full points when the answer matches the selected key. Multiple-choice keys require an exact match.</p>
      </template>
    </template>
    <p v-else class="text-sm text-muted">Automatic scoring is available for single- and multiple-choice questions shown to every participant.</p>
  </fieldset>
</template>
