<script setup lang="ts">
import { computed } from 'vue'
import type { Experience } from '../instruments/experience'

const props = defineProps<{ config: Experience; step: number; total: number; label: string }>()
const completed = computed(() => Math.max(0, props.step - 1))
const estimate = computed(() => Math.max(1, Math.ceil(props.config.estimated_minutes * (props.total - completed.value) / props.total)))
const atInterval = (interval: number) => completed.value > 0 && interval > 0 && completed.value % interval === 0
</script>

<template>
  <div class="mb-5">
    <div class="flex flex-wrap justify-between gap-2">
      <p class="muted">{{ label }} {{ step }} / {{ total }}</p>
      <p v-if="config.estimated_minutes" class="muted">About {{ estimate }} min remaining</p>
    </div>
    <div v-if="config.progress" class="experience-track mt-3" role="progressbar"
      aria-label="Questionnaire progress" :aria-valuenow="step" :aria-valuemax="total" :aria-valuemin="0">
      <span :class="{ 'experience-motion': config.animate_progress }" :style="{ width: (step / total * 100) + '%' }"></span>
    </div>
    <div v-if="(config.feedback && atInterval(config.feedback_every)) || atInterval(config.break_every)"
      class="experience-note mt-3 text-sm" role="status">
      <p v-if="config.assistant" class="font-semibold">Study guide</p>
      <p v-if="config.feedback && atInterval(config.feedback_every)">{{ config.feedback }}</p>
      <p v-if="atInterval(config.break_every)">You may pause for a short break and resume in this tab.</p>
    </div>
  </div>
</template>
