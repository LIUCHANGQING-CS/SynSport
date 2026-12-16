<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import QuestionView from './QuestionView.vue'
import QuestionCountdown from './QuestionCountdown.vue'
import { useQuestionTimer } from './questionTimer'
import ParticipantProgress from '../collection/ParticipantProgress.vue'
import QuestionBackgroundSettings from './QuestionBackgroundSettings.vue'
import { useQuestionBackground } from './questionBackground'
import { appearanceStyle, type Experience } from './experience'
import QuestionMaterials from './QuestionMaterials.vue'
import type { Question, ResponseValue } from './instrument'
import { acceptedFiles, contentBlocks, defaultPlacement, fitPlacement, webLink, type ContentBlock, type Placement } from './questionMaterial'

const props = defineProps<{ base: string; pending: Map<string, File>; busy: boolean; experience: Experience; step: number; total: number }>()
const question = defineModel<Question>({ required: true })
const blocks = computed(() => contentBlocks(question.value))
const input = ref<HTMLInputElement>()
const preview = ref<HTMLDialogElement>()
const previewButton = ref<HTMLButtonElement>()
const previewOpen = ref(false)
const previewTimedOut = ref(false)
const { remaining: previewRemaining, expired: previewExpired } = useQuestionTimer(
  () => previewOpen.value ? props.step : null,
  () => question.value.time_limit_seconds,
  () => { previewTimedOut.value = true },
)
const { style: backgroundStyle, image } = useQuestionBackground(() => question.value.background, () => props.base, id => props.pending.get(id))
const stageStyle = computed(() => ({
  ...backgroundStyle.value,
  backgroundColor: 'var(--question-surface, white)',
  backgroundImage: 'linear-gradient(rgb(108 135 175 / 28%) 1px,transparent 1px),linear-gradient(90deg,rgb(108 135 175 / 28%) 1px,transparent 1px)' +
    (image.value ? ',var(--question-photo)' : ''),
  backgroundSize: '5% 5%, 5% 5%, cover',
  backgroundPosition: 'left top, left top, center',
}))

async function openPreview() {
  if (!preview.value || previewOpen.value) return
  answer.value = undefined
  previewTimedOut.value = false
  previewOpen.value = true
  await nextTick()
  preview.value?.showModal()
}

function closePreview() {
  previewOpen.value = false
  answer.value = undefined
  previewButton.value?.focus()
}
function fileName(id: string) {
  return props.pending.get(id)?.name ?? question.value.materials?.find(item => item.id === id)?.name ?? 'Unavailable file'
}
const answer = ref<ResponseValue>()
const error = ref('')
const stage = ref<HTMLElement>()
const selected = ref(0)
const dropActive = ref(false)
type Gesture = { index: number; pointer: number; resize: boolean; original: Placement; current: Placement; startX: number; startY: number }
const gesture = ref<Gesture>()
const sceneQuestion = computed(() => {
  if (!gesture.value) return question.value
  const { index, current } = gesture.value
  return { ...question.value, content_blocks: blocks.value.map((block, position) =>
    position === index ? { ...block, placement: current } : block) }
})
watch(() => blocks.value.length, length => { selected.value = Math.max(0, Math.min(selected.value, length - 1)) })
const fileCount = computed(() => blocks.value.filter(item => item.kind === 'file').length)
const blockLimit = 20
const fileLimit = 5
const palette = [{ kind: 'text', label: 'Text' }, { kind: 'link', label: 'Link' }, { kind: 'code', label: 'Code' }] as const
type InlineKind = typeof palette[number]['kind']
const typeKey = 'application/x-synsport-canvas-block'

function insert(items: ContentBlock[], point?: Pick<Placement, 'x' | 'y'>) {
  if (props.busy || blocks.value.length + items.length > blockLimit) return
  const next = blocks.value.map((block, index) => ({ ...block, placement: block.placement ?? defaultPlacement(index) }))
  selected.value = next.length
  for (const [offset, item] of items.entries()) {
    const position = defaultPlacement(next.length)
    const padding = offset * 4
    const placement = point ? { ...position, x: point.x + padding, y: point.y + padding } : position
    next.push({ ...item, placement: fitPlacement(placement) })
  }
  question.value = { ...question.value, content_blocks: next }
}

function add(kind: InlineKind, point?: Pick<Placement, 'x' | 'y'>) {
  if (blocks.value.length >= blockLimit) return
  const block: ContentBlock = kind === 'link' ? { kind, url: '', label: '' }
    : kind === 'code' ? { kind, text: '', language: '' } : { kind, text: '' }
  insert([block], point)
}

function currentPlacement(index: number) {
  return blocks.value[index]?.placement ?? defaultPlacement(index)
}

