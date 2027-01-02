<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  AlertCircle,
  CalendarClock,
  Check,
  CheckCircle2,
  Eye,
  Lock,
  Mail,
  Phone,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  Trophy,
  Upload,
  UserRound,
} from 'lucide-vue-next'
import AvatarCropper from '../account/AvatarCropper.vue'
import { api, errorText, label, skills, sports, weekdays, type Profile, type Sport } from './sportsApi'

const emit = defineEmits<{ profileChanged: [] }>()

const blankProfile = (): Profile => ({
  display_name: '',
  visibility: 'private',
  share_availability: false,
  contact_email: '',
  contact_phone: '',
  share_contact: false,
  avatar_url: null,
  preferences: [],
  availability: [],
})

const profile = ref<Profile>(blankProfile())
const cropFile = ref<File>()
const pendingAvatar = ref('')
const avatarInput = ref<HTMLInputElement>()
const avatarPreview = computed(() =>
  pendingAvatar.value ? 'data:image/jpeg;base64,' + pendingAvatar.value : profile.value.avatar_url,
)
const loading = ref(true)
const saving = ref(false)
const ready = ref(false)
const hasProfile = ref(false)
const error = ref('')
const message = ref('')
const selectedCount = computed(() => profile.value.preferences.length)

const completenessItems = computed(() => [
  { key: 'name', label: 'Display name', done: Boolean(profile.value.display_name.trim()) },
  { key: 'sports', label: 'Sports selected', done: profile.value.preferences.length > 0 },
  { key: 'availability', label: 'Availability added', done: profile.value.availability.length > 0 },
])
const completedSteps = computed(() => completenessItems.value.filter(item => item.done).length)

function preferenceFor(sport: Sport) {
  return profile.value.preferences.find(item => item.sport === sport)
}

function toggleSport(sport: Sport, enabled: boolean) {
  error.value = ''
  if (enabled && !profile.value.preferences.some(item => item.sport === sport)) {
    profile.value.preferences.push({ sport, skill: 'beginner' })
  }
  if (!enabled) {
    profile.value.preferences = profile.value.preferences.filter(item => item.sport !== sport)
  }
}

function setVisibility() {
  if (profile.value.visibility === 'private') {
    profile.value.share_availability = false
    profile.value.share_contact = false
  }
}

function chooseAvatar(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  error.value = ''
  if (!file) return
  if (!['image/png', 'image/jpeg'].includes(file.type) || !/\.(png|jpe?g)$/i.test(file.name)) {
    error.value = 'Choose a PNG or JPG photo.'
  } else if (file.size > 8 * 1024 * 1024) {
    error.value = 'Choose a photo no larger than 8 MB.'
  } else {
    cropFile.value = file
  }
  if (avatarInput.value) avatarInput.value.value = ''
}

function finishCrop(data: string) {
  pendingAvatar.value = data
  cropFile.value = undefined
  message.value = 'Photo ready. Save your profile to upload it.'
}

async function removeAvatar() {
  pendingAvatar.value = ''
  if (!profile.value.avatar_url) return
  saving.value = true
  error.value = ''
  try {
    await api('sports/profiles/me/avatar', 'DELETE')
    profile.value.avatar_url = null
    emit('profileChanged')
    message.value = 'Profile photo removed.'
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    saving.value = false
  }
}

function addSlot() {
  const unusedDay = weekdays.findIndex((_, index) => !profile.value.availability.some(slot => slot.weekday === index))
  profile.value.availability.push({ weekday: unusedDay < 0 ? 0 : unusedDay, start: '18:00', end: '19:00' })
  error.value = ''
}

function scheduleError() {
  const slots = [...profile.value.availability].sort((a, b) => a.weekday - b.weekday || a.start.localeCompare(b.start))
  for (const slot of slots) {
    if (slot.start >= slot.end) return `${weekdays[slot.weekday]}: end time must be after start time.`
  }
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
    profile.value = result.profile ?? blankProfile()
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
    emit('profileChanged')
    if (pendingAvatar.value) {
      await api('sports/profiles/me/avatar', 'PUT', { data: pendingAvatar.value })
      pendingAvatar.value = ''
      profile.value.avatar_url = '/api/sports/profiles/me/avatar?v=' + Date.now()
      emit('profileChanged')
    }
    message.value = 'Your sports profile has been saved.'
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    saving.value = false
  }
}

