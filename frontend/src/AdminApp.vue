<script setup lang="ts">
import { onMounted, ref } from 'vue'
import SiteHeader from './SiteHeader.vue'
import SiteFooter from './SiteFooter.vue'

type Overview = {
  accounts: number
  profiles: number
  draft_sessions: number
  published_sessions: number
  cancelled_sessions: number
}

const overview = ref<Overview | null>(null)
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    const response = await fetch('/api/admin2223/overview', { credentials: 'same-origin' })
    if (response.status === 401) {
      location.replace('/login?next=/admin2223')
      return
    }
    if (response.status === 403) throw new Error('Administrator access is required.')
    if (!response.ok) throw new Error('The admin overview could not be loaded.')
    overview.value = await response.json() as Overview
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'The admin overview could not be loaded.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="flex min-h-dvh flex-col bg-surface">
    <SiteHeader session="signed-in" />
    <main id="main-content" class="site-container w-full flex-1 py-10 md:py-16">
      <p class="text-sm font-semibold uppercase tracking-wider text-[#126d60]">Administration</p>
      <h1 class="mt-3 text-4xl font-semibold tracking-tight text-[#18231f] md:text-5xl">SynSport overview</h1>
      <p class="mt-4 max-w-2xl text-muted">Current account and session totals from the production database.</p>
      <p v-if="loading" class="mt-10" role="status">Loading overview…</p>
      <p v-else-if="error" class="notice notice-error mt-10" role="alert">{{ error }}</p>
      <dl v-else-if="overview" class="mt-10 grid gap-px border border-[#cad5cf] bg-[#cad5cf] sm:grid-cols-2 lg:grid-cols-3">
        <div v-for="([key, value], index) in Object.entries(overview)" :key="key" class="bg-surface p-6">
          <dt class="text-sm text-muted">{{ ['Verified accounts', 'Sports profiles', 'Draft sessions', 'Published sessions', 'Cancelled sessions'][index] }}</dt>
          <dd class="mt-3 text-4xl font-semibold tabular-nums text-[#18231f]">{{ value }}</dd>
        </div>
      </dl>
    </main>
    <SiteFooter :show-cookie-settings="true" />
  </div>
</template>