function place(index: number, placement: Placement) {
  question.value = { ...question.value, content_blocks: blocks.value.map((block, position) => ({
    ...block, placement: position === index ? fitPlacement(placement) : currentPlacement(position),
  })) }
}

function coordinate(clientX: number, clientY: number) {
  const rect = stage.value?.getBoundingClientRect()
  if (!rect?.width || !rect.height) return { x: 0, y: 0 }
  return { x: 100 * (clientX - rect.left) / rect.width, y: 100 * (clientY - rect.top) / rect.height }
}

function startGesture(event: PointerEvent, index: number, resize = false) {
  if (props.busy || event.button !== 0 || gesture.value) return
  selected.value = index
  stage.value?.setPointerCapture(event.pointerId)
  const { x, y } = coordinate(event.clientX, event.clientY)
  const original = currentPlacement(index)
  gesture.value = { index, pointer: event.pointerId, resize, original, current: original, startX: x, startY: y }
}

function updateGesture(event: PointerEvent) {
  const active = gesture.value
  if (!active || active.pointer !== event.pointerId) return
  const { x, y } = coordinate(event.clientX, event.clientY)
  const dx = x - active.startX
  const dy = y - active.startY
  const rect = active.original
  active.current = fitPlacement(active.resize
    ? { ...rect, width: Math.min(100 - rect.x, rect.width + dx), height: Math.min(100 - rect.y, rect.height + dy) }
    : { ...rect, x: rect.x + dx, y: rect.y + dy })
}

function endGesture(event: PointerEvent, commit: boolean) {
  const active = gesture.value
  if (!active || active.pointer !== event.pointerId) return
  if (commit && !props.busy) {
    updateGesture(event)
    if (['x', 'y', 'width', 'height'].some(key => active.original[key as keyof Placement] !== active.current[key as keyof Placement])) {
      place(active.index, active.current)
    }
  }
  gesture.value = undefined
}

const directions: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }
const dimensions = [['x', 'Left'], ['y', 'Top'], ['width', 'Width'], ['height', 'Height']] as const
function moveByKey(event: KeyboardEvent, index: number) {
  const direction = directions[event.key]
  if (!direction || props.busy) return
  event.preventDefault()
  const rect = currentPlacement(index)
  const [x, y] = direction
  const step = event.shiftKey ? 5 : 1
  place(index, { ...rect, x: rect.x + x * step, y: rect.y + y * step })
}

function changeDimension(event: Event, index: number, key: keyof Placement) {
  const input = event.target as HTMLInputElement
  const previous = currentPlacement(index)
  if (Number.isFinite(input.valueAsNumber)) place(index, { ...previous, [key]: input.valueAsNumber })
  input.value = String(currentPlacement(index)[key])
}

function changeLayer(index: number, target: number) {
  if (props.busy || target < 0 || target >= blocks.value.length) return
  const next = blocks.value.map((block, position) => ({ ...block, placement: currentPlacement(position) }))
  next.splice(target, 0, next.splice(index, 1)[0])
  question.value = { ...question.value, content_blocks: next }
  selected.value = target
}

function revealBlock(event: Event) {
  const field = event.target as HTMLElement
  const index = field.closest<HTMLElement>('[data-canvas-block]')?.dataset.canvasBlock
  if (index !== undefined) selected.value = Number(index)
}

function remove(index: number) {
  const block = blocks.value[index]
  if (props.busy || !block) return
  question.value = {
    ...question.value, content_blocks: blocks.value.filter((_, position) => position !== index),
    materials: block.kind === 'file' ? question.value.materials?.filter(item => item.id !== block.material_id) : question.value.materials,
  }
}

function addFiles(files: FileList, point?: Pick<Placement, 'x' | 'y'>) {
  if (props.busy || !files.length) return
  error.value = ''
  if (fileCount.value + files.length > fileLimit || blocks.value.length + files.length > blockLimit) {
    error.value = 'Each question supports up to 5 files and 20 content blocks.'
    return
  }
  const extensions = acceptedFiles.split(',')
  if (Array.from(files).some(file => !extensions.includes(file.name.slice(file.name.lastIndexOf('.')).toLowerCase()) || !file.size || file.size > 32 * 1024 * 1024)) {
    error.value = 'Choose a supported, non-empty file of 32 MB or less.'
    return
  }
  const items = Array.from(files, file => {
    const id = crypto.randomUUID().replaceAll('-', '')
    props.pending.set(id, file)
    return { kind: 'file' as const, material_id: id, label: '' }
  })
  insert(items, point)
}

function drag(event: DragEvent, value: string) {
  event.dataTransfer?.setData(typeKey, value)
}

function highlight(event: DragEvent) {
  const types = event.dataTransfer?.types ?? []
  if (props.busy || !types.some(type => [typeKey, 'Files', 'text/uri-list'].includes(type))) return
  event.preventDefault()
  dropActive.value = true
}

