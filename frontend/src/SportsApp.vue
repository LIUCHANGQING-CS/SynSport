<script setup lang="ts">
import { onMounted, ref } from 'vue'
import SportsProfile from './SportsProfile.vue'
import SportsSessions from './SportsSessions.vue'
import { api, errorText } from './sportsApi'

const tabs = { discover: 'Discover', manage: 'My sessions', profile: 'Sports profile' }
const requested = new URLSearchParams(location.search).get('view')
const active = ref<keyof typeof tabs>(requested === 'manage' || requested === 'profile' ? requested : 'discover')
const checking = ref(true)
const signedIn = ref(false)
const error = ref('')
const busy = ref(false)

onMounted(async () => {
  try {
    await api('sports/profiles/me')
    signedIn.value = true
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    checking.value = false
  }
})

function switchView(view: keyof typeof tabs) {
  active.value = view
  history.replaceState(null, '', '/sports?view=' + view)
}

async function signOut() {
  busy.value = true
  try {
    await api('auth/logout', 'POST')
    location.assign('/')
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="min-h-dvh bg-surface">
    <header class="site-header">
      <div class="site-container header-layout justify-between">
        <a class="site-brand" href="/"><img src="/synsport-mark.png" alt="" width="40" height="40"><span>SynSport</span><span class="brand-tagline">Find your people. Play your game.</span></a>
        <nav v-if="signedIn" class="site-nav" aria-label="Sports workspace">
          <button v-for="(label, view) in tabs" :key="view" type="button" class="min-h-11 border-b-2 px-2"
            :class="active === view ? 'border-[#208f7f] text-[#126d60]' : 'border-transparent text-[#46574e] hover:text-[#126d60]'"
            :aria-current="active === view ? 'page' : undefined" @click="switchView(view)">{{ label }}</button>
        </nav>
        <button v-if="signedIn" type="button" class="secondary" :disabled="busy" @click="signOut">Sign out</button>
        <a v-else class="header-access" href="/login?next=/sports">Sign in</a>
      </div>
    </header>
    <main class="site-container py-8">
      <p v-if="checking" role="status">Checking your account…</p>
      <p v-if="error" role="alert" class="notice notice-error">{{ error }}</p>
      <template v-if="signedIn">
        <SportsProfile v-if="active === 'profile'" />
        <SportsSessions v-else :key="active" :mine="active === 'manage'" />
      </template>
    </main>
  </div>
</template>
