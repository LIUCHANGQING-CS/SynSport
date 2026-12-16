<script setup lang="ts">
import { workspaceFetch } from '../workspace/workspaceSession'
import { ref } from 'vue'

const props = defineProps<{ slug: string }>()
const count = ref(1)
const codes = ref<string[]>([])
const busy = ref(false)
const error = ref('')

async function issue() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const response = await workspaceFetch('/api/admin/surveys/' + encodeURIComponent(props.slug) + '/recruitment-codes', {
      method: 'POST', headers: { 'X-SynSport-Request': '1', 'Content-Type': 'application/json' },
      body: JSON.stringify({ count: count.value }),
    })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Unable to issue codes.')
    codes.value = data.codes
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Unable to issue codes.'
  } finally { busy.value = false }
}
</script>

<template>
  <details class="mt-3 rounded-control border border-rule p-3">
    <summary class="cursor-pointer font-semibold">Invitation codes</summary>
    <p class="my-2 text-sm text-muted">Give each invited participant a different code. The code is claimed at consent. Keep distribution records separate from answers.</p>
    <form class="flex flex-wrap items-end gap-2" @submit.prevent="issue">
      <label>Number of codes <input v-model.number="count" class="field max-w-28" type="number" required min="1" max="100"></label>
      <button class="secondary" :disabled="busy">{{ busy ? 'Issuing…' : 'Issue codes' }}</button>
    </form>
    <label v-if="codes.length" class="mt-3 block">Copy these codes now
      <textarea class="field font-mono" readonly :value="codes.join('\n')" :rows="Math.min(codes.length, 10)"></textarea>
    </label>
    <p v-if="error" role="alert" class="text-sm text-red-800">{{ error }}</p>
  </details>
</template>