onMounted(load)</script>

<template>
  <section class="prof-page" aria-labelledby="profile-heading">
    <header class="prof-header">
      <div>
        <p class="console-eyebrow">My account / Sports profile</p>
        <h1 id="profile-heading">Sports profile</h1>
        <p class="prof-subtitle">Choose your sports, set when you can play, and control what other members see.</p>
      </div>
      <div v-if="ready" class="prof-completeness">
        <span class="prof-comp-label">
          <Sparkles :size="13" aria-hidden="true" />
          Profile setup · {{ completedSteps }}/{{ completenessItems.length }}
        </span>
        <div class="prof-comp-pills">
          <span v-for="item in completenessItems" :key="item.key" :class="{ 'is-done': item.done }">
            <Check v-if="item.done" :size="11" aria-hidden="true" />
            {{ item.label }}
          </span>
        </div>
      </div>
    </header>

    <p v-if="loading" role="status" class="prof-loading">Loading your sports profile…</p>

    <div v-if="error" class="prof-alert is-error" role="alert">
      <AlertCircle :size="17" aria-hidden="true" />
      <span>{{ error }}</span>
      <button v-if="!ready" type="button" @click="load">Try again</button>
    </div>

    <div v-if="message" class="prof-alert is-success" role="status">
      <CheckCircle2 :size="17" aria-hidden="true" />
      <span>{{ message }}</span>
    </div>

    <form v-if="ready" class="prof-form" @submit.prevent="save">
      <p v-if="!hasProfile" class="prof-onboarding">
        <ShieldCheck :size="16" aria-hidden="true" />
        Your profile is empty. Add a display name and save to appear in partner discovery and unlock the Ready to play milestone.
      </p>

      
      <section class="prof-card" :aria-disabled="saving">
        <header class="prof-card-head">
          <span class="prof-card-icon" aria-hidden="true"><UserRound :size="18" /></span>
          <div class="prof-card-titles">
            <h2>Identity &amp; privacy</h2>
            <p>How you appear to verified UTM members across sessions and partner search.</p>
          </div>
          <span class="prof-vis-pill" :class="profile.visibility === 'members' ? 'is-public' : 'is-private'">
            <Eye v-if="profile.visibility === 'members'" :size="12" aria-hidden="true" />
            <Lock v-else :size="12" aria-hidden="true" />
            {{ profile.visibility === 'members' ? 'Visible to members' : 'Only me' }}
          </span>
        </header>

        <fieldset :disabled="saving" class="prof-fieldset">
          <div class="prof-avatar-row">
            <div class="prof-avatar-circle">
              <img v-if="avatarPreview" :src="avatarPreview" alt="Your profile photo">
              <span v-else aria-hidden="true">{{ profile.display_name.trim().slice(0, 1).toUpperCase() || 'S' }}</span>
            </div>
            <div class="prof-avatar-copy">
              <strong>Profile photo</strong>
              <p>Upload a PNG or JPG (max 8 MB), then crop it to a square before saving.</p>
              <div class="prof-avatar-actions">
                <label class="prof-btn-secondary prof-picker">
                  <Upload :size="14" aria-hidden="true" />
                  <span>{{ avatarPreview ? 'Change photo' : 'Choose photo' }}</span>
                  <input ref="avatarInput" type="file" accept=".png,.jpg,.jpeg,image/png,image/jpeg" @change="chooseAvatar">
                </label>
                <button v-if="avatarPreview" type="button" class="prof-btn-ghost" @click="removeAvatar">
                  Remove photo
                </button>
              </div>
            </div>
          </div>

          <div class="prof-grid-2">
            <label class="prof-field">
              <span>Display name</span>
              <input
                v-model.trim="profile.display_name"
                required
                minlength="1"
                maxlength="80"
                autocomplete="nickname"
                placeholder="How players will know you"
              >
            </label>
            <label class="prof-field">
              <span>Who can view your profile?</span>
              <select v-model="profile.visibility" @change="setVisibility">
                <option value="private">Only me</option>
                <option value="members">Verified UTM members</option>
              </select>
            </label>
          </div>

          <div class="prof-sub-divider"></div>

          <div class="prof-sub-head">
            <h3>Contact details <span class="prof-opt-tag">Optional</span></h3>
            <p>Stored privately with your account. Other members only see these if you explicitly enable sharing below.</p>
          </div>

          <div class="prof-grid-2">
            <label class="prof-field">
              <span><Mail :size="13" aria-hidden="true" /> Contact email</span>
              <input
                v-model.trim="profile.contact_email"
                type="email"
                maxlength="254"
                autocomplete="email"
                placeholder="name@example.com"
              >
            </label>
            <label class="prof-field">
              <span><Phone :size="13" aria-hidden="true" /> Phone number</span>
              <input
                v-model.trim="profile.contact_phone"
                type="tel"
                maxlength="32"
                autocomplete="tel"
                placeholder="+60 …"
              >
            </label>
          </div>

          <div class="prof-toggles">
            <label class="prof-toggle-card" :class="{ 'is-disabled': profile.visibility === 'private', 'is-checked': profile.share_availability }">
              <input v-model="profile.share_availability" type="checkbox" :disabled="profile.visibility === 'private'">
              <div>
                <strong>Share weekly availability</strong>
                <small>
                  {{ profile.visibility === 'private' ? 'Switch visibility to Verified UTM members to enable sharing.' : 'Let members who can view your profile see when you are free to play.' }}
                </small>
              </div>
            </label>
            <label class="prof-toggle-card" :class="{ 'is-disabled': profile.visibility === 'private', 'is-checked': profile.share_contact }">
              <input v-model="profile.share_contact" type="checkbox" :disabled="profile.visibility === 'private'">
              <div>
                <strong>Share contact details</strong>
                <small>
                  {{ profile.visibility === 'private' ? 'Switch visibility to Verified UTM members to enable sharing.' : 'Display your email and phone number on your member profile.' }}
                </small>
              </div>
            </label>
          </div>
        </fieldset>
      </section>

      
      <section class="prof-card">
        <header class="prof-card-head">
          <span class="prof-card-icon tone-amber" aria-hidden="true"><Trophy :size="18" /></span>
          <div class="prof-card-titles">
            <h2>Sports &amp; skill levels</h2>
            <p>Select every sport you play and set your skill level so session matching can rank games for you.</p>
          </div>
          <span class="prof-count-pill" role="status">
            {{ selectedCount }} selected
          </span>
        </header>

        <fieldset :disabled="saving" class="prof-fieldset">
          <div class="prof-sports-grid">
            <div
              v-for="sport in sports"
              :key="sport"
              class="prof-sport-tile"
              :class="{ 'is-selected': Boolean(preferenceFor(sport)) }"
            >
              <label class="prof-sport-check">
                <input
                  type="checkbox"
                  :checked="Boolean(preferenceFor(sport))"
                  @change="toggleSport(sport, ($event.target as HTMLInputElement).checked)"
                >
                <span class="prof-sport-name">{{ label(sport) }}</span>
              </label>

              <div
                v-if="preferenceFor(sport)"
                class="prof-skill-seg"
                role="group"
                :aria-label="`${label(sport)} skill level`"
              >
                <button
                  v-for="skill in skills"
                  :key="skill"
                  type="button"
                  :aria-pressed="preferenceFor(sport)?.skill === skill"
                  @click="preferenceFor(sport)!.skill = skill"
                >
                  {{ skill }}
                </button>
              </div>
            </div>
          </div>
        </fieldset>
      </section>

      
      <section class="prof-card">
        <header class="prof-card-head">
          <span class="prof-card-icon tone-teal" aria-hidden="true"><CalendarClock :size="18" /></span>
          <div class="prof-card-titles">
            <h2>Weekly availability</h2>
            <p>Add days and local time slots in Malaysia time (MYT). Slots on the same day cannot overlap.</p>
          </div>
          <button
            type="button"
            class="prof-btn-secondary"
            :disabled="saving || profile.availability.length >= 28"
            @click="addSlot"
          >
            <Plus :size="14" aria-hidden="true" />
            <span>Add time slot</span>
          </button>
        </header>

        <fieldset :disabled="saving" class="prof-fieldset">
          <div v-if="!profile.availability.length" class="prof-empty-slots">
            <CalendarClock :size="20" aria-hidden="true" />
            <strong>No availability added yet</strong>
            <p>Add your usual free windows so compatible sessions and partners stand out.</p>
          </div>

          <div v-else class="prof-slot-list">
            <div v-for="(slot, index) in profile.availability" :key="index" class="prof-slot-row">
              <label class="prof-field is-compact">
                <span>Day</span>
                <select v-model="slot.weekday" :aria-label="`Day for time slot ${index + 1}`">
                  <option v-for="(day, number) in weekdays" :key="day" :value="number">{{ day }}</option>
                </select>
              </label>
              <label class="prof-field is-compact">
                <span>Start (MYT)</span>
                <input v-model="slot.start" type="time" :aria-label="`Start time for slot ${index + 1}`" required>
              </label>
              <label class="prof-field is-compact">
                <span>End (MYT)</span>
                <input v-model="slot.end" type="time" :aria-label="`End time for slot ${index + 1}`" required>
              </label>
              <button
                type="button"
                class="prof-slot-remove"
                :aria-label="`Remove time slot ${index + 1}`"
                title="Remove time slot"
                @click="profile.availability.splice(index, 1)"
              >
                <Trash2 :size="16" aria-hidden="true" />
              </button>
            </div>
          </div>
        </fieldset>
      </section>

      
      <div class="prof-save-bar">
        <span class="prof-save-note">
          <ShieldCheck :size="14" aria-hidden="true" />
          Changes take effect immediately after saving.
        </span>
        <button type="submit" class="prof-btn-primary" :disabled="saving">
          {{ saving ? 'Saving…' : 'Save profile' }}
        </button>
      </div>
    </form>

    <AvatarCropper v-if="cropFile" :file="cropFile" @confirm="finishCrop" @cancel="cropFile = undefined" />
  </section>
