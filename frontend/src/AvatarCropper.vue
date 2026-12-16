<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps<{ file: File }>()
const emit = defineEmits<{ confirm: [data: string]; cancel: [] }>()
const dialog = ref<HTMLDialogElement>()
const canvas = ref<HTMLCanvasElement>()
const zoom = ref(1)
const offset = ref({ x: 0, y: 0 })
const ready = ref(false)
const error = ref('')
let bitmap: ImageBitmap | undefined
let pointer: { x: number; y: number } | undefined

function dimensions() {
  if (!bitmap) return { width: 0, height: 0 }
  const scale = Math.max(256 / bitmap.width, 256 / bitmap.height) * zoom.value
  return { width: bitmap.width * scale, height: bitmap.height * scale }
}
function draw() {
  const context = canvas.value?.getContext('2d')
  if (!context || !bitmap) return
  const { width, height } = dimensions()
  offset.value.x = Math.min(Math.max(offset.value.x, (256 - width) / 2), (width - 256) / 2)
  offset.value.y = Math.min(Math.max(offset.value.y, (256 - height) / 2), (height - 256) / 2)
  context.fillStyle = '#fff'
  context.fillRect(0, 0, 256, 256)
  context.drawImage(bitmap, (256 - width) / 2 + offset.value.x, (256 - height) / 2 + offset.value.y, width, height)
}
function reposition(event: KeyboardEvent) {
  if (!ready.value || event.altKey || event.ctrlKey || event.metaKey) return
  const step = event.shiftKey ? 10 : 1
  switch (event.key) {
    case 'ArrowLeft': offset.value.x -= step; break
    case 'ArrowRight': offset.value.x += step; break
    case 'ArrowUp': offset.value.y -= step; break
    case 'ArrowDown': offset.value.y += step; break
    default: return
  }
  event.preventDefault()
  draw()
}

function start(event: PointerEvent) {
  if (!ready.value) return
  pointer = { x: event.clientX, y: event.clientY }
  canvas.value?.setPointerCapture(event.pointerId)
}
function move(event: PointerEvent) {
  if (!pointer || !canvas.value) return
  const scale = 256 / canvas.value.getBoundingClientRect().width
  offset.value.x += (event.clientX - pointer.x) * scale
  offset.value.y += (event.clientY - pointer.y) * scale
  pointer = { x: event.clientX, y: event.clientY }
  draw()
}
function stop() { pointer = undefined }
function confirm() {
  if (!ready.value || !canvas.value) return
  emit('confirm', canvas.value.toDataURL('image/jpeg', .86).split(',')[1] ?? '')
}
watch(zoom, draw)
onMounted(async () => {
  dialog.value?.showModal()
  try {
    bitmap = await createImageBitmap(props.file)
    if (bitmap.width * bitmap.height > 20_000_000) throw new Error('Choose an image smaller than 20 megapixels.')
    ready.value = true
    draw()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'The image could not be opened.'
  }
})
onUnmounted(() => bitmap?.close())
</script>

<template>
  <dialog ref="dialog" class="avatar-crop-dialog" aria-labelledby="crop-title" @cancel.prevent="emit('cancel')">
    <div class="avatar-crop-content"><h2 id="crop-title">Crop profile photo</h2><p id="crop-help">Drag or use the arrow keys to move the image. Hold Shift for larger steps. The saved avatar will be square.</p>
      <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
      <canvas ref="canvas" width="256" height="256" aria-label="Avatar crop preview"
        aria-describedby="crop-help" :tabindex="ready ? 0 : -1" @keydown="reposition" @pointerdown="start" @pointermove="move" @pointerup="stop" @pointercancel="stop"></canvas>
      <label>Zoom<input v-model.number="zoom" type="range" min="1" max="3" step="0.05" :disabled="!ready"></label>
      <div class="avatar-crop-actions"><button type="button" class="secondary" @click="emit('cancel')">Cancel</button><button type="button" class="primary" :disabled="!ready" @click="confirm">Use photo</button></div>
    </div>
  </dialog>
</template>
