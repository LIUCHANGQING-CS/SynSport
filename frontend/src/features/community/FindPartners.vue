<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CalendarDays, LayoutGrid, List, MessageCircle, Search, Target, Users } from 'lucide-vue-next'
import { api, errorText, label, sports, skills, weekdays, type Profile } from '../sports/sportsApi'

type Partner = { account_code: string; profile: Profile; profile_visible: boolean; can_message: boolean; availability_overlap: boolean; match: { score: number } | null }
const sport = ref(''), skill = ref(''), weekday = ref(''), period = ref(''), query = ref(''), availableOnly = ref(false)
const applied = ref({ sport: '', skill: '', weekday: '', period: '', query: '', availableOnly: false })
const people = ref<Partner[]>([]), loading = ref(true), error = ref(''), sort = ref('match'), view = ref<'grid' | 'list'>('grid')
let request = 0
const filtered = computed(() => [...people.value].sort((a, b) => {
  if (sort.value === 'name') return a.profile.display_name.localeCompare(b.profile.display_name)
  if (sort.value === 'availability') return Number(b.availability_overlap) - Number(a.availability_overlap) || a.profile.display_name.localeCompare(b.profile.display_name)
  return (b.match?.score ?? -1) - (a.match?.score ?? -1) || a.profile.display_name.localeCompare(b.profile.display_name)
}))
function initials(name: string) { return name.trim().split(/\s+/).map(part => part[0]).slice(0, 2).join('').toUpperCase() || '?' }
function availability(profile: Profile) {
  if (!profile.share_availability || !profile.availability.length) return 'Availability not shared'
  const days = [...new Set(profile.availability.map(slot => slot.weekday))].sort()
  return 'Available: ' + days.map(day => weekdays[day]?.slice(0, 3)).join(', ')
}
async function load() {
  const current = ++request
  loading.value = true; error.value = ''
  try {
    const params = new URLSearchParams()
    const values = applied.value
    if (values.sport) params.set('sport', values.sport)
    if (values.skill) params.set('skill', values.skill)
    if (values.weekday) params.set('weekday', values.weekday)
    if (values.period) params.set('period', values.period)
    if (values.query) params.set('q', values.query)
    if (values.availableOnly) params.set('available_only', 'true')
    const result = await api<{ people: Partner[] }>('community/partners?' + params)
    if (current === request) people.value = result.people
  } catch (cause) { if (current === request) error.value = errorText(cause) }
  finally { if (current === request) loading.value = false }
}
function search() { applied.value = { sport: sport.value, skill: skill.value, weekday: weekday.value, period: period.value, query: query.value.trim(), availableOnly: availableOnly.value }; void load() }
function reset() { sport.value = ''; skill.value = ''; weekday.value = ''; period.value = ''; query.value = ''; availableOnly.value = false; search() }
onMounted(load)</script>