</template>

<style scoped>
.prof-page {
  width: 100%;
  max-width: 60rem;
  margin-inline: auto;
  color: #14231c;
}

.prof-header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 1.25rem;
  padding-bottom: 1.35rem;
  border-bottom: 1px solid #e1e8e4;
}

.prof-header h1 {
  margin-top: 0.3rem;
  color: #12211a;
  font-size: clamp(1.75rem, 2.8vw, 2.2rem);
  font-weight: 800;
  letter-spacing: -0.03em;
}

.prof-subtitle {
  margin-top: 0.3rem;
  max-width: 34rem;
  color: #5c6e64;
  font-size: 0.9rem;
}

.prof-completeness {
  display: grid;
  gap: 0.45rem;
  padding: 0.7rem 0.95rem;
  border: 1px solid #dfe8e2;
  border-radius: 0.75rem;
  background: #f8fbf9;
}

.prof-comp-label {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  color: #06744f;
  font-size: 0.72rem;
  font-weight: 700;
}

.prof-comp-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}

.prof-comp-pills span {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  padding: 0.14rem 0.48rem;
  border-radius: 999px;
  background: #ebefed;
  color: #63736a;
  font-size: 0.68rem;
  font-weight: 600;
}

.prof-comp-pills span.is-done {
  background: #dff3e9;
  color: #056343;
}

