<script setup lang="ts">
defineProps<{ slug: string; parent?: string | null; status: string; digest?: string | null }>()
</script>

<template>
  <dl class="definition-list mb-4">
    <div><dt>Questionnaire link name</dt><dd>{{ slug }}</dd></div>
    <div><dt>Collection status</dt><dd class="capitalize">{{ status }}</dd></div>
    <div v-if="parent"><dt>Revision of</dt><dd>{{ parent }}</dd></div>
    <div v-if="digest"><dt>Instrument and consent digest</dt><dd class="break-all font-mono text-sm">{{ digest }}</dd></div>
  </dl>
</template>
