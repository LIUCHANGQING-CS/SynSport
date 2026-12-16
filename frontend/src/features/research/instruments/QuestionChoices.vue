<script setup lang="ts">
import { useId } from 'vue'
defineProps<{ question: { title: string; options: string[] } }>()
const answer = defineModel<number>()
const group = useId()
</script>

<template>
  <fieldset>
    <legend tabindex="-1" class="mb-5 text-2xl font-semibold" dir="auto">{{ question.title }}</legend>
    <slot />
    <label v-for="(option, index) in question.options" :key="index" class="survey-option">
      <input v-model="answer" type="radio" :name="group" :value="index"> <span dir="auto">{{ option }}</span>
    </label>
  </fieldset>
</template>