.prof-loading {
  padding: 2.5rem 0;
  color: #607168;
  font-size: 0.88rem;
}

.prof-alert {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  border-radius: 0.65rem;
  font-size: 0.83rem;
  font-weight: 550;
}

.prof-alert.is-error {
  border: 1px solid #ecc6bc;
  background: #fff4f1;
  color: #8f311d;
}

.prof-alert.is-success {
  border: 1px solid #b9e0cc;
  background: #f0faf4;
  color: #075f42;
}

.prof-alert button {
  margin-left: auto;
  font-weight: 700;
  text-decoration: underline;
}

.prof-form {
  display: grid;
  gap: 1.15rem;
  padding-top: 1.25rem;
}

.prof-onboarding {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.8rem 1rem;
  border: 1px solid #cce3d7;
  border-radius: 0.75rem;
  background: #f1f9f5;
  color: #165942;
  font-size: 0.82rem;
  line-height: 1.45;
}

.prof-onboarding svg {
  flex: none;
  color: #06744f;
}

.prof-card {
  border: 1px solid #e1e8e4;
  border-radius: 0.9rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
  overflow: hidden;
}

.prof-card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.85rem;
  padding: 1.1rem 1.35rem;
  border-bottom: 1px solid #eef2ef;
  background: #fcfdfc;
}

.prof-card-icon {
  display: grid;
  width: 2.3rem;
  height: 2.3rem;
  flex: none;
  place-items: center;
  border-radius: 0.6rem;
  background: #e8f4ee;
  color: #06744f;
}

