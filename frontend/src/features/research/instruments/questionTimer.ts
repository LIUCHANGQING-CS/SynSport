import { onScopeDispose, ref, watch } from 'vue'

export function useQuestionTimer(key: () => number | null, seconds: () => number | null | undefined, expire: () => void) {
  const remaining = ref<number>()
  let current: { wall: number; monotonic: number; duration: number; elapsed: number } | undefined
  let interval: number | undefined

  function stop() {
    if (interval !== undefined) window.clearInterval(interval)
    interval = undefined
    document.removeEventListener('visibilitychange', refresh)
  }

  function millisecondsLeft() {
    if (!current) return Infinity
    current.elapsed = Math.max(current.elapsed, Date.now() - current.wall, performance.now() - current.monotonic)
    return Math.max(0, current.duration - current.elapsed)
  }

  function refresh() {
    if (!current || interval === undefined) return
    remaining.value = Math.ceil(millisecondsLeft() / 1000)
    if (remaining.value === 0) {
      stop()
      expire()
    }
  }

  watch([key, seconds], ([index, seconds]) => {
    stop()
    current = index !== null && seconds
      ? { wall: Date.now(), monotonic: performance.now(), duration: seconds * 1000, elapsed: 0 }
      : undefined
    remaining.value = current ? Math.ceil(seconds ?? 0) : undefined
    if (current) {
      interval = window.setInterval(refresh, 100)
      document.addEventListener('visibilitychange', refresh)
    }
  }, { immediate: true, flush: 'post' })

  onScopeDispose(stop)
  return { remaining, expired: () => millisecondsLeft() === 0 }
}
