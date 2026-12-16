import { computed, ref, watch, type Ref } from 'vue'

export function useDraftHistory<T>(draft: Ref<T>, baseline: Ref<string>, documentKey: Ref<string | undefined>) {
  const undoStack = ref<string[]>([])
  const redoStack = ref<string[]>([])
  const current = computed(() => JSON.stringify(draft.value))
  let replayed: string | undefined
  function reset() {
    undoStack.value = []
    redoStack.value = []
    replayed = current.value
  }
  watch([baseline, documentKey], reset)
  watch(current, (value, previous) => {
    if (value !== baseline.value && replayed !== value) {
      undoStack.value = [...undoStack.value.slice(-29), previous]
      redoStack.value = []
    }
    replayed = undefined
  })
  function apply(value: string) {
    replayed = value
    draft.value = JSON.parse(value)
  }
  function undo() {
    const previous = undoStack.value.pop()
    if (previous == null) return
    redoStack.value.push(current.value)
    apply(previous)
  }
  function redo() {
    const next = redoStack.value.pop()
    if (next == null) return
    undoStack.value.push(current.value)
    apply(next)
  }
  return { undoStack, redoStack, undo, redo, resetHistory: reset }
}