.prof-card-icon.tone-amber {
  background: #fef5e2;
  color: #b45309;
}

.prof-card-icon.tone-teal {
  background: #e6f4f2;
  color: #0d6f67;
}

.prof-card-titles {
  flex: 1;
  min-width: 12rem;
}

.prof-card-titles h2 {
  color: #13221b;
  font-size: 0.98rem;
  font-weight: 750;
  letter-spacing: -0.015em;
}

.prof-card-titles p {
  margin-top: 0.14rem;
  color: #63736a;
  font-size: 0.78rem;
}

.prof-vis-pill,
.prof-count-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  flex: none;
  padding: 0.24rem 0.62rem;
  border-radius: 999px;
  font-size: 0.71rem;
  font-weight: 650;
}

.prof-vis-pill.is-private {
  background: #f0f3f1;
  color: #53635b;
}

.prof-vis-pill.is-public {
  background: #dff3e9;
  color: #056343;
}

.prof-count-pill {
  background: #eef4f1;
  color: #214f3d;
  font-variant-numeric: tabular-nums;
}

.prof-fieldset {
  display: grid;
  gap: 1.15rem;
  min-width: 0;
  padding: 1.3rem 1.35rem;
  border: 0;
  margin: 0;
}

.prof-avatar-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 1.15rem;
}

.prof-avatar-circle {
  display: grid;
  width: 4.75rem;
  height: 4.75rem;
  flex: none;
  place-items: center;
  overflow: hidden;
  border: 2px solid #d5e5dc;
  border-radius: 999px;
  background: #e6f4ee;
  color: #066345;
  font-size: 1.55rem;
  font-weight: 800;
}

.prof-avatar-circle img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.prof-avatar-copy {
  display: grid;
  gap: 0.22rem;
  flex: 1;
  min-width: 13rem;
}

.prof-avatar-copy strong {
  color: #16241d;
  font-size: 0.88rem;
  font-weight: 700;
}

.prof-avatar-copy p {
  color: #67776e;
  font-size: 0.77rem;
}

.prof-avatar-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.35rem;
}

.prof-picker {
  position: relative;
  overflow: hidden;
  cursor: pointer;
}

.prof-picker input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.prof-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

.prof-field {
  display: grid;
  gap: 0.4rem;
  min-width: 0;
}

.prof-field > span {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  color: #25382e;
  font-size: 0.8rem;
  font-weight: 650;
}

