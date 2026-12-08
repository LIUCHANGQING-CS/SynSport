<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, errorText, label, skills, sports, weekdays, type Profile, type Sport } from './sportsApi'

const profile = ref<Profile>({ display_name: '', visibility: 'private', share_availability: false, preferences: [], availability: [] })
const loading = ref(true)
const saving = ref(false)
const ready = ref(false)
const hasProfile = ref(false)
const error = ref('')
const message = ref('')
const selectedCount = computed(() => profile.value.preferences.length)

function toggleSport(sport: Sport, enabled: boolean) {
  error.value = ''
  if (enabled && !profile.value.preferences.some(item => item.sport === sport)) profile.value.preferences.push({ sport, skill: 'beginner' })
  if (!enabled) profile.value.preferences = profile.value.preferences.filter(item => item.sport !== sport)
}
function setVisibility() {
  if (profile.value.visibility === 'private') profile.value.share_availability = false
}
function addSlot() {
  const unusedDay = weekdays.findIndex((_, index) => !profile.value.availability.some(slot => slot.weekday === index))
  profile.value.availability.push({ weekday: unusedDay < 0 ? 0 : unusedDay, start: '18:00', end: '19:00' })
  error.value = ''
}
function scheduleError() {
  const slots = [...profile.value.availability].sort((a, b) => a.weekday - b.weekday || a.start.localeCompare(b.start))
  for (const slot of slots) if (slot.start >= slot.end) return `${weekdays[slot.weekday]}: end time must be after start time.`
  for (let index = 1; index < slots.length; index++) {
    if (slots[index - 1].weekday === slots[index].weekday && slots[index - 1].end > slots[index].start) {
      return `${weekdays[slots[index].weekday]} has overlapping time slots.`
    }
  }
  return ''
}
async function load() {
  loading.value = true
  error.value = ''
  try {
    const result = await api<{ profile: Profile | null }>('sports/profiles/me')
    hasProfile.value = !!result.profile
    profile.value = result.profile ?? { display_name: '', visibility: 'private', share_availability: false, preferences: [], availability: [] }
    ready.value = true
  } catch (cause) {
    ready.value = false
    error.value = errorText(cause)
  } finally {
    loading.value = false
  }
}
async function save() {
  error.value = scheduleError()
  message.value = ''
  if (error.value) return
  saving.value = true
  try {
    const result = await api<{ profile: Profile }>('sports/profiles/me', 'PUT', profile.value)
    profile.value = result.profile
    hasProfile.value = true
    message.value = 'Your sports profile has been saved.'
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    saving.value = false
  }
}
onMounted(load)
</script>