<template>
  <div class="partners-page">
    <p class="partners-subtitle">Connect with UTM students who share the same sports interests, skill level and availability.</p>
    <form class="partners-filters" @submit.prevent="search">
      <div class="partners-fields">
        <label>Sport<select v-model="sport"><option value="">All Sports</option><option v-for="item in sports" :key="item" :value="item">{{ label(item) }}</option></select></label>
        <label>Skill level<select v-model="skill"><option value="">Any Skill Level</option><option v-for="item in skills" :key="item" :value="item">{{ label(item) }}</option></select></label>
        <label>Availability<span class="partners-availability"><select v-model="weekday" aria-label="Available day"><option value="">Any day</option><option v-for="(day, index) in weekdays" :key="day" :value="String(index)">{{ day }}</option></select><select v-model="period" aria-label="Available time"><option value="">Any time</option><option value="morning">Morning</option><option value="afternoon">Afternoon</option><option value="evening">Evening</option></select></span></label>
        <label>Name or member ID<input v-model="query" maxlength="80" placeholder="Search members"></label>
      </div>
      <div class="partners-actions"><div><button class="partners-search" type="submit"><Search :size="16" /> Search</button><button type="button" class="partners-reset" @click="reset">Reset</button></div><label class="partners-toggle"><input v-model="availableOnly" type="checkbox" @change="search"><span>Show only available partners</span></label></div>
    </form>
    <div class="partners-toolbar"><strong>{{ loading ? 'Finding partners…' : `Found ${filtered.length} ${filtered.length === 1 ? 'partner' : 'partners'}` }}</strong><div><label>Sort by: <select v-model="sort"><option value="match">Best Match</option><option value="name">Name</option><option value="availability">Availability</option></select></label><div class="partners-view" role="group" aria-label="Partner view"><button type="button" :aria-pressed="view === 'grid'" aria-label="Grid view" @click="view = 'grid'"><LayoutGrid :size="18" /></button><button type="button" :aria-pressed="view === 'list'" aria-label="List view" @click="view = 'list'"><List :size="18" /></button></div></div></div>
    <p v-if="loading" class="partners-state" role="status">Loading visible members…</p>
    <div v-else-if="error" class="partners-state partners-error" role="alert">{{ error }} <button type="button" @click="load">Try again</button></div>
    <div v-else-if="!filtered.length" class="partners-state"><Users :size="24" /><strong>No matching partners found</strong><span>Try broader filters, or check back when more members share their profile.</span><button type="button" @click="reset">Reset filters</button></div>
    <ul v-else class="partners-results" :class="view === 'list' ? 'partners-results-list' : ''">
      <li v-for="person in filtered" :key="person.account_code" class="partner-card">
        <div class="partner-top"><span class="partner-avatar"><img v-if="person.profile.avatar_url" :src="person.profile.avatar_url" alt=""><span v-else>{{ initials(person.profile.display_name) }}</span></span><div class="partner-identity"><strong>{{ person.profile.display_name }}</strong><small>{{ person.account_code }}</small></div><span class="partner-match"><Target :size="14" />{{ person.match ? `${person.match.score}% Match` : 'Score unavailable' }}</span></div>
        <div class="partner-details"><p><span v-if="person.profile.preferences.length" class="partner-preferences"><span v-for="preference in person.profile.preferences" :key="preference.sport">{{ label(preference.sport) }} · {{ label(preference.skill) }}</span></span><span v-else>{{ person.profile_visible ? 'Sports interests not added' : 'Sports interests private' }}</span></p><p><CalendarDays :size="15" /> {{ availability(person.profile) }}</p><p v-if="person.availability_overlap" class="partner-overlap">Your availability overlaps</p></div>
        <a v-if="person.can_message" class="partner-message" :href="'/messages?with='+encodeURIComponent(person.account_code)"><MessageCircle :size="16" /> Message</a><span v-else class="partner-message partner-message-disabled">Messages unavailable</span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.partners-page{min-width:0}.partners-subtitle{margin:.15rem 0 1.45rem;color:#54635c}.partners-filters{background:#fff;border:1px solid #dce5df;border-radius:14px;padding:1.15rem;box-shadow:0 6px 24px #173d2910}.partners-fields{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem}.partners-fields label{display:grid;gap:.45rem;font-size:.86rem;font-weight:700;color:#1c2821}.partners-fields select,.partners-fields input{width:100%;min-width:0;border:1px solid #cad5ce;border-radius:7px;background:#fff;padding:.65rem .7rem;color:#1e2b25;font:inherit;font-weight:500}.partners-availability{display:grid;grid-template-columns:1fr 1fr;gap:.35rem;min-width:0}.partners-actions,.partners-toolbar,.partners-toolbar>div,.partners-view{display:flex;align-items:center;justify-content:space-between;gap:.7rem}.partners-actions{margin-top:1rem}.partners-actions>div{display:flex;gap:.5rem}.partners-actions button,.partners-view button,.partners-state button{cursor:pointer}.partners-search,.partners-reset{display:inline-flex;align-items:center;justify-content:center;gap:.4rem;min-height:39px;border-radius:6px;padding:.5rem 1rem;font-weight:700}.partners-search{background:#007d5d;color:#fff!important;border:1px solid #007d5d}.partners-reset{background:#fff;border:1px solid #70a896;color:#173e34!important}.partners-toggle{display:flex;align-items:center;gap:.5rem;font-size:.85rem;white-space:nowrap}.partners-toggle input{accent-color:#00835f;width:18px;height:18px}.partners-toolbar{margin:1.25rem 0 .7rem}.partners-toolbar strong{font-size:.9rem}.partners-toolbar label{font-size:.85rem;white-space:nowrap}.partners-toolbar select{border:0;background:transparent;color:#18372c;font-weight:700;padding:.35rem}.partners-view{gap:0;border:1px solid #dce5df;border-radius:6px;overflow:hidden}.partners-view button{display:grid;place-items:center;width:36px;height:34px;border:0;background:#fff;color:#40514a}.partners-view button[aria-pressed=true]{background:#007d5d;color:#fff}.partners-results{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem;list-style:none;padding:0;margin:0}.partner-card{display:flex;flex-direction:column;min-width:0;padding:1rem;background:#fff;border:1px solid #dce5df;border-radius:13px;box-shadow:0 4px 15px #183d2810}.partner-top{display:flex;align-items:center;gap:.65rem;min-width:0;flex-wrap:wrap}.partner-avatar{display:grid;place-items:center;flex:none;width:47px;height:47px;overflow:hidden;border-radius:50%;background:#dcefe8;color:#0a6046;font-weight:800}.partner-avatar img{width:100%;height:100%;object-fit:cover}.partner-identity{min-width:90px;flex:1}.partner-identity strong,.partner-identity small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.partner-identity strong{font-size:.94rem}.partner-identity small{font-size:.76rem;color:#64726a}.partner-match{display:inline-flex;align-items:center;gap:.25rem;flex:none;background:#e7f4eb;color:#126141;border-radius:999px;padding:.3rem .45rem;font-size:.69rem;font-weight:700;white-space:nowrap}.partner-details{display:grid;gap:.45rem;margin:1rem 0;min-height:65px;font-size:.82rem}.partner-details p{display:flex;align-items:start;gap:.35rem;margin:0;color:#43534a}.partner-details svg{flex:none}.partner-preferences{display:flex;flex-wrap:wrap;gap:.25rem}.partner-preferences span{background:#f3f6f4;border-radius:5px;padding:.12rem .35rem}.partner-overlap{color:#067b58!important;font-weight:700}.partner-message{display:flex;align-items:center;justify-content:center;gap:.4rem;margin-top:auto;min-height:38px;border:1px solid #008061;border-radius:6px;color:#006b4e!important;text-decoration:none;font-weight:700;font-size:.84rem}.partner-message:hover{background:#edf8f3}.partner-message-disabled{color:#69766f!important;border-color:#dae2dc;background:#f8faf9}.partners-state{display:flex;flex-direction:column;align-items:center;gap:.5rem;padding:2.5rem;text-align:center;border:1px dashed #cbdcd3;border-radius:12px;color:#56665c}.partners-state button{margin-top:.5rem;border:1px solid #008061;border-radius:6px;background:#fff;padding:.5rem .8rem;color:#007456}.partners-error{color:#9c2f2f;border-color:#dbb2b2}.partners-results-list{grid-template-columns:1fr}.partners-results-list .partner-card{display:grid;grid-template-columns:minmax(260px,1fr) minmax(230px,1fr) 150px;align-items:center;gap:1rem}.partners-results-list .partner-details{margin:0;min-height:0}.partners-results-list .partner-message{margin:0}@media(max-width:1450px){.partners-results{grid-template-columns:repeat(2,minmax(0,1fr))}.partners-results-list{grid-template-columns:1fr}}@media(max-width:950px){.partners-fields{grid-template-columns:repeat(2,minmax(0,1fr))}.partners-results-list .partner-card{grid-template-columns:1fr}}@media(max-width:650px){.partners-fields,.partners-results{grid-template-columns:1fr}.partners-actions{align-items:flex-start;flex-direction:column}.partners-toolbar{align-items:flex-start;gap:.4rem;flex-wrap:wrap}.partners-toolbar>div{width:100%}.partner-details{min-height:0}}
</style>
