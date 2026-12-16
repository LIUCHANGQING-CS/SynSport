<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ remaining: number }>()
const time = computed(() => Math.floor(props.remaining / 60) + ':' + String(props.remaining % 60).padStart(2, '0'))
</script>

<template>
  <p role="timer" aria-live="off" class="mb-3 inline-flex items-center gap-2 rounded-control border border-rule bg-white px-3 py-2 text-sm font-semibold text-ink">
    Time remaining <span class="tabular-nums">{{ time }}</span>
  </p>
</template>
