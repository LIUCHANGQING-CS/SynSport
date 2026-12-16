<script setup lang="ts">
import type { ParticipationPolicy } from '../instruments/experience'

const props = defineProps<{ policy: ParticipationPolicy; paper?: boolean }>()
const identified = defineModel<boolean>('identified', { required: true })
const values = defineModel<Record<string, string>>({ required: true })
function choose(value: boolean) {
  identified.value = value
  if (!value) values.value = {}
}
</script>

<template>
  <fieldset v-if="policy.mode !== 'anonymous'" class="my-4 grid gap-3 rounded-control border border-rule p-4">
    <legend class="px-2 font-semibold">{{ props.paper ? 'Recorded participation mode' : 'Participant identity' }}</legend>
    <div v-if="policy.mode === 'choice'" class="flex flex-wrap gap-x-5 gap-y-2">
      <label class="flex items-center gap-2"><input type="radio" name="participation-mode" :checked="!identified" @change="choose(false)"> Anonymous</label>
      <label class="flex items-center gap-2"><input type="radio" name="participation-mode" :checked="identified" @change="choose(true)"> Identified</label>
    </div>
    <template v-if="policy.mode === 'identified' || identified">
      <p class="text-sm text-muted">These required details are stored separately and linked to the response.</p>
      <div class="grid gap-3 sm:grid-cols-2">
        <label v-for="field in policy.fields" :key="field.key" dir="auto">{{ field.label }}
          <input class="field" v-model="values[field.key]" required :maxlength="policy.legacy && field.key === 'student_id' ? 64 : 120"
            :autocomplete="field.key === 'name' ? 'name' : 'off'">
        </label>
      </div>
    </template>
  </fieldset>
</template>
