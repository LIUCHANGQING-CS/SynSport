<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, shallowRef, watchEffect } from 'vue'
import type { Question } from './instrument'
import { contentBlocks, defaultPlacement, placementStyle, previewFileKind, webLink, type Material } from './questionMaterial'

const props = defineProps<{ question: Question; base: string; pending?: Map<string, File>; editor?: boolean }>()
const blocks = computed(() => contentBlocks(props.question))
const positioned = computed(() => props.editor || blocks.value.some(block => block.placement))
type Preview = Material & { src: string; local: boolean }
const localFiles = shallowRef(new Map<string, Preview>())
watchEffect(() => {
  const next = new Map<string, Preview>()
  for (const block of blocks.value) {
    if (block.kind !== 'file') continue
    const file = props.pending?.get(block.material_id)
    if (!file) continue
    const kind = previewFileKind(file.name)
    const existing = localFiles.value.get(block.material_id)
    const src = ['image', 'video', 'audio'].includes(kind) ? existing?.src ?? URL.createObjectURL(file) : ''
    next.set(block.material_id, { id: block.material_id, name: file.name, kind, src, local: true })
  }
  for (const [id, item] of localFiles.value) {
    if (!next.has(id) && item.src) URL.revokeObjectURL(item.src)
  }
  localFiles.value = next
})
onBeforeUnmount(() => {
  for (const item of localFiles.value.values()) if (item.src) URL.revokeObjectURL(item.src)
})
const files = computed(() => {
  const output = new Map(localFiles.value)
  for (const item of props.question.materials ?? []) output.set(item.id, { ...item, src: props.base + item.id, local: false })
  return output
})
const tiles = computed(() => {
  const entries = blocks.value.map((block, index) => {
    const file = block.kind === 'file' ? files.value.get(block.material_id) : undefined
    return { block, index, placement: block.placement ?? defaultPlacement(index), file,
      visual: file?.kind === 'image' || file?.kind === 'video' }
  })
  return positioned.value && !props.editor
    ? entries.sort((a, b) => a.placement.y - b.placement.y || a.placement.x - b.placement.x)
    : entries
})

const failedMedia = reactive(new Set<string>())
const dimensions = reactive(new Map<string, { width: number; height: number }>())
function recordDimensions(id: string, event: Event) {
  failedMedia.delete(id)
  const media = event.currentTarget
  const size = media instanceof HTMLImageElement ? { width: media.naturalWidth, height: media.naturalHeight }
    : media instanceof HTMLVideoElement ? { width: media.videoWidth, height: media.videoHeight } : undefined
  if (size?.width && size.height) dimensions.set(id, size)
}
function intrinsicStyle(id: string) {
  const size = dimensions.get(id)
  if (!size) return
  return { '--media-width': size.width + 'px', '--media-ratio': size.width / size.height }
}
</script>

<template>
  <section v-if="tiles.length || editor" :class="editor ? 'canvas-editor-content' : 'canvas-content mb-4 min-w-0'"
    :aria-label="editor ? undefined : 'Question materials'">
    <div :class="{ 'canvas-positioned': positioned, 'canvas-compact': question.canvas_layout === 'compact' }" class="canvas-layout">
    <div v-for="{ block, index, placement, file, visual } in tiles" :key="index" class="canvas-tile min-w-0"
      :style="positioned ? placementStyle(placement, index + 1) : undefined">
      <div class="canvas-tile-body" :class="{ 'canvas-visual-body': visual }" :inert="editor && !visual" :tabindex="positioned && !editor ? 0 : undefined">
        <p v-if="block.kind === 'text'" class="whitespace-pre-wrap break-words" dir="auto">{{ block.text }}</p>
        <figure v-else-if="block.kind === 'code'" class="min-w-0 rounded-control border border-rule bg-surface">
          <figcaption v-if="block.language" class="border-b border-rule px-3 py-2 text-sm font-semibold">{{ block.language }}</figcaption>
          <pre class="max-w-full overflow-x-auto p-3 text-sm" tabindex="0" dir="ltr"><code>{{ block.text }}</code></pre>
        </figure>
        <a v-else-if="block.kind === 'link' && webLink(block.url)" class="text-link inline-flex min-h-11 items-center break-all"
          :href="webLink(block.url)" target="_blank" rel="noopener noreferrer" dir="auto">
          {{ block.label || block.url }}<span class="sr-only"> (opens in a new tab)</span>
        </a>
        <template v-else-if="block.kind === 'file'">
          <figure v-if="file" class="min-w-0" :class="{ 'canvas-visual': visual }">
            <div v-if="visual" class="canvas-media-area">
              <div class="canvas-media-frame" :style="intrinsicStyle(file.id)">
                <p v-if="failedMedia.has(file.id)" class="absolute inset-x-0 bottom-0 z-10 bg-white p-1 text-sm text-red-800" role="status">Media could not load.</p>
                <img v-if="file.kind === 'image'" :src="file.src" :alt="block.label || file.name"
                  class="canvas-media" :loading="editor ? 'eager' : 'lazy'" :draggable="false"
                  @load="recordDimensions(file.id, $event)" @error="failedMedia.add(file.id)">
                <video v-else :src="file.src" :aria-label="block.label || file.name"
                  class="canvas-media" preload="metadata" :controls="!editor" playsinline
                  @loadedmetadata="recordDimensions(file.id, $event)" @error="failedMedia.add(file.id)"
                  @resize="recordDimensions(file.id, $event)">Your browser cannot play this video.</video>
                <slot v-if="editor" :index="index" :block="block" :visual="visual" />
              </div>
            </div>
            <audio v-if="file.kind === 'audio'" :src="file.src" :aria-label="block.label || file.name"
              class="mb-2 w-full max-w-lg" preload="none" controls>Your browser cannot play this audio.</audio>
            <p v-if="file.local && !(editor && visual)" class="canvas-pending-file text-sm text-muted">{{ block.label || file.name }} · Pending upload</p>
            <a v-else-if="!file.local && !(editor && visual)" class="canvas-file-link text-link inline-flex min-h-11 items-center break-all" :href="file.src"
              target="_blank" rel="noopener noreferrer">
              <span class="canvas-file-name">{{ file.kind === 'document' ? 'Download' : 'Open' }} {{ block.label || file.name }}</span>
              <span v-if="visual" class="canvas-file-short hidden">Open file<span class="sr-only"> {{ block.label || file.name }}</span></span>
              <span class="sr-only"> (opens in a new tab)</span>
            </a>
          </figure>
          <p v-else class="text-sm text-muted">File preview is available after saving.</p>
        </template>
      </div>
      <slot v-if="!visual" :index="index" :block="block" :visual="false" />
    </div>
    </div>
  </section>
