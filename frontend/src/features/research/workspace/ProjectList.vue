<script setup lang="ts">
defineProps<{ projects: { id: number; title: string }[] }>()
</script>

<template>
  <ul v-if="projects.length" class="directory-list my-4">
    <li v-for="project in projects" :key="project.id">{{ project.title }}</li>
  </ul>
  <p v-else class="directory-state mt-4">No research projects are available to this account.</p>
</template>
