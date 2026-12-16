<script setup lang="ts">
const question = defineModel<{ variable?: string | null; scale?: string; source?: string | null }>({ required: true })
</script>

<template>
  <div class="grid gap-2 sm:grid-cols-2">
    <label>Variable name <input v-model="question.variable" class="field" pattern="[A-Za-z][A-Za-z0-9_]{0,63}" placeholder="Automatically assigned if blank"></label>
    <label>Measurement scale <select v-model="question.scale" class="field">
      <option value="nominal">Nominal</option><option value="ordinal">Ordinal</option>
      <option value="interval">Interval</option><option value="ratio">Ratio</option>
    </select></label>
  </div>
  <button type="button" class="secondary justify-self-start" :disabled="!question.variable" @click="question.variable = null">Use automatic variable name</button>
  <label>Source (optional) <input v-model="question.source" class="field" maxlength="500"></label>
  <button type="button" class="secondary justify-self-start" :disabled="!question.source" @click="question.source = null">Clear source</button>
</template>
