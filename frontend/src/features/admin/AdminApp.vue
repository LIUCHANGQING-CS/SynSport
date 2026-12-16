<script setup lang="ts">
import { onMounted, ref } from 'vue'
import SiteHeader from '../../shared/layout/SiteHeader.vue'
import SiteFooter from '../../shared/layout/SiteFooter.vue'
import TurnstileCheck from '../account/TurnstileCheck.vue'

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
const loginRequired = ref(false)
const username = ref('')
const password = ref('')
const challenge = ref('')
const siteKey = ref('')
const busy = ref(false)
const verification = ref<InstanceType<typeof TurnstileCheck>>()

async function loadOverview() {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch('/api/admin2223/overview', { credentials: 'same-origin' })
    if (response.status === 401) {
      loginRequired.value = true
      const config = await fetch('/api/auth/config').then(response => response.json()) as { site_key?: string }
      siteKey.value = config.site_key ?? ''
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
}

onMounted(loadOverview)

async function signIn() {
  if (!challenge.value || busy.value) return
  busy.value = true
  error.value = ''
  try {
    const response = await fetch('/api/admin2223/login', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-SynSport-Request': '1' },
      body: JSON.stringify({ username: username.value, password: password.value, challenge: challenge.value }),
    })
    if (!response.ok) {
      const result = await response.json().catch(() => null) as { detail?: string } | null
      throw new Error(result?.detail ?? 'Administrator sign-in failed.')
    }
    password.value = ''
    loginRequired.value = false
    await loadOverview()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'Administrator sign-in failed.'
  } finally {
    challenge.value = ''
    verification.value?.reset()
    busy.value = false
  }
}
</script>

<template>
  <div class="flex min-h-dvh flex-col bg-surface">
    <SiteHeader :session="loginRequired ? 'signed-out' : loading ? 'checking' : 'signed-in'" />
    <main id="main-content" class="site-container w-full flex-1 py-10 md:py-16">
      <p class="text-sm font-semibold uppercase tracking-wider text-[#126d60]">Administration</p>
      <h1 class="mt-3 text-4xl font-semibold tracking-tight text-[#18231f] md:text-5xl">SynSport overview</h1>
      <p class="mt-4 max-w-2xl text-muted">Current account and session totals from the production database.</p>
      <p v-if="loading" class="mt-10" role="status">Loading overview…</p>
      <template v-else-if="loginRequired">
        <form class="mt-10 grid max-w-md gap-5 border-t border-[#cad5cf] pt-7" @submit.prevent="signIn">
          <label class="grid gap-2">Administrator username
            <input v-model.trim="username" class="field" autocomplete="username" required maxlength="64">
          </label>
          <label class="grid gap-2">Password
            <input v-model="password" class="field" type="password" autocomplete="current-password" required>
          </label>
          <TurnstileCheck v-if="siteKey" ref="verification" :site-key="siteKey" @token="challenge = $event" />
          <p v-else role="alert" class="notice notice-error">Security verification is unavailable.</p>
          <button class="primary" type="submit" :disabled="busy || !challenge">{{ busy ? 'Signing in…' : 'Sign in' }}</button>
        </form>
      </template>
      <p v-if="error" class="notice notice-error mt-6" role="alert">{{ error }}</p>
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