.prof-field input,
.prof-field select {
  width: 100%;
  min-width: 0;
  height: 2.5rem;
  padding: 0 0.75rem;
  border: 1px solid #d5dfd9;
  border-radius: 0.55rem;
  background: #ffffff;
  color: #13221b;
  font: inherit;
  font-size: 0.85rem;
  outline: none;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.prof-field input:focus,
.prof-field select:focus {
  border-color: #0b7b56;
  box-shadow: 0 0 0 3px rgb(11 123 86 / 10%);
}

.prof-field.is-compact input,
.prof-field.is-compact select {
  height: 2.3rem;
  font-size: 0.82rem;
}

.prof-sub-divider {
  height: 1px;
  background: #edf2ef;
}

.prof-sub-head h3 {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  color: #16261f;
  font-size: 0.88rem;
  font-weight: 700;
}

.prof-sub-head p {
  margin-top: 0.15rem;
  color: #67776e;
  font-size: 0.76rem;
}

.prof-opt-tag {
  padding: 0.08rem 0.42rem;
  border-radius: 999px;
  background: #f1f4f2;
  color: #63736a;
  font-size: 0.65rem;
  font-weight: 650;
}

.prof-toggles {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

.prof-toggle-card {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  padding: 0.85rem 0.95rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.7rem;
  background: #fafcfb;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.prof-toggle-card.is-checked {
  border-color: #b7decb;
  background: #f3faf6;
}

.prof-toggle-card.is-disabled {
  opacity: 0.62;
  cursor: not-allowed;
}

.prof-toggle-card input {
  margin-top: 0.15rem;
  width: 1rem;
  height: 1rem;
  flex: none;
  accent-color: #06744f;
}

.prof-toggle-card div {
  display: grid;
  gap: 0.16rem;
}

.prof-toggle-card strong {
  color: #15251d;
  font-size: 0.81rem;
  font-weight: 650;
}

.prof-toggle-card small {
  color: #64746b;
  font-size: 0.73rem;
  line-height: 1.4;
}

.prof-sports-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

.prof-sport-tile {
  display: grid;
  gap: 0.7rem;
  padding: 0.9rem 1rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.75rem;
  background: #fafcfb;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.prof-sport-tile.is-selected {
  border-color: #9ad1b6;
  background: #f3faf6;
}

.prof-sport-check {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  cursor: pointer;
}

.prof-sport-check input {
  width: 1.05rem;
  height: 1.05rem;
  accent-color: #06744f;
}

.prof-sport-name {
  color: #15251d;
  font-size: 0.88rem;
  font-weight: 650;
  text-transform: capitalize;
}

.prof-skill-seg {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.2rem;
  padding: 0.2rem;
  border-radius: 0.5rem;
  background: #e4efe9;
}

.prof-skill-seg button {
  height: 1.8rem;
  border-radius: 0.38rem;
  color: #466154;
  font-size: 0.72rem;
  font-weight: 600;
  text-transform: capitalize;
  transition: background-color 0.12s ease, color 0.12s ease, box-shadow 0.12s ease;
}

.prof-skill-seg button[aria-pressed='true'] {
  background: #ffffff;
  color: #056343;
  font-weight: 700;
  box-shadow: 0 1px 2px rgb(16 32 24 / 10%);
}

.prof-empty-slots {
  display: grid;
  justify-items: center;
  gap: 0.3rem;
  padding: 2rem 1rem;
  border: 1px dashed #cfdcd5;
  border-radius: 0.75rem;
  background: #fafcfb;
  text-align: center;
  color: #6b7b72;
}

.prof-empty-slots strong {
  color: #1d3027;
  font-size: 0.85rem;
  font-weight: 650;
}

.prof-empty-slots p {
  font-size: 0.77rem;
}

.prof-slot-list {
  display: grid;
  gap: 0.65rem;
}

.prof-slot-row {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr) minmax(0, 1fr) auto;
  align-items: end;
  gap: 0.7rem;
  padding: 0.8rem 0.9rem;
  border: 1px solid #e3eae6;
  border-radius: 0.7rem;
  background: #fafcfb;
}

.prof-slot-remove {
  display: grid;
  width: 2.3rem;
  height: 2.3rem;
  place-items: center;
  border: 1px solid #e1e8e4;
  border-radius: 0.5rem;
  background: #ffffff;
  color: #7b8a82;
  transition: border-color 0.15s ease, color 0.15s ease, background-color 0.15s ease;
}

.prof-slot-remove:hover {
  border-color: #eabfb4;
  background: #fff4f1;
  color: #a63420;
}

.prof-btn-primary,
.prof-btn-secondary,
.prof-btn-ghost {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  height: 2.35rem;
  padding: 0 1rem;
  border-radius: 0.55rem;
  font-size: 0.8rem;
  font-weight: 650;
  white-space: nowrap;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.prof-btn-primary {
  height: 2.5rem;
  padding: 0 1.4rem;
  background: #06744f;
  color: #ffffff;
}

.prof-btn-primary:hover:not(:disabled) {
  background: #055f41;
}

.prof-btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.prof-btn-secondary {
  border: 1px solid #d2ded7;
  background: #ffffff;
  color: #1c3227;
}

.prof-btn-secondary:hover:not(:disabled) {
  border-color: #b4c8bc;
  background: #f2f7f4;
}

.prof-btn-secondary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.prof-btn-ghost {
  color: #8f311d;
  font-weight: 600;
}

.prof-btn-ghost:hover {
  background: #fff2ee;
}

.prof-save-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.9rem 1.25rem;
  border: 1px solid #d5e2da;
  border-radius: 0.8rem;
  background: #ffffff;
  box-shadow: 0 2px 10px rgb(15 41 28 / 5%);
}

.prof-save-note {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  color: #5b6d63;
  font-size: 0.77rem;
}

.prof-save-note svg {
  color: #06744f;
}

@media (max-width: 720px) {
  .prof-grid-2,
  .prof-toggles,
  .prof-sports-grid {
    grid-template-columns: 1fr;
  }
  .prof-slot-row {
    grid-template-columns: 1fr 1fr;
  }
  .prof-slot-row .prof-field:first-child {
    grid-column: 1 / -1;
  }
  .prof-slot-remove {
    grid-column: 1 / -1;
    width: 100%;
  }
}
</style>
