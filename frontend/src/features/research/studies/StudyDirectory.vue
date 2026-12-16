<script setup lang="ts">
import { recruitmentLabels, type PublicStudy } from './studies'

defineProps<{ studies: PublicStudy[]; loading: boolean; unavailable: boolean; filtered?: boolean }>()
</script>

<template>
  <p v-if="loading" class="border-y border-rule py-5 text-muted" role="status">Loading research studies…</p>
  <p v-else-if="unavailable" class="border-y border-rule py-5 text-muted" role="alert">Unable to load studies. Refresh the page to try again.</p>
  <p v-else-if="!studies.length" class="border-y border-rule py-5 text-muted">
    {{ filtered ? "No studies match these filters." : "No research studies are listed here yet." }}
  </p>
  <ul v-else class="divide-y divide-rule border-y border-rule">
    <li v-for="study in studies" :key="study.id" class="py-4">
      <p class="mb-1 text-sm text-muted">{{ study.discipline }} · {{ recruitmentLabels[study.status] }}</p>
      <a class="font-semibold text-brand underline-offset-4 hover:underline" :href="'/studies/' + study.id" dir="auto">{{ study.title }}</a>
      <p class="mt-1 line-clamp-2 text-muted" dir="auto">{{ study.summary }}</p>
    </li>
  </ul>
</template>