<template>
  <section class="mx-auto w-full max-w-5xl text-[#17211e]" aria-labelledby="profile-heading">
    <div class="border-b border-[#c9d2ca] pb-6">
      <p class="text-xs font-bold uppercase tracking-[.12em] text-[#306f66]">My account / Sports profile</p>
      <h1 id="profile-heading" class="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Sports profile</h1>
      <p class="mt-2 max-w-2xl text-[#52615a]">Choose your sports, set when you can play, and control what other members see.</p>
    </div>
    <p v-if="loading" role="status" class="py-8 text-[#52615a]">Loading your sports profile…</p>
    <div v-if="error" class="notice notice-error mt-5" role="alert">
      <p>{{ error }}</p>
      <button v-if="!ready" type="button" class="text-link mt-2" @click="load">Try again</button>
    </div>
    <p v-if="message" class="notice notice-success mt-5" role="status">{{ message }}</p>
    <form v-if="ready" class="grid gap-6 py-6" @submit.prevent="save">
      <p v-if="!hasProfile" class="border-l-2 border-[#208f7f] bg-[#e5efea] px-4 py-3 text-sm text-[#345c50]">Your profile is empty. Add a display name to create it.</p>
      <fieldset :disabled="saving" class="min-w-0 border border-[#c9d2ca] bg-[#f8f7f3] p-4 sm:p-6">
        <legend class="px-2 text-lg font-bold">Profile and privacy</legend>
        <div class="grid gap-5 md:grid-cols-2">
          <label class="block font-semibold">Display name
            <input v-model.trim="profile.display_name" class="field mt-2" required minlength="1" maxlength="80" autocomplete="nickname" placeholder="How players will know you">
          </label>
          <label class="block font-semibold">Who can view your profile?
            <select v-model="profile.visibility" class="field mt-2" @change="setVisibility">
              <option value="private">Only me</option>
              <option value="members">Verified UTM members</option>
            </select>
          </label>
        </div>
        <label class="mt-5 flex items-start gap-3 text-sm leading-6">
          <input v-model="profile.share_availability" type="checkbox" class="mt-1.5" :disabled="profile.visibility === 'private'">
          Share my weekly availability with members who can view my profile
        </label>
        <p class="mt-2 text-sm text-[#52615a]">Your availability stays private unless you enable member visibility and sharing.</p>
      </fieldset>

      <fieldset :disabled="saving" class="min-w-0 border border-[#c9d2ca] bg-[#f8f7f3] p-4 sm:p-6">
        <legend class="px-2 text-lg font-bold">Sports and skill levels</legend>
        <p class="mb-5 text-sm text-[#52615a]">Select any sports you play. You can set a different skill level for each one.</p>
        <div class="grid gap-px border border-[#c9d2ca] bg-[#c9d2ca] sm:grid-cols-2">
          <div v-for="sport in sports" :key="sport" class="min-w-0 bg-[#f8f7f3] p-4">
            <label class="flex min-h-8 items-center gap-3 font-semibold">
              <input type="checkbox" :checked="profile.preferences.some(item => item.sport === sport)"
                @change="toggleSport(sport, ($event.target as HTMLInputElement).checked)">
              {{ label(sport) }}
            </label>
            <template v-for="preference in profile.preferences" :key="preference.sport">
              <label v-if="preference.sport === sport" class="mt-3 block text-sm text-[#46574e]">Skill level
                <select v-model="preference.skill" class="field mt-1 capitalize" :aria-label="`${label(sport)} skill level`">
                  <option v-for="skill in skills" :key="skill" :value="skill">{{ skill }}</option>
                </select>
              </label>
            </template>
          </div>
        </div>
        <p class="mt-3 text-sm text-[#52615a]" role="status">{{ selectedCount ? `${selectedCount} ${selectedCount === 1 ? 'sport' : 'sports'} selected` : 'No sports selected yet.' }}</p>
      </fieldset>

      <fieldset :disabled="saving" class="min-w-0 border border-[#c9d2ca] bg-[#f8f7f3] p-4 sm:p-6">
        <legend class="px-2 text-lg font-bold">Weekly availability</legend>
        <p class="mb-4 text-sm text-[#52615a]">Add days and local time slots in Malaysia time (MYT). Time slots on the same day cannot overlap.</p>
        <p v-if="!profile.availability.length" class="border border-dashed border-[#b9c9c0] px-4 py-5 text-sm text-[#52615a]">No availability added. Your schedule stays private until you choose to share it.</p>
        <div v-for="(slot, index) in profile.availability" :key="index" class="mb-3 grid items-end gap-3 border-b border-[#d7dfd8] pb-3 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1fr)_auto]">
          <label class="block text-sm font-semibold">Day
            <select v-model="slot.weekday" class="field mt-1" :aria-label="`Day for time slot ${index + 1}`">
              <option v-for="(day, number) in weekdays" :key="day" :value="number">{{ day }}</option>
            </select>
          </label>
          <label class="block text-sm font-semibold">Start
            <input v-model="slot.start" type="time" class="field mt-1" :aria-label="`Start time for slot ${index + 1}`" required>
          </label>
          <label class="block text-sm font-semibold">End
            <input v-model="slot.end" type="time" class="field mt-1" :aria-label="`End time for slot ${index + 1}`" required>
          </label>
          <button type="button" class="secondary min-h-11" :aria-label="`Remove time slot ${index + 1}`" @click="profile.availability.splice(index, 1)">Remove</button>
        </div>
        <button type="button" class="secondary mt-2" :disabled="profile.availability.length >= 28" @click="addSlot">Add time slot</button>
      </fieldset>
      <div class="flex items-center justify-end border-t border-[#c9d2ca] pt-5">
        <button class="primary min-w-36" :disabled="saving">{{ saving ? 'Saving…' : 'Save profile' }}</button>
      </div>
    </form>
  </section>
</template>
