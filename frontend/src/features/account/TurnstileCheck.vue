<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

type Widget = {
  render: (element: HTMLElement, options: Record<string, unknown>) => string
  remove: (id: string) => void
  reset: (id: string) => void
}
const props = defineProps<{ siteKey: string }>()
const emit = defineEmits<{ token: [value: string] }>()
const element = ref<HTMLElement>()
const status = ref('Loading security verification…')
let widget: Widget | undefined
let id: string | undefined
let script: HTMLScriptElement | undefined
let generation = 0
let deadline: number | undefined

function stopWaiting() {
  window.clearTimeout(deadline)
}

function fail(message: string) {
  stopWaiting()
  emit('token', '')
  status.value = message
}

function waitForChallenge() {
  stopWaiting()
  status.value = 'Complete the security verification.'
  deadline = window.setTimeout(() => fail('Security verification took too long. Try again.'), 35000)
}

function reset() {
  emit('token', '')
  if (widget && id !== undefined) {
    try {
      waitForChallenge()
      widget.reset(id)
    } catch {
      fail('Security verification could not restart. Try again.')
    }
  }
}

function disposeAttempt() {
  generation++
  stopWaiting()
  if (id !== undefined) widget?.remove(id)
  id = undefined
  script?.remove()
  script = undefined
}

function readWidget() {
  return (window as Window & { turnstile?: Widget }).turnstile
}

function load() {
  disposeAttempt()
  const attempt = generation
  emit('token', '')
  status.value = 'Loading security verification…'
  widget = readWidget()
  if (widget) {
    render(attempt)
    return
  }
  script = document.createElement('script')
  const scriptUrl = new URL('https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit')
  // The browser can keep a removed script request in flight and reuse it on retry.
  if (attempt > 1) scriptUrl.searchParams.set('_retry', String(Date.now()))
  script.src = scriptUrl.href
  script.async = true
  script.onload = () => {
    if (attempt !== generation) return
    stopWaiting()
    widget = readWidget()
    render(attempt)
  }
  script.onerror = () => {
    if (attempt === generation) fail('Security verification could not load. Try again.')
  }
  deadline = window.setTimeout(() => {
    if (attempt !== generation) return
    disposeAttempt()
    fail('Security verification could not load in time. Try again.')
  }, 8000)
  document.head.append(script)
}

function render(attempt: number) {
  if (!widget || !element.value) {
    fail('Security verification could not load. Try again.')
    return
  }
  try {
    waitForChallenge()
    id = widget.render(element.value, {
      sitekey: props.siteKey, action: 'research_auth', size: 'flexible', language: 'en',
      callback: (token: string) => {
        if (attempt !== generation) return
        stopWaiting()
        status.value = 'Security verification complete.'
        emit('token', token)
      },
      'expired-callback': () => { if (attempt === generation) reset() },
      'timeout-callback': () => { if (attempt === generation) fail('Security verification timed out. Try again.') },
      'error-callback': () => { if (attempt === generation) fail('Security verification failed. Try again.') },
    })
  } catch {
    fail('Security verification could not start. Try again.')
  }
}

onMounted(load)
onBeforeUnmount(disposeAttempt)
defineExpose({ reset })
</script>

<template>
  <div class="min-w-0">
    <div ref="element"></div>
    <p class="mt-2 text-sm text-muted" role="status">{{ status }}</p>
    <button v-if="status.endsWith('Try again.')" type="button" class="text-link min-h-11" @click="load">Retry verification</button>
  </div>
</template>