</template>

<style scoped>
.canvas-content { container: question-canvas / inline-size; }
.canvas-layout { display: grid; gap: 1rem; }
.canvas-editor-content, .canvas-editor-content .canvas-layout { position: absolute; inset: 0; }
.canvas-editor-content .canvas-tile { position: absolute; }
.canvas-editor-content .canvas-tile, .canvas-positioned .canvas-tile {
  left: var(--block-x); top: var(--block-y); width: var(--block-width); height: var(--block-height); z-index: var(--block-order);
}
.canvas-editor-content .canvas-tile-body { height: 100%; overflow: auto; padding: .4rem; }
.canvas-editor-content .canvas-visual-body { padding: 0; overflow: visible; }
.canvas-media-frame { position: relative; width: min(100%, var(--media-width, 100%)); }
.canvas-media { display: block; width: 100%; height: auto; object-fit: contain; object-position: left top; }

/* Fit each asset inside its saved placement while keeping the selected frame
   at the size of the actual media, even for transparent and very narrow files. */
.canvas-editor-content .canvas-visual { height: 100%; display: grid; grid-template-rows: minmax(0, 1fr); }
.canvas-editor-content .canvas-media-area { container-type: size; }
.canvas-editor-content .canvas-media-frame,
.canvas-positioned .canvas-media-frame {
  width: min(100cqw, var(--media-width, 100cqw), calc(100cqh * var(--media-ratio, 2)));
  aspect-ratio: var(--media-ratio, 2);
}
.canvas-editor-content .canvas-media,
.canvas-positioned .canvas-media { height: 100%; max-height: none; }

@container question-canvas (width >= 38rem) {
  .canvas-content .canvas-positioned { position: relative; display: block; aspect-ratio: 4 / 3; }
  .canvas-content .canvas-compact { aspect-ratio: 32 / 23; }
  .canvas-content .canvas-positioned .canvas-tile { position: absolute; }
  .canvas-content .canvas-positioned .canvas-tile-body { overflow: auto; height: 100%; }
  .canvas-content .canvas-positioned .canvas-visual {
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    height: 100%;
  }
  .canvas-content .canvas-positioned .canvas-media-area { container-type: size; }
  .canvas-content .canvas-positioned .canvas-visual .canvas-file-link { min-height: 1.5rem; font-size: .875rem; }
  .canvas-content .canvas-positioned .canvas-visual :is(.canvas-file-name, .canvas-pending-file) { display: none; }
  .canvas-content .canvas-positioned .canvas-file-short { display: inline; }
}
@container question-canvas (width < 38rem) {
  .canvas-content .canvas-positioned .canvas-tile { width: auto; height: auto; }
  .canvas-content .canvas-positioned .canvas-media-frame { width: min(100%, var(--media-width, 100%)); aspect-ratio: auto; }
  .canvas-content .canvas-positioned .canvas-media { height: auto; }
}
</style>
