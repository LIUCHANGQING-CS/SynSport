<script setup lang="ts">
import { computed, ref } from 'vue'
import StudyDirectory from './StudyDirectory.vue'
import { recruitmentLabels, type PublicStudy } from './studies'

const props = defineProps<{ studies: PublicStudy[]; loading: boolean; unavailable: boolean }>()
const query = ref('')
const discipline = ref('')
const status = ref(new URLSearchParams(location.search).get('status') === 'open' ? 'open' : '')
const disciplines = computed(() => [...new Set(props.studies.map(study => study.discipline))].sort())
const filtered = computed(() => props.studies.filter(study =>
  (!discipline.value || study.discipline === discipline.value) &&
  (!status.value || study.status === status.value) &&
  [study.title, study.summary, study.discipline].some(value => value.toLocaleLowerCase().includes(query.value.trim().toLocaleLowerCase()))))
</script>

<template>
  <div class="mx-auto w-[calc(100%-2rem)] max-w-6xl py-10 sm:w-[calc(100%-3rem)]">
    <h1 class="text-4xl font-semibold tracking-tight"> Research Studies </h1>
    <p class="mt-3 max-w-2xl text-lg text-muted">Find a study, check eligibility and read the participant information before deciding whether to take part.</p>
    <fieldset class="mt-7 grid gap-4 rounded-control border border-rule bg-surface p-4 sm:grid-cols-3">
      <legend class="px-2 font-semibold"> Find a study </legend>
      <label>Search <input v-model="query" type="search" class="mt-1 block min-h-11 w-full rounded-control border border-slate-500 bg-white px-3" placeholder="Title, topic or discipline"></label>
      <label>Discipline
        <select v-model="discipline" class="mt-1 block min-h-11 w-full rounded-control border border-slate-500 bg-white px-3">
          <option value=""> All disciplines </option><option v-for="item in disciplines" :key="item">{{ item }}</option>
        </select>
      </label>
      <label>Recruitment status
        <select v-model="status" class="mt-1 block min-h-11 w-full rounded-control border border-slate-500 bg-white px-3">
          <option value=""> All statuses </option><option v-for="(label, value) in recruitmentLabels" :key="value" :value="value">{{ label }}</option>
        </select>
      </label>
    </fieldset>
    <p v-if="!loading && !unavailable" class="mt-6 mb-2 text-sm text-muted" role="status">{{ filtered.length }} {{ filtered.length === 1 ? 'study' : 'studies' }}</p>
    <StudyDirectory :studies="filtered" :loading="loading" :unavailable="unavailable" :filtered="!!(query || discipline || status)" />
    <section id="before-participating" class="mt-10 max-w-2xl border-t border-rule pt-5">
      <h2 class="text-xl font-semibold"> Before you take part </h2>
      <p class="mt-2 text-muted">Participation is voluntary. Check the study’s data use, retention and withdrawal information before giving consent. You may leave before submitting a response.</p>
    </section>
  </div>
</template>
