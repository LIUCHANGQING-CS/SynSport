<script setup lang="ts">
import { computed } from 'vue'
import { statusLabel, type WorkspaceData, type WorkspaceView } from './workspace'

const props = defineProps<{ data: WorkspaceData }>()
const emit = defineEmits<{ navigate: [view: WorkspaceView]; project: [id: number]; createProject: [] }>()
const metrics = computed(() => [
  ['Active projects', props.data.projects.filter(project => {
    if (project.archived_at) return false
    const instruments = props.data.instruments.filter(item => item.project_id === project.id)
    return !instruments.length || instruments.some(item => !['closed', 'revoked', 'archived'].includes(item.status))
  }).length],
  ['Published versions', props.data.instruments.filter(item => item.published).length],
  ['Collected responses', props.data.instruments.reduce((count, item) => count + item.responses, 0)],
  ['Draft instruments', props.data.instruments.filter(item => item.status === 'draft').length],
])
const priority = ['open', 'paused', 'ready', 'draft', 'closed', 'revoked', 'archived']
function projectStatus(id: number) {
  const instruments = props.data.instruments.filter(item => item.project_id === id)
  return priority.find(status => instruments.some(item => item.status === status)) ?? 'draft'
}
function responseCount(id: number) {
  return props.data.instruments.filter(item => item.project_id === id).reduce((count, item) => count + item.responses, 0)
}
</script>

<template>
  <section aria-labelledby="overview-title">
    <h1 id="overview-title" class="text-3xl font-semibold tracking-tight">Research overview</h1>
    <p class="mt-2 text-muted">Manage projects, instruments and research data.</p>
    <div class="mt-4 flex flex-wrap gap-2">
      <button class="primary" @click="emit('createProject')">New research project</button>
      <button v-if="data.projects.length" class="secondary" @click="emit('navigate', 'builder')">Create instrument</button>
    </div>
    <dl class="my-6 grid grid-cols-2 gap-4 border-y border-rule py-5 sm:grid-cols-4">
      <div v-for="[label, value] in metrics" :key="label"><dt class="text-sm text-muted">{{ label }}</dt><dd class="mt-1 text-2xl font-semibold tabular-nums">{{ value }}</dd></div>
    </dl>
    <div class="grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <section class="border-b border-rule pb-5">
        <div class="flex items-center justify-between gap-2"><h2 class="text-xl font-semibold">Research projects</h2><button class="text-link min-h-11" @click="emit('navigate', 'projects')">View all</button></div>
        <p v-if="!data.projects.length" class="mt-3 text-muted">Create your first research project to organise instruments and define a target sample.</p>
        <ul v-else class="divide-y divide-rule">
          <li v-for="project in data.projects.slice(0, 5)" :key="project.id" class="py-3">
            <button class="text-link text-start font-semibold" @click="emit('project', project.id)">{{ project.title }}</button>
            <p class="mt-1 text-sm text-muted">{{ statusLabel[projectStatus(project.id)] }} · {{ responseCount(project.id) }} collected<span v-if="project.target"> / {{ project.target }} target</span></p>
            <progress v-if="project.target" :max="project.target" :value="Math.min(responseCount(project.id), project.target)"
              class="mt-2 h-2 w-full accent-brand" :aria-label="project.title + ' target sample progress'"></progress>
          </li>
        </ul>
      </section>
      <section class="border-b border-rule pb-5">
        <h2 class="text-xl font-semibold">Responses in the last 7 days</h2>
        <p class="mt-1 text-sm text-muted">Submission dates in UTC</p>
        <img :src="data.daily_chart" class="mt-3 w-full" alt="Submissions for the last seven days. Daily counts are listed below.">
        <details class="mt-2">
          <summary class="text-link">Show daily counts</summary>
          <ul class="mt-2 space-y-1 text-sm">
            <li v-for="day in data.daily" :key="day.day">{{ day.day }} · {{ day.responses }}</li>
          </ul>
        </details>
      </section>
      <section class="border-b border-rule pb-5 xl:col-span-2">
        <h2 class="text-xl font-semibold">Recent research activity</h2>
        <p v-if="!data.activity.length" class="mt-2 text-muted">Your research actions will appear here.</p>
        <ul v-else class="mt-2 divide-y divide-rule">
          <li v-for="event in data.activity" :key="event.id" class="flex flex-wrap justify-between gap-2 py-2">
            <span><span class="capitalize">{{ event.event.replaceAll('_', ' ') }}</span> · {{ event.target }}</span>
            <span class="text-sm text-muted">{{ event.created }} UTC</span>
          </li>
        </ul>
      </section>
    </div>
  </section>
</template>
