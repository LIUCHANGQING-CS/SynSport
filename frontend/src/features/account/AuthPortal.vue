<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import TurnstileCheck from './TurnstileCheck.vue'
import SiteHeader from '../../shared/layout/SiteHeader.vue'
import SiteFooter from '../../shared/layout/SiteFooter.vue'
import { workspaceReturn } from '../research/workspace/workspaceSession'

type Mode = 'login' | 'register' | 'request' | 'reset'
type Config = { site_key: string; reset: boolean; registration: boolean }
const query = new URLSearchParams(location.search)
const returnKey = 'synsport:workspace-return'
const requestedWorkspace = workspaceReturn(query.get('next'))
let nextWorkspace = requestedWorkspace ?? '/sports'
try {
  if (requestedWorkspace) sessionStorage.setItem(returnKey, requestedWorkspace)
  else nextWorkspace = workspaceReturn(sessionStorage.getItem(returnKey)) ?? '/sports'
} catch { /* The sign-in page still works with browser storage disabled. */ }
function goToWorkspace() {
  try { sessionStorage.removeItem(returnKey) } catch { /* The destination stays validated. */ }
  location.replace(nextWorkspace)
}
const fragment = new URLSearchParams(location.hash.slice(1))
const registrationPage = location.pathname.replace(/\/$/, '') === '/register'
const resetToken = fragment.get('reset') ?? ''
const activationToken = registrationPage ? fragment.get('verify') ?? '' : ''
if (registrationPage || resetToken) history.replaceState(null, '', location.pathname + location.search)
const mode = ref<Mode>(registrationPage ? 'register' : resetToken ? 'reset' : 'login')
const config = ref<Config>()
const checking = ref(true)
const configError = ref('')
const busy = ref(false)
const confirmPassword = ref('')
const email = ref('')
const password = ref('')
const revealed = ref(false)
const challenge = ref('')
const verification = ref<InstanceType<typeof TurnstileCheck>>()
const status = ref(!registrationPage && query.get('registered') === '1' ? 'Account created. Sign in with your email and password.' : '')
const error = ref('')
const headings = {
  login: 'Sign in to SynSport', register: activationToken ? 'Set your password' : 'Create your SynSport account', request: 'Reset your password',
  reset: 'Choose a new password',
}
const actionLabel = computed(() => ({ login: 'Sign in', register: activationToken ? 'Create account' : 'Send Email Verification Link', request: 'Send reset link',
  reset: 'Save new password' }[mode.value]))
const unavailable = computed(() => !config.value?.site_key || (mode.value === 'request' && !config.value.reset) || (mode.value === 'register' && !config.value.registration))
const disabled = computed(() => checking.value || busy.value || unavailable.value || !challenge.value)

watch(mode, value => { document.title = 'SynSport: ' + headings[value] }, { immediate: true })

async function authRequest(path: string, timeout: number, options?: RequestInit) {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeout)
  try {
    const response = await fetch('/api/auth/' + path, { ...options, cache: 'no-store', signal: controller.signal })
    const result = await response.json().catch(() => null)
    if (controller.signal.aborted) throw new Error()
    return { response, result }
  } catch {
    throw new Error(controller.signal.aborted
      ? 'The sign-in service took too long to respond. Try again.'
      : 'The sign-in service could not be reached. Try again.')
  } finally {
    window.clearTimeout(timer)
  }
}

async function loadSignInMethods() {
  checking.value = true
  configError.value = ''
  try {
    const { response, result } = await authRequest('config', 5000)
    if (!response.ok || typeof result?.site_key !== 'string' ||
        typeof result.reset !== 'boolean' ||
        typeof result.registration !== 'boolean') {
      throw new Error('The server could not load the available sign-in methods. Try again.')
    }
    config.value = result
  } catch (failure) {
    configError.value = failure instanceof Error ? failure.message : 'Sign-in settings could not be loaded. Try again.'
  } finally {
    checking.value = false
  }
}

async function restoreSignInSession() {
  if (mode.value !== 'login') return
  try {
    const { response } = await authRequest('me', 2000)
    if (response.ok && mode.value === 'login' && !busy.value && !email.value && !password.value) {
      goToWorkspace()
      return
    }
  } catch {
    // A session lookup can fail independently of the available sign-in methods.
  }
}

onMounted(() => {
  void loadSignInMethods()
  void restoreSignInSession()
})

function change(next: Mode) {
  mode.value = next
  error.value = ''
  status.value = ''
  password.value = ''
  confirmPassword.value = ''
  revealed.value = false
}

