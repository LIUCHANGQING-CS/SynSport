<script setup lang="ts">
const linkName = defineModel<string>()
defineProps<{ busy?: boolean }>()
defineEmits<{ copy: [revision: boolean] }>()
</script>

<template>
  <div class="mt-3 flex flex-wrap items-end gap-2">
    <label class="min-w-0">New link name
      <input v-model="linkName" class="field" placeholder="e.g. study-v2">
    </label>
    <button type="button" class="secondary" :disabled="busy || !linkName" @click="$emit('copy', true)">New revision</button>
    <button type="button" class="secondary" :disabled="busy || !linkName" @click="$emit('copy', false)">Duplicate</button>
  </div>
</template>
