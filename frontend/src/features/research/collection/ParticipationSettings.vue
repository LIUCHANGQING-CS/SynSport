<script setup lang="ts">
import { computed } from 'vue'
import { participationPolicy, type Experience, type ParticipationMode } from '../instruments/experience'

const experience = defineModel<Experience>({ required: true })
const policy = computed(() => participationPolicy(experience.value))
const choices = [
  { mode: 'anonymous', label: 'Anonymous only', description: 'Save answers without collecting identity fields.' },
  { mode: 'identified', label: 'Identified only', description: 'Require the identity details configured below.' },
  { mode: 'choice', label: 'Allow both', description: 'Let each participant choose whether to provide identity details.' },
] as const

function changeMode(mode: ParticipationMode) {
  const fields = policy.value.fields
  experience.value = {
    ...experience.value, participation_mode: mode, allow_identified: mode !== 'anonymous',
    allow_anonymous_withdrawal: mode !== 'identified' && experience.value.allow_anonymous_withdrawal,
    identity_fields: mode === 'anonymous' ? [] : fields.length ? fields : [{ key: 'name', label: 'Name' }],
  }
}
function updateFields(fields: typeof policy.value.fields) {
  experience.value = { ...experience.value, participation_mode: policy.value.mode, identity_fields: fields }
}
function addField() {
  updateFields([...policy.value.fields, { key: 'field_' + crypto.randomUUID().replaceAll('-', ''), label: '' }])
}
</script>

<template>
  <fieldset class="grid gap-3 border-t border-rule pt-4">
    <legend class="pe-2 font-semibold">Participant identity</legend>
    <div class="grid gap-2 md:grid-cols-3">
      <label v-for="option in choices" :key="option.mode"
        class="flex cursor-pointer items-start gap-2 rounded-control border p-3 hover:bg-surface"
        :class="policy.mode === option.mode ? 'border-brand bg-surface' : 'border-rule'">
        <input class="mt-1" type="radio" name="builder-participation" :value="option.mode"
          :checked="policy.mode === option.mode" @change="changeMode(option.mode)">
        <span><strong class="block">{{ option.label }}</strong><span class="text-sm text-muted">{{ option.description }}</span></span>
      </label>
    </div>
    <div v-if="policy.mode !== 'anonymous'" class="grid max-w-xl gap-3">
      <p class="text-sm text-muted">All fields below are required for identified responses. Explain why you collect these details, who can access them, and when they will be deleted in the participant information.</p>
      <div v-for="(field, index) in policy.fields" :key="field.key" class="flex flex-wrap items-end gap-2">
        <label class="min-w-36 flex-1">Identity field {{ index + 1 }}
          <input class="field" :value="field.label" required maxlength="80" pattern=".*\S.*"
            placeholder="e.g. Name or student ID" @input="updateFields(policy.fields.map((item, position) => position === index ? { ...item, label: ($event.target as HTMLInputElement).value } : item))">
        </label>
        <button v-if="policy.fields.length > 1" class="secondary" type="button" :aria-label="'Remove identity field ' + (index + 1)"
          @click="updateFields(policy.fields.filter((_, position) => position !== index))">Remove</button>
      </div>
      <button class="secondary justify-self-start" type="button" :disabled="policy.fields.length >= 8" @click="addField">Add identity field</button>
    </div>
  </fieldset>
</template>
