<script setup lang="ts">
import { computed, ref } from 'vue'
import QRCode from 'qrcode'
import { instrumentLink, type InstrumentType } from '../workspace/workspace'

const props = defineProps<{ slug: string; type?: InstrumentType }>()
const url = computed(() => new URL(instrumentLink(props.slug, props.type), location.origin).href)
const image = ref('')
const message = ref('')
async function generate() {
  if (image.value) return
  try {
    image.value = await QRCode.toDataURL(url.value, { width: 300, margin: 3 })
  } catch {
    message.value = 'The QR code could not be generated. The link is still available.'
  }
}
async function copyLink() {
  try {
    await navigator.clipboard.writeText(url.value)
    message.value = 'Link copied.'
  } catch {
    message.value = 'Select and copy the link manually.'
  }
}
</script>

<template>
  <details class="mt-4" @toggle="($event.target as HTMLDetailsElement).open && generate()">
    <summary class="text-link">Share link and QR code</summary>
    <div class="mt-2 grid max-w-lg gap-2">
      <label>Public link <input class="field" :value="url" readonly></label>
      <button type="button" class="secondary justify-self-start" @click="copyLink">Copy link</button>
      <img v-if="image" :src="image" alt="QR code for the public link" width="220" height="220">
      <a v-if="image" class="text-link justify-self-start" :href="image" :download="slug + '-qr.png'">Download QR code</a>
      <p v-if="message" role="status" class="text-muted">{{ message }}</p>
    </div>
  </details>
</template>
