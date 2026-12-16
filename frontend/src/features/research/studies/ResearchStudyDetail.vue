<script setup lang="ts">
import { recruitmentLabels, type PublicStudyDetail } from './studies'

defineProps<{ study?: PublicStudyDetail; loading: boolean; error: string }>()
const fields = {
  investigator: 'Researcher', institution: 'Institution', contact: 'Study contact', eligibility: 'Who can take part',
  procedures: 'What participation involves', risks: 'Risks', benefits: 'Benefits', compensation: 'Compensation',
  data_use: 'Data use', retention: 'Data retention', withdrawal: 'Withdrawal', dissemination: 'Data sharing',
  ethics_status: 'Ethics review status', ethics_details: 'Ethics review details',
}
</script>

<template>
  <div class="mx-auto w-[calc(100%-2rem)] max-w-4xl py-10">
    <a class="text-brand underline underline-offset-4" href="/studies"> Back to Research Studies </a>
    <p v-if="loading" class="mt-5 text-muted" role="status">Loading study information…</p>
    <p v-else-if="error" class="mt-5 border-s-4 border-red-800 bg-red-50 p-4 text-red-950" role="alert">{{ error }}</p>
    <template v-else-if="study">
      <p class="mt-6 text-sm font-medium text-muted">{{ study.discipline }} · {{ recruitmentLabels[study.status] }}</p>
      <h1 class="mt-2 text-4xl font-semibold tracking-tight">{{ study.title }}</h1>
      <h2 class="mt-6 font-semibold"> Research purpose </h2>
      <p class="mt-2 whitespace-pre-line text-muted">{{ study.summary }}</p>
      <h2 class="mt-8 text-2xl font-semibold"> Participant information and questionnaires </h2>
      <p class="mt-2 text-muted">Opening a questionnaire lets you review the consent statement and decide whether to participate.</p>
      <article v-for="entry in study.questionnaires" :key="entry.slug" class="mt-5 rounded-control border border-rule p-5">
        <h3 class="text-lg font-semibold">{{ entry.title }}</h3>
        <p class="mt-1 text-sm text-muted">{{ recruitmentLabels[entry.status] }}</p>
        <p v-if="entry.description !== study.summary" class="mt-3 whitespace-pre-line text-muted">{{ entry.description }}</p>
        <dl class="mt-4 divide-y divide-rule border-t border-rule">
          <template v-for="(label, key) in fields" :key="key">
            <div v-if="entry.participant_information[key]" class="grid gap-1 py-2 sm:grid-cols-[11rem_1fr]">
              <dt class="font-semibold">{{ label }}</dt>
              <dd class="whitespace-pre-line text-muted">{{ key === 'ethics_status' ? entry.participant_information[key]?.replaceAll('_', ' ') : entry.participant_information[key] }}</dd>
            </div>
          </template>
        </dl>
        <a v-if="entry.status === 'open'" class="mt-4 inline-flex min-h-11 items-center rounded-control bg-brand px-4 font-semibold text-white hover:bg-brand-hover"
          :href="'/?survey=' + encodeURIComponent(entry.slug)"> Review consent and open questionnaire </a>
      </article>
    </template>
  </div>
</template>
