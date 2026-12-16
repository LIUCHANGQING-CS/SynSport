<script setup lang="ts">
import { computed } from 'vue'
import { appearanceDefaults, fontOptions, paletteReadable, type Experience } from './experience'

const experience = defineModel<Experience>({ required: true })
const appearance = computed(() => experience.value.appearance ?? appearanceDefaults())
</script>

<template>
  <div class="grid content-start gap-3">
    <label>Body font
      <select v-model="experience.font" class="field">
        <option v-for="(label, value) in fontOptions" :key="value" :value="value">{{ label }}</option>
      </select>
    </label>
    <button v-if="!experience.appearance" type="button" class="secondary justify-self-start"
      @click="experience.appearance = appearanceDefaults()">Customise appearance</button>
    <template v-else>
      <label>Heading font
        <select v-model="experience.appearance.heading_font" class="field">
          <option value="inherit">Same as body</option>
          <option v-for="(label, value) in fontOptions" :key="value" :value="value">{{ label }}</option>
        </select>
      </label>
      <label>Text size
        <select v-model="experience.appearance.text_size" class="field">
          <option value="standard">Standard</option><option value="large">Large</option><option value="extra_large">Extra large</option>
        </select>
      </label>
      <label>Spacing
        <select v-model="experience.appearance.spacing" class="field">
          <option value="compact">Compact</option><option value="standard">Standard</option><option value="relaxed">Relaxed</option>
        </select>
      </label>
      <label>Corner style
        <select v-model="experience.appearance.corners" class="field">
          <option value="square">Square</option><option value="soft">Soft</option><option value="rounded">Rounded</option>
        </select>
      </label>
      <label>Colour palette
        <select v-model="experience.appearance.palette" class="field">
          <option value="preset">Use theme colours</option><option value="custom">Custom colours</option>
        </select>
      </label>
      <div v-if="experience.appearance.palette === 'custom'" class="flex flex-wrap gap-4">
        <label>Accent <input v-model="experience.appearance.accent" type="color" class="mt-1 block size-11"></label>
        <label>Background <input v-model="experience.appearance.surface" type="color" class="mt-1 block size-11"></label>
        <label>Text <input v-model="experience.appearance.ink" type="color" class="mt-1 block size-11"></label>
      </div>
      <p v-if="!paletteReadable(appearance)" role="alert" class="text-sm text-red-800">These colours do not meet the 4.5:1 contrast requirement. Preview is using the theme colours.</p>
      <button type="button" class="secondary justify-self-start" @click="experience.appearance = null">Reset appearance</button>
    </template>
  </div>
</template>
