<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import TurnstileCheck from './TurnstileCheck.vue'
import SiteHeader from '../../shared/layout/SiteHeader.vue'
import SiteFooter from '../../shared/layout/SiteFooter.vue'
import { workspaceReturn } from '../research/workspace/workspaceSession'

type Mode = 'login' | 'register' | 'request' | 'reset'
type Config = { site_key: string; reset: boolean; registration: boolean; challenge_bypass: boolean }
const query = new URLSearchParams(location.search)
const returnKey = 'synsport:workspace-return'
const requestedWorkspace = workspaceReturn(query.get('next'))
let nextWorkspace = requestedWorkspace ?? '/dashboard'
try {
  if (requestedWorkspace) sessionStorage.setItem(returnKey, requestedWorkspace)
  else nextWorkspace = workspaceReturn(sessionStorage.getItem(returnKey)) ?? '/dashboard'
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
const status = ref(!registrationPage && query.get('registered') === '1'
  ? 'Account created. Sign in with the email address you verified and the password you set.'
  : !registrationPage && query.get('reset') === '1' ? 'Password updated. Sign in with your new password.' : '')
const error = ref('')
const errorNotice = ref<HTMLElement>()
const sentAddress = ref('')
const retrySeconds = ref(0)
let retryTimer: number | undefined
let resendAt = 0
const registrationRequest = computed(() => mode.value === 'register' && !activationToken)
const currentAddress = computed(() => email.value.trim().toLowerCase())
const waitingToResend = computed(() => registrationRequest.value && currentAddress.value === sentAddress.value
  && retrySeconds.value > 0)
function waitToResend(address: string, seconds: number) {
  window.clearInterval(retryTimer)
  sentAddress.value = address
  resendAt = Date.now() + seconds * 1000
  function update() {
    retrySeconds.value = Math.max(0, Math.ceil((resendAt - Date.now()) / 1000))
    if (!retrySeconds.value) window.clearInterval(retryTimer)
  }
  update()
  retryTimer = window.setInterval(update, 1000)
}
onBeforeUnmount(() => window.clearInterval(retryTimer))
watch(currentAddress, () => {
  if (!registrationRequest.value) return
  error.value = ''
  status.value = ''
})
const headings = {
  login: 'Sign in to SynSport', register: activationToken ? 'Set your password' : 'Create your SynSport account', request: 'Reset your password',
  reset: 'Choose a new password',
}
const actionLabel = computed(() => ({ login: 'Sign in', register: activationToken ? 'Create account' : (waitingToResend.value ? `Resend in ${retrySeconds.value}s` : currentAddress.value === sentAddress.value && sentAddress.value ? 'Resend verification email' : 'Send verification email'), request: 'Send reset link',
  reset: 'Save new password' }[mode.value]))
const unavailable = computed(() => !(config.value?.site_key || config.value?.challenge_bypass)
  || (mode.value === 'request' && !config.value.reset)
  || (mode.value === 'register' && !activationToken && !config.value.registration))
const unavailableMessage = computed(() => {
  if (!(config.value?.site_key || config.value?.challenge_bypass)) return 'Security verification is temporarily unavailable. Try again later.'
  return registrationRequest.value
    ? 'Registration emails are temporarily unavailable. Try again later or contact support.'
    : 'Password reset emails are temporarily unavailable. Try again later or contact support.'
})
const disabled = computed(() => checking.value || busy.value || unavailable.value || waitingToResend.value || (!config.value?.challenge_bypass && !challenge.value))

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
  if (busy.value) return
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
  const submittedAddress = currentAddress.value
  const payload = action === 'request' ? { email: email.value }
    : action === 'reset' ? { token: resetToken, password: password.value, confirm_password: confirmPassword.value }
    : action === 'register'
      ? activationToken ? { token: activationToken, password: password.value, confirm_password: confirmPassword.value } : { email: email.value }
      : { email: email.value, password: password.value }
  const path = action === 'register' ? activationToken ? 'register/activate' : 'register/link'
    : { login: 'login', request: 'reset/request', reset: 'reset/complete' }[action]
  try {
    const { response, result } = await authRequest(path, 30000, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-SynSport-Request': '1' },
      body: JSON.stringify({ ...payload, challenge: challenge.value }),
    })
    if (registrationRequest.value && response.status === 429) {
      const retry = Number(response.headers.get('Retry-After'))
      if (Number.isFinite(retry) && retry > 0) waitToResend(submittedAddress, retry)
    }
    if (action === 'login' && response.status === 401) {
      throw new Error('Use the email address you verified and the password you set. If you have not verified your email, open the registration link first.')
    }
    if (!response.ok || !result) throw new Error(typeof result?.detail === 'string'
      ? result.detail : result?.detail?.[0]?.msg?.replace(/^Value error, /, '') ?? 'The sign-in request could not be completed. Try again.')
    if (action === 'login' || (action === 'register' && activationToken && result.signed_in === true)) {
      goToWorkspace()
      return
    }
    if (action === 'register' && !activationToken) {
      waitToResend(submittedAddress, 30)
      status.value = `Verification email sent to ${submittedAddress}. Check your inbox or spam folder. The link expires in 30 minutes.`
    } else if (action === 'request') {
      status.value = 'If the address belongs to a verified account, a reset link will be sent.'
    } else if (action === 'register') {
      location.replace('/login?registered=1')
    } else {
      location.replace('/login?reset=1')
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Your request could not be completed. Try again.'
    await nextTick()
    errorNotice.value?.focus()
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
  <main id="main-content" class="account-page flex-1" tabindex="-1">
    <section class="account-card" aria-labelledby="auth-title" :aria-busy="busy || checking">
        <nav v-if="mode === 'login' || registrationRequest" class="account-navigation" aria-label="Account">
          <a href="/login" :aria-current="mode === 'login' ? 'page' : undefined">Sign in</a>
          <a href="/register" :aria-current="registrationRequest ? 'page' : undefined">Create account</a>
        </nav>
        <h1 id="auth-title">{{ headings[mode] }}</h1>
        <ol v-if="mode === 'register'" class="account-steps" aria-label="Registration steps">
          <li :aria-current="registrationRequest ? 'step' : undefined">Verify email</li>
          <li :aria-current="activationToken ? 'step' : undefined">Set password</li>
        </ol>
        <p v-if="checking" class="mt-4" role="status">Checking available sign-in methods…</p>
        <div v-else-if="configError" class="notice notice-error">
          <p role="alert">{{ configError }}</p>
          <button type="button" class="secondary mt-2" @click="loadSignInMethods">Retry sign-in setup</button>
        </div>
        <p v-else-if="unavailable" class="notice notice-error" role="status">{{ unavailableMessage }}</p>
        <p v-if="error" ref="errorNotice" class="notice notice-error" role="alert" tabindex="-1">{{ error }}</p>
        <p v-if="status" class="notice notice-success" role="status">{{ status }}</p>

        <form class="mt-6 grid gap-4" @submit.prevent="submit">
          <p v-if="mode === 'register'" class="text-muted">{{ activationToken ? 'Use at least 12 characters for your password.' : 'Use your @graduate.utm.my email address to register.' }}</p>
          <fieldset :disabled="busy" class="grid min-w-0 gap-4">
            <label v-if="mode === 'login' || mode === 'request' || (mode === 'register' && !activationToken)" for="auth-email">Email address
              <input id="auth-email" v-model.trim="email" class="field" :autocomplete="mode === 'login' ? 'username' : 'email'" autocapitalize="none" spellcheck="false" type="email" required maxlength="254"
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
          <TurnstileCheck v-if="config?.site_key && !config.challenge_bypass && !unavailable" ref="verification" :site-key="config.site_key" @token="challenge = $event" />
          <button type="submit" class="primary" :disabled="disabled">{{ busy ? 'Please wait…' : actionLabel }}</button>
        </form>
        <div class="mt-5 flex flex-wrap gap-4">
          <button v-if="mode === 'login'" class="text-link min-h-11" @click="change('request')"> Forgot password? </button>
          <a v-if="mode === 'register' && activationToken" class="text-link py-2" href="/register">Request a new Email Verification Link</a>
          <a v-if="mode !== 'login'" class="text-link py-2" href="/login"> Back to sign in </a>
        </div>
    </section>
  </main>
  <SiteFooter :show-cookie-settings="true" />
  </div>
</template>

<style scoped>
.account-page {
  display: grid;
  align-content: center;
  justify-items: center;
  padding: clamp(2rem, 6vw, 5rem) 1rem;
  background: #eef3ef;
}
.account-card {
  width: min(100%, 32rem);
  padding: clamp(1.25rem, 5vw, 2.5rem);
  border: 1px solid #cbd8d1;
  border-radius: 1rem;
  background: #fff;
  box-shadow: 0 12px 32px rgb(28 63 48 / 8%);
}
.account-card h1 {
  font-size: clamp(1.75rem, 5vw, 2.25rem);
  font-weight: 750;
  letter-spacing: -.035em;
  line-height: 1.12;
}
.account-navigation,
.account-steps {
  display: flex;
  flex-wrap: wrap;
  gap: .5rem 1.25rem;
  font-size: .9rem;
}
.account-navigation {
  margin-bottom: 1.5rem;
  border-bottom: 1px solid #d8e1db;
}
.account-navigation a {
  padding: .625rem 0;
  border-bottom: 2px solid transparent;
}
.account-navigation a[aria-current='page'] {
  border-color: #167568;
  color: #145d53;
  font-weight: 700;
}
.account-steps {
  margin-top: 1rem;
  color: #525c55;
}
.account-steps li[aria-current='step'] {
  color: #145d53;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: .2em;
}
</style>
