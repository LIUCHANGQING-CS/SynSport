<script setup lang="ts">
import InstrumentAnswer from './InstrumentAnswer.vue'
import QuestionMaterials from './QuestionMaterials.vue'
import type { Question, ResponseValue } from './instrument'
import { useQuestionBackground } from './questionBackground'

const props = defineProps<{ question: Question; base: string; pending?: Map<string, File>; answerLocked?: boolean }>()
const answer = defineModel<ResponseValue>()
const { style, image } = useQuestionBackground(() => props.question.background, () => props.base, id => props.pending?.get(id))
</script>

<template>
  <section class="panel experience-card" :class="{ 'question-photo': !!image, 'question-background-override': !!style }" :style="style" tabindex="-1">
    <div :class="{ 'question-photo-content': !!image }">
      <slot name="progress" />
      <QuestionMaterials v-if="question.canvas_layout === 'compact'" :question="question" :base="base" :pending="pending" />
      <div :inert="answerLocked">
        <InstrumentAnswer v-model="answer" :question="question">
          <QuestionMaterials v-if="question.canvas_layout !== 'compact'" :question="question" :base="base" :pending="pending" />
        </InstrumentAnswer>
      </div>
      <slot />
    </div>
  </section>
</template>
