<script setup lang="ts">
import { ref } from 'vue'

const search = new URLSearchParams(location.search)
const slug = ref(search.get('study') ?? '')
const code = ref('')
const confirmed = ref(false)
const done = ref(false)
const busy = ref(false)
const error = ref('')
async function withdraw() {
  if (busy.value || !confirmed.value || done.value) return
  busy.value = true
  error.value = ''
  try {
    const response = await fetch('/api/surveys/' + encodeURIComponent(slug.value.trim()) + '/withdraw', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code: code.value.trim() }),
    })
    if (!response.ok) throw new Error('This code does not match an eligible response. Check the study and code.')
    done.value = true
    code.value = ''
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to complete withdrawal.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="site-container max-w-2xl py-10">
    <h1 class="text-3xl font-semibold">Withdraw a response</h1>
    <p class="mt-3 text-muted">Use the code you received when you submitted an eligible anonymous response. A withdrawal removes the response from subsequent analysis. The original record may be retained for audit under the study’s policy.</p>
    <p v-if="done" class="notice notice-success" role="status">Your response has been withdrawn from subsequent analysis.</p>
    <form v-else class="mt-5 grid gap-4" @submit.prevent="withdraw">
      <label>Study link name <input v-model="slug" class="field" required maxlength="64" autocomplete="off"></label>
      <label>Withdrawal code <input v-model="code" class="field" required minlength="20" maxlength="64" autocomplete="off"></label>
      <label class="flex gap-2"><input v-model="confirmed" type="checkbox"> I want to withdraw my response.</label>
      <button class="primary justify-self-start" :disabled="busy || !confirmed">Withdraw response</button>
      <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    </form>
  </section>
</template>