function drop(event: DragEvent) {
  dropActive.value = false
  const data = event.dataTransfer
  if (!data || props.busy) return
  const point = coordinate(event.clientX, event.clientY)
  const payload = data.getData(typeKey)
  if (payload === 'text' || payload === 'link' || payload === 'code') {
    add(payload, point)
  } else if (data.files.length) {
    addFiles(data.files, point)
  } else if (blocks.value.length < blockLimit) {
    const url = webLink(data.getData('text/uri-list').split(/\r?\n/).find(line => line.trim() && !line.startsWith('#')) ?? '')
    if (url) insert([{ kind: 'link', url, label: '' }], point)
  }
}

function editBlock(index: number, patch: Record<string, string>) {
  question.value = {
    ...question.value,
    content_blocks: blocks.value.map((block, position) => position === index ? { ...block, ...patch } : block),
  }
}
</script>

<template>
  <div class="min-w-0" @reveal-canvas-block="revealBlock">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h3 class="font-semibold">Question canvas</h3>
      <button ref="previewButton" class="secondary" type="button" aria-haspopup="dialog" @click="openPreview">Preview question</button>
    </div>
    <div class="my-3 flex flex-wrap gap-2" aria-label="Add canvas content">
      <button v-for="tool in palette" :key="tool.kind" class="secondary" type="button" :draggable="!busy && blocks.length < blockLimit"
        :disabled="busy || blocks.length >= blockLimit" @dragstart.stop="drag($event, tool.kind)" @click="add(tool.kind)">{{ tool.label }}</button>
      <button class="secondary" type="button" :disabled="busy || fileCount >= fileLimit || blocks.length >= blockLimit" @click="input?.click()">Upload files</button>
      <input ref="input" type="file" class="hidden" :accept="acceptedFiles" multiple
        @change="($event.target as HTMLInputElement).files && addFiles(($event.target as HTMLInputElement).files!); ($event.target as HTMLInputElement).value = ''">
    </div>
    <QuestionBackgroundSettings v-model="question.background" :pending="pending" :busy="busy" />
    <p v-if="error" role="alert" class="my-2 text-red-800">{{ error }}</p>
    <div ref="stage" class="relative isolate aspect-[32/23] w-full rounded-control border bg-white"
      :class="dropActive ? 'border-brand ring-2 ring-brand' : 'border-rule'"
      :style="stageStyle"
      role="group" aria-label="Question design canvas" @dragover.stop="highlight" @dragleave.self="dropActive = false" @drop.stop.prevent="drop"
      @pointermove="updateGesture" @pointerup="endGesture($event, true)" @pointercancel="endGesture($event, false)"
      @lostpointercapture="endGesture($event, false)">
      <div v-if="!blocks.length" class="pointer-events-none absolute inset-0 grid place-content-center p-4 text-center text-muted">
        <div class="rounded-control bg-white/95 px-3 py-2">
          <p class="font-semibold text-ink">Drop content anywhere on the canvas</p>
          <p class="text-sm">Images, videos, PDFs, audio, links, text and code</p>
        </div>
      </div>
      <QuestionMaterials :question="sceneQuestion" :base="base" :pending="pending" editor>
        <template #default="{ index, block, visual }">
          <button type="button" class="absolute inset-0 cursor-move touch-none text-start"
            :class="selected === index ? 'ring-2 ring-brand' : visual ? 'hover:ring-1 hover:ring-brand' : 'border border-rule hover:border-brand'"
            :aria-label="'Select and move ' + block.kind + ' block ' + (index + 1)" :aria-pressed="selected === index"
            :disabled="busy" @click="selected = index" @keydown="moveByKey($event, index)"
            @pointerdown="startGesture($event, index)">
            <span v-if="selected === index || !visual" class="absolute start-0 top-0 rounded-br-sm bg-brand px-1.5 py-0.5 text-xs font-semibold text-white">{{ index + 1 }}</span>
          </button>
          <button v-if="selected === index" type="button" aria-label="Drag to resize, or change width and height below"
            class="absolute bottom-0 end-0 size-7 touch-none cursor-nwse-resize rounded-tl-control bg-brand text-white" :disabled="busy"
            @pointerdown="startGesture($event, index, true)">↘</button>
        </template>
      </QuestionMaterials>
    </div>
    <div v-if="fileCount" class="mt-3 rounded-control border border-rule bg-white px-3">
      <h4 class="pt-2 text-sm font-semibold">Attached files</h4>
      <ul class="divide-y divide-rule">
        <template v-for="(block, index) in blocks" :key="index">
          <li v-if="block.kind === 'file'" class="flex flex-wrap items-center justify-between gap-2 py-2">
            <span class="break-all text-sm">{{ fileName(block.material_id) }}</span>
            <button class="secondary text-red-800" type="button" :disabled="busy" :aria-label="'Delete file ' + fileName(block.material_id)" @click="remove(index)">Delete file</button>
          </li>
        </template>
      </ul>
      <p class="border-t border-rule py-2 text-sm text-muted">File removals apply when you save the draft.</p>
    </div>
    <div v-if="blocks.length" class="mt-4 grid gap-3" aria-label="Canvas element properties">
      <label class="max-w-xs">Selected element
        <select v-model.number="selected" class="field">
          <option v-for="(block, index) in blocks" :key="index" :value="index">{{ index + 1 }}. {{ block.kind }}</option>
        </select>
      </label>
      <div v-for="(block, index) in blocks" v-show="selected === index" :key="index" :data-canvas-block="index"
        class="grid min-w-0 gap-3 rounded-control border border-rule bg-white p-3">
        <div class="flex flex-wrap gap-2">
          <button type="button" class="secondary" :disabled="busy || index === blocks.length - 1" @click="changeLayer(index, index + 1)">Bring forward</button>
          <button type="button" class="secondary" :disabled="busy || index === 0" @click="changeLayer(index, index - 1)">Send backward</button>
          <button v-if="block.kind !== 'file'" type="button" class="secondary" :disabled="busy" @click="remove(index)">Remove</button>
        </div>
        <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <label v-for="[key, label] in dimensions" :key="key">{{ label }} (%)
            <input class="field" type="number" :value="currentPlacement(index)[key]" @change="changeDimension($event, index, key)">
          </label>
        </div>
        <template v-if="block.kind === 'text' || block.kind === 'code'">
          <label v-if="block.kind === 'code'">Language label (optional)
            <input class="field" :value="block.language" maxlength="32" @input="editBlock(index, { language: ($event.target as HTMLInputElement).value })">
          </label>
          <label>{{ block.kind === 'code' ? 'Code snippet' : 'Text' }}
            <textarea class="field" :class="{ 'font-mono': block.kind === 'code' }" required maxlength="4000" :dir="block.kind === 'code' ? 'ltr' : 'auto'"
              :value="block.text" @input="editBlock(index, { text: ($event.target as HTMLTextAreaElement).value })"></textarea>
          </label>
        </template>
        <template v-else-if="block.kind === 'link'">
          <label>Web address
            <input class="field" type="url" dir="ltr" required maxlength="2048" pattern="https?://.+" :value="block.url"
              @input="editBlock(index, { url: ($event.target as HTMLInputElement).value })">
          </label>
          <label>Link text (optional)
            <input class="field" dir="auto" maxlength="200" :value="block.label" @input="editBlock(index, { label: ($event.target as HTMLInputElement).value })">
          </label>
        </template>
        <template v-else>
          <p class="break-all text-sm">{{ fileName(block.material_id) }}</p>
          <label>File description or alternative text (optional)
            <input class="field" dir="auto" maxlength="200" :value="block.label" @input="editBlock(index, { label: ($event.target as HTMLInputElement).value })">
          </label>
        </template>
      </div>
    </div>
    <p class="mt-2 text-sm text-muted">Drag to move, use the corner handle to resize, or enter exact positions below the canvas. Files upload when you save the draft.</p>
    <Teleport to="body">
      <dialog ref="preview" aria-label="Question preview"
        class="question-preview-dialog m-auto max-h-[calc(100dvh_-_2rem)] w-[calc(100%_-_2rem)] max-w-[45rem] overflow-auto rounded-control border border-rule bg-white p-0 text-ink"
        @close="closePreview" @click.self="preview?.close()">
        <div v-if="previewOpen" class="min-w-0">
          <header class="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b border-rule bg-white px-4 py-3">
            <div><h2 class="font-semibold">Question preview</h2><p class="text-sm text-muted">Try an answer here. Preview answers are discarded on close.</p></div>
            <button type="button" class="secondary" autofocus @click="preview?.close()">Close preview</button>
          </header>
          <div class="questionnaire-style p-3 sm:p-4" :style="appearanceStyle(experience)">
            <QuestionView :model-value="answer" @update:model-value="previewExpired() ? previewTimedOut = true : answer = $event" :question="{ ...question, canvas_layout: 'compact', title: question.title || 'Untitled question' }"
              :base="base" :pending="pending" :answer-locked="previewTimedOut">
              <template #progress>
                <ParticipantProgress :config="experience" :step="step" :total="total" label="Question" />
                <QuestionCountdown v-if="previewRemaining !== undefined" :remaining="previewRemaining" />
                <p v-if="previewTimedOut" role="status" class="mb-3">Time expired.</p>
              </template>
            </QuestionView>
          </div>
        </div>
      </dialog>
    </Teleport>
  </div>
</template>
