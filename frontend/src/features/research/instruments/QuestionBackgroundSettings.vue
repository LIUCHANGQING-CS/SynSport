<script setup lang="ts">
import { ref } from 'vue'
import { backgroundFileTypes, backgroundPalettes, type QuestionBackground } from './questionBackground'

const props = defineProps<{ busy: boolean; pending: Map<string, File> }>()
const background = defineModel<QuestionBackground | null | undefined>({ required: true })
const input = ref<HTMLInputElement>()
const error = ref('')
function upload(event: Event) {
  const field = event.target as HTMLInputElement
  const file = field.files?.[0]
  field.value = ''
  error.value = ''
  if (!file) return
  const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
  if (!backgroundFileTypes.split(',').includes(extension) || file.size < 1 || file.size > 32 * 1024 * 1024) {
    error.value = 'Choose a PNG, JPEG or WebP image of 32 MB or less.'
    return
  }
  const id = crypto.randomUUID().replaceAll('-', '')
  props.pending.set(id, file)
  background.value = { kind: 'image', material_id: id }
}
</script>

<template>
  <fieldset class="mb-3 grid min-w-0 gap-2 rounded-control border border-rule px-3 pb-3">
    <legend class="px-1 text-sm font-semibold">Question background</legend>
    <div class="flex flex-wrap items-center gap-2">
      <button type="button" class="secondary" :disabled="busy" :aria-pressed="!background" @click="background = null">Use survey theme</button>
      <button v-for="(palette, key) in backgroundPalettes" :key="key" type="button" class="secondary inline-flex items-center gap-1.5"
        :disabled="busy" :aria-pressed="background?.kind === 'preset' && background.palette === key"
        @click="background = { kind: 'preset', palette: key }">
        <span aria-hidden="true" class="size-4 rounded-sm border border-rule" :style="{ backgroundColor: palette.surface }"></span>{{ palette.label }}
      </button>
      <label class="flex min-h-11 items-center gap-2 p-1 text-sm">Custom color
        <input type="color" class="size-9 cursor-pointer" :value="background?.kind === 'color' ? background.color : '#edf5ff'" :disabled="busy"
          @input="background = { kind: 'color', color: ($event.target as HTMLInputElement).value }">
      </label>
      <button type="button" class="secondary" :disabled="busy" @click="input?.click()">
        {{ background?.kind === 'image' ? 'Replace background image' : 'Upload background image' }}
      </button>
      <input ref="input" class="hidden" type="file" :accept="backgroundFileTypes" @change="upload">
    </div>
    <p v-if="background?.kind === 'image'" class="text-sm text-muted">Image background<span v-if="pending.has(background.material_id)"> · Uploads when you save</span>.</p>
    <p v-if="error" role="alert" class="text-sm text-red-800">{{ error }}</p>
  </fieldset>
</template>