async function submit() {
  if (disabled.value) return
  if (((mode.value === 'register' && !!activationToken) || mode.value === 'reset') && password.value !== confirmPassword.value) {
    error.value = 'Passwords do not match.'
    return
  }
  busy.value = true
  error.value = ''
  status.value = ''
  const action = mode.value
  const payload = action === 'request' ? { email: email.value }
    : action === 'reset' ? { token: resetToken, password: password.value, confirm_password: confirmPassword.value }
    : action === 'register'
      ? activationToken ? { token: activationToken, password: password.value, confirm_password: confirmPassword.value } : { email: email.value }
      : { email: email.value, password: password.value }
  const path = action === 'register' ? activationToken ? 'register/activate' : 'register/link'
    : { login: 'login', request: 'reset/request', reset: 'reset/complete' }[action]
  try {
    const { response, result } = await authRequest(path, 20000, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-SynSport-Request': '1' },
      body: JSON.stringify({ ...payload, challenge: challenge.value }),
    })
    if (!response.ok || !result) throw new Error(typeof result?.detail === 'string'
      ? result.detail : result?.detail?.[0]?.msg?.replace(/^Value error, /, '') ?? 'The sign-in request could not be completed. Try again.')
    if (action === 'login') {
      goToWorkspace()
      return
    }
    if (action === 'register' && !activationToken) {
      status.value = 'Check your inbox for your Email Verification Link. It expires in 30 minutes.'
    } else if (action === 'request') {
      status.value = 'If the address belongs to a verified account, a reset link will be sent.'
    } else if (action === 'register') {
      location.replace('/login?registered=1')
    } else {
      change('login')
      status.value = 'Password updated. Sign in with your new password.'
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Sign-in could not be completed. Try again.'
  } finally {
    challenge.value = ''
    verification.value?.reset()
    busy.value = false
  }
}
</script>

<template>
  <div class="flex min-h-dvh flex-col">
  <SiteHeader session="signed-out" />
  <main id="main-content" class="auth-shell flex-1" tabindex="-1">
    <div class="auth-grid">
      <aside class="auth-context">
        <h2 class="text-2xl font-semibold"> SynSport workspace </h2>
        <p class="mt-3 text-muted">Sign in to manage your sports profile, discover sessions, and organize activities with your community.</p>
        <ul class="directory-list mt-6">
          <li>Set sports preferences and weekly availability</li>
          <li>Discover sessions by sport, date and skill</li>
          <li>Publish and manage sports sessions</li>
        </ul>
        <a href="/sports" class="text-link mt-5 inline-block">Open sports workspace</a>
      </aside>
      <section class="min-w-0" aria-labelledby="auth-title" :aria-busy="busy || checking">
        <h1 id="auth-title" class="text-3xl font-semibold tracking-tight">{{ headings[mode] }}</h1>
        <p v-if="checking" class="mt-4" role="status">Checking available sign-in methods…</p>
        <div v-else-if="configError" class="notice notice-error">
          <p role="alert">{{ configError }}</p>
          <button type="button" class="secondary mt-2" @click="loadSignInMethods">Retry sign-in setup</button>
        </div>
        <p v-else-if="unavailable" class="notice notice-error" role="status">Authentication is unavailable until the platform administrator configures Cloudflare Turnstile and the selected sign-in method.</p>
        <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
        <p v-if="status" class="notice notice-success" role="status">{{ status }}</p>

        <form class="mt-6 grid gap-4" @submit.prevent="submit">
          <p v-if="mode === 'register'" class="text-muted">{{ activationToken ? 'Your Email Verification Link is ready. Set and confirm your password to create your account.' : 'Enter your UTM student email to receive an Email Verification Link.' }}</p>
          <fieldset :disabled="busy" class="grid min-w-0 gap-4">
            <label v-if="mode === 'login' || mode === 'request' || (mode === 'register' && !activationToken)" for="auth-email">Email address
              <input id="auth-email" v-model.trim="email" class="field" autocomplete="email" type="email" required maxlength="254"
                :pattern="mode === 'register' ? '[^@]+@[gG][rR][aA][dD][uU][aA][tT][eE][.][uU][tT][mM][.][mM][yY]' : undefined"
                :placeholder="mode === 'register' ? 'name@graduate.utm.my' : undefined">
            </label>
            <div v-if="mode === 'login' || mode === 'reset' || (mode === 'register' && activationToken)">
              <label for="auth-password">{{ mode === 'login' ? 'Password' : 'New password' }}</label>
              <div class="mt-1 flex items-center gap-2">
                <input id="auth-password" v-model="password" class="field mt-0"
                  :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
                  :type="revealed ? 'text' : 'password'" :minlength="mode === 'login' ? 1 : 12" maxlength="256" required>
                <button class="secondary whitespace-nowrap" type="button" aria-controls="auth-password" :aria-pressed="revealed"
                  @click="revealed = !revealed">{{ revealed ? 'Hide' : 'Show' }}<span class="sr-only"> password</span></button>
              </div>
            </div>
            <label v-if="mode === 'reset' || (mode === 'register' && activationToken)" for="auth-confirm">Confirm password
              <input id="auth-confirm" v-model="confirmPassword" class="field" autocomplete="new-password" :type="revealed ? 'text' : 'password'" minlength="12" maxlength="256" required>
            </label>
          </fieldset>
          <TurnstileCheck v-if="config?.site_key" ref="verification" :site-key="config.site_key" @token="challenge = $event" />
          <button type="submit" class="primary" :disabled="disabled">{{ busy ? 'Please wait…' : actionLabel }}</button>
        </form>
        <div class="mt-5 flex flex-wrap gap-4">
          <button v-if="mode === 'login'" class="text-link min-h-11" @click="change('request')"> Forgot password? </button>
          <a v-if="mode === 'login'" class="text-link py-2" href="/register"> Create an account </a>
          <a v-if="mode === 'register' && activationToken" class="text-link py-2" href="/register">Request a new Email Verification Link</a>
          <a v-if="mode !== 'login'" class="text-link py-2" href="/login"> Back to sign in </a>
        </div>
      </section>
    </div>
  </main>
  <SiteFooter :show-cookie-settings="true" />
  </div>
</template>
