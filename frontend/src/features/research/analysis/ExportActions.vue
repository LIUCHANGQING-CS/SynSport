<script setup lang="ts">
defineProps<{ busy?: boolean; extended?: boolean; quiz?: boolean }>()
defineEmits<{ summary: []; protocol: []; artifact: [file: string] }>()
</script>

<template>
  <div class="flex flex-wrap gap-2">
    <button v-if="quiz" type="button" class="secondary" :disabled="busy" @click="$emit('artifact', 'scores.csv')">Export scores CSV</button>
    <button type="button" class="secondary" :disabled="busy" @click="$emit('summary')">Export summary CSV</button>
    <button type="button" class="secondary" :disabled="busy" @click="$emit('protocol')">Export study record</button>
    <template v-if="extended">
      <button type="button" class="secondary" :disabled="busy" @click="$emit('artifact', 'responses.csv')">Raw CSV</button>
      <button type="button" class="secondary" :disabled="busy" @click="$emit('artifact', 'responses.xlsx')">Raw XLSX</button>
      <button type="button" class="secondary" :disabled="busy" @click="$emit('artifact', 'research-package.zip')">Research package</button>
      <button type="button" class="secondary" :disabled="busy" @click="$emit('artifact', 'pilot-responses')">Pilot records</button>
    </template>
  </div>
</template>
