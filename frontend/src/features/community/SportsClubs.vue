<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ChevronRight, CircleHelp, Plus, Search, Users, X } from 'lucide-vue-next'
import { api, errorText, label, sports } from '../sports/sportsApi'

type Club = { id: number; name: string; sport: string; description: string; members: number; owner_code: string; owned: boolean; joined: boolean; member_codes?: string[] }
const sportIcon: Record<string,string> = { badminton:'🏸', basketball:'🏀', football:'⚽', volleyball:'🏐', 'table-tennis':'🏓', running:'🏃', tennis:'🎾' }
const clubs = ref<Club[]>([]), loading = ref(true), busy = ref(false), error = ref(''), notice = ref(''), detailError = ref(''), detailLoading = ref(false)
const sport = ref(''), search = ref(''), showForm = ref(false), showHelp = ref(false), selected = ref<Club | null>(null)
const editing = ref<number | null>(null)
const form = ref({ name:'', sport:'badminton', description:'' })
const shown = computed(() => clubs.value.filter(item => (!sport.value || item.sport === sport.value) && (!search.value.trim() || item.name.toLocaleLowerCase().includes(search.value.trim().toLocaleLowerCase()))))
async function load() {
  loading.value = true; error.value = ''
  try { clubs.value = (await api<{ clubs: Club[] }>('community/clubs')).clubs }
  catch (cause) { error.value = errorText(cause) }
  finally { loading.value = false }
}
async function save() {
  busy.value = true; error.value = ''; notice.value = ''
  try {
    await api(editing.value === null ? 'community/clubs' : `community/clubs/${editing.value}`, editing.value === null ? 'POST' : 'PUT', form.value)
    notice.value = editing.value === null ? 'Club created.' : 'Club updated.'
    showForm.value = false; editing.value = null; form.value = { name:'', sport:'badminton', description:'' }
    selected.value = null
    await load()
  } catch (cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}
async function membership(item: Club) {
  busy.value = true; error.value = ''
  try { await api(`community/clubs/${item.id}/join`, item.joined ? 'DELETE' : 'POST'); await load(); await openClub(item) }
  catch (cause) { detailError.value = errorText(cause) }
  finally { busy.value = false }
}
async function openClub(item: Club) {
  selected.value = item; detailError.value = ''
  detailLoading.value = true
  try { selected.value = await api<Club>(`community/clubs/${item.id}`) }
  catch (cause) { detailError.value = errorText(cause) }
  finally { detailLoading.value = false }
}
function edit(item: Club) { form.value = { name:item.name, sport:item.sport, description:item.description }; editing.value = item.id; showForm.value = true; selected.value = null }
function resetForm() { showForm.value = false; editing.value = null; form.value = { name:'', sport:'badminton', description:'' } }
onMounted(load)</script>

<template>
  <div class="clubs-page">
    <section class="club-create-banner"><div class="club-create-icon"><Users :size="26" /></div><div><h2>Create a sports club</h2><p>Start your own club, build a community, and organise activities with other students.</p></div><div class="club-create-actions"><button type="button" class="club-primary" @click="showForm = true; showHelp = false"><Plus :size="19" /> Create Club</button><button type="button" class="club-secondary" @click="showHelp = !showHelp"><CircleHelp :size="17" /> Learn More</button></div></section>
    <p v-if="showHelp" class="club-help">Clubs let members organise around a sport. Owners can edit their club; other members can join or leave. Session scheduling remains in My Sessions.</p>
    <form v-if="showForm" class="club-form" @submit.prevent="save"><div class="club-form-heading"><h2>{{ editing === null ? 'Create a sports club' : 'Edit sports club' }}</h2><button type="button" aria-label="Close club form" @click="resetForm"><X :size="18" /></button></div><div class="club-form-fields"><label>Club name<input v-model.trim="form.name" required minlength="2" maxlength="120"></label><label>Sport<select v-model="form.sport"><option v-for="item in sports" :key="item" :value="item">{{ label(item) }}</option></select></label><label class="club-description">Description<textarea v-model.trim="form.description" maxlength="500" rows="3"></textarea></label></div><div class="club-form-actions"><button class="club-primary" :disabled="busy" type="submit">{{ editing === null ? 'Create club' : 'Save changes' }}</button><button class="club-secondary" type="button" @click="resetForm">Cancel</button></div></form>
    <p v-if="error" class="club-error" role="alert">{{ error }} <button type="button" @click="load">Retry</button></p><p v-if="notice" class="club-notice" role="status">{{ notice }}</p>
    <div class="club-discover-heading"><h2>Discover clubs</h2><div class="club-filters"><label class="sr-only" for="club-sport-filter">Filter by sport</label><select id="club-sport-filter" v-model="sport"><option value="">All Sports</option><option v-for="item in sports" :key="item" :value="item">{{ label(item) }}</option></select><label class="club-search"><Search :size="17" /><input v-model="search" type="search" placeholder="Search club name" aria-label="Search club name"></label><button v-if="sport || search" type="button" class="club-clear" @click="sport = ''; search = ''">Reset filters</button></div></div>
    <p v-if="loading" class="club-state" role="status">Loading clubs…</p>
    <div v-else-if="!shown.length && !error" class="club-state"><strong>{{ clubs.length ? 'No matching clubs' : 'No clubs yet' }}</strong><span>{{ clubs.length ? 'Try another sport or search term.' : 'Create the first club for your sport.' }}</span><button v-if="sport || search" type="button" @click="sport = ''; search = ''">Reset filters</button><button v-else type="button" @click="showForm = true">Create a club</button></div>
    <template v-else-if="shown.length"><ul class="club-grid"><li v-for="item in shown" :key="item.id" class="club-card"><div class="club-card-main"><div class="club-sport-visual" :class="'club-sport-'+item.sport" aria-hidden="true">{{ sportIcon[item.sport] ?? '🏅' }}</div><div class="club-card-copy"><div class="club-card-title"><h3>{{ item.name }}</h3></div><div class="club-card-meta"><span class="club-sport-tag">{{ label(item.sport) }}</span><span class="club-members"><Users :size="15" /> {{ item.members }} {{ item.members === 1 ? 'member' : 'members' }}</span></div><p>{{ item.description || 'No description yet.' }}</p></div></div><button type="button" class="club-view" @click="openClub(item)"><Users :size="18" /> View Club <ChevronRight :size="16" /></button></li></ul></template>
    <div v-if="selected" class="club-modal-backdrop" @click.self="selected = null"><section class="club-modal" role="dialog" aria-modal="true" :aria-label="selected.name"><button class="club-modal-close" type="button" aria-label="Close club details" @click="selected = null"><X :size="20" /></button><div class="club-modal-icon" aria-hidden="true">{{ sportIcon[selected.sport] ?? '🏅' }}</div><h2>{{ selected.name }}</h2><p class="club-modal-meta">{{ label(selected.sport) }} · {{ selected.members }} {{ selected.members === 1 ? 'member' : 'members' }}</p><p>{{ selected.description }}</p><p v-if="detailLoading" role="status">Loading club details…</p><p v-if="detailError" class="club-error" role="alert">{{ detailError }}</p><template v-else-if="!detailLoading && !detailError"><p>Organiser: {{ selected.owner_code }}</p><p>Membership: {{ selected.owned ? 'Organiser' : selected.joined ? 'Joined' : 'Not joined' }}</p><div class="club-modal-members"><h3>Members</h3><p v-if="!selected.member_codes?.length">No members listed.</p><ul v-else><li v-for="code in selected.member_codes" :key="code">{{ code }}</li></ul></div><div class="club-modal-members"><h3>Club activities</h3><p>Club-linked activities are not available in the current system.</p></div><div class="club-modal-actions"><button v-if="selected.owned" type="button" class="club-primary" @click="edit(selected)">Manage club</button><button v-else type="button" class="club-primary" :disabled="busy" @click="membership(selected)">{{ selected.joined ? 'Leave club' : 'Join club' }}</button></div></template></section></div>
  </div>
</template>

<style scoped>
.clubs-page{padding-top:1rem}.clubs-subtitle{margin:0 0 1.25rem;color:#3d4b43;font-size:1rem}.club-create-banner{display:flex;align-items:center;gap:1.1rem;padding:1.25rem 1.4rem;background:#fff;border:1px solid #e1e8e3;border-radius:15px;box-shadow:0 5px 18px #173d290b}.club-create-icon{display:grid;place-items:center;flex:none;width:55px;height:55px;border-radius:12px;background:#dff4ec;color:#008565}.club-create-banner>div:nth-child(2){min-width:0;flex:1}.club-create-banner h2{margin:0 0 .3rem;font-size:1.18rem;font-weight:780}.club-create-banner p{margin:0;color:#516158;font-size:.9rem}.club-create-actions,.club-form-actions{display:flex;gap:.65rem}.club-primary,.club-secondary{display:inline-flex;align-items:center;justify-content:center;gap:.4rem;min-height:43px;padding:.6rem 1rem;border-radius:8px;font-weight:750;white-space:nowrap;cursor:pointer}.club-primary{border:1px solid #007d5d;background:#007d5d;color:white!important}.club-secondary{border:1px solid #75aa95;background:white;color:#006c50!important}.club-help,.club-error,.club-notice{padding:.8rem 1rem;margin:1rem 0;background:#edf7f2;border:1px solid #c9e5d7;border-radius:9px;color:#24533f;font-size:.9rem}.club-error{color:#942e2e;background:#fff4f4;border-color:#e7b7b7}.club-form{margin:1.2rem 0;padding:1.25rem;background:#fff;border:1px solid #cfe1d6;border-radius:13px}.club-form-heading{display:flex;justify-content:space-between}.club-form-heading h2{margin:0 0 1rem;font-size:1.1rem}.club-form-heading button,.club-modal-close{border:0;background:transparent;cursor:pointer}.club-form-fields{display:grid;grid-template-columns:1fr 1fr;gap:1rem}.club-form-fields label{display:grid;gap:.4rem;font-size:.85rem;font-weight:700}.club-form-fields input,.club-form-fields select,.club-form-fields textarea{width:100%;min-width:0;border:1px solid #cbd9cf;border-radius:7px;padding:.6rem;font:inherit}.club-description{grid-column:1/-1}.club-form-actions{margin-top:1rem}.club-discover-heading{display:flex;align-items:center;justify-content:space-between;gap:1rem;margin:1.6rem 0 .8rem}.club-discover-heading h2{margin:0;font-size:1.25rem;font-weight:780}.club-filters{display:flex;gap:.6rem}.club-filters select,.club-search{width:215px;min-height:40px;border:1px solid #d5dfd8;border-radius:7px;background:#fff;padding:.4rem .6rem;font:inherit;font-size:.85rem}.club-search{display:flex;align-items:center;gap:.4rem}.club-search input{width:100%;min-width:0;border:0;outline:0;font:inherit}.club-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;list-style:none;padding:0;margin:0}.club-card{display:flex;flex-direction:column;min-width:0;min-height:225px;padding:1.1rem;background:#fff;border:1px solid #e0e8e2;border-radius:14px;box-shadow:0 5px 18px #173d290c}.club-card-main{display:flex;gap:.9rem;min-width:0;flex:1}.club-sport-visual{display:grid;place-items:center;flex:none;width:92px;height:92px;border-radius:10px;background:radial-gradient(circle at 65% 25%,#b5d5ca,#1d7059);font-size:2.6rem}.club-sport-basketball{background:radial-gradient(circle at 65% 25%,#efc998,#9a5837)}.club-sport-football,.club-sport-futsal{background:radial-gradient(circle at 65% 25%,#bdd8ad,#286a47)}.club-sport-volleyball{background:radial-gradient(circle at 65% 25%,#e3ddb2,#6ca190)}.club-sport-table-tennis{background:radial-gradient(circle at 65% 25%,#90bcd1,#375c77)}.club-card-copy{min-width:0;flex:1}.club-card-title{display:flex;align-items:center;gap:.35rem;flex-wrap:wrap}.club-card h3{margin:0 0 .5rem;font-size:1.05rem;line-height:1.25}.club-card-meta{display:flex;align-items:center;justify-content:space-between;gap:.5rem;flex-wrap:wrap}.club-sport-tag{padding:.35rem .6rem;border-radius:999px;background:#e8f4ef;color:#066c4f;font-size:.8rem;font-weight:700;text-transform:capitalize}.club-members{display:inline-flex;align-items:center;gap:.25rem;font-size:.8rem;white-space:nowrap}.club-card-copy p{margin:.6rem 0;color:#34433a;font-size:.84rem;line-height:1.45}.club-view{display:flex;align-items:center;justify-content:center;gap:.4rem;width:100%;min-height:41px;margin-top:1rem;border:1px solid #72ab94;border-radius:8px;background:#fff;color:#006849!important;font-weight:750;cursor:pointer}.club-view:hover{background:#eef8f3}.club-state{display:flex;flex-direction:column;align-items:center;gap:.5rem;padding:2rem;border:1px dashed #cbdcd3;border-radius:10px}.club-state button{border:1px solid #8ab5a4;background:#fff;padding:.4rem .7rem;cursor:pointer}.club-modal-backdrop{position:fixed;inset:0;z-index:1000;display:grid;place-items:center;padding:1rem;background:#101e17a8}.club-modal{position:relative;width:min(100%,470px);padding:1.5rem;background:#fff;border-radius:15px;box-shadow:0 18px 50px #0003}.club-modal-close{position:absolute;right:1rem;top:1rem}.club-modal-icon{font-size:2.6rem}.club-modal h2{margin:.5rem 0}.club-modal-meta{color:#167153}.club-modal-actions{display:flex;gap:.5rem;margin-top:1rem}@media(max-width:1250px){.club-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:750px){.club-create-banner{align-items:flex-start;flex-wrap:wrap}.club-create-actions{width:100%}.club-discover-heading{align-items:flex-start;flex-direction:column}.club-filters{width:100%}.club-filters select,.club-search{flex:1;width:auto}.club-grid{grid-template-columns:1fr}}@media(max-width:480px){.club-form-fields{grid-template-columns:1fr}.club-create-actions{flex-wrap:wrap}.club-create-actions button{flex:1}.club-card-main{gap:.7rem}.club-sport-visual{width:75px;height:75px}}
</style>

<style scoped>
.club-clear{min-height:40px;padding:.45rem .7rem;border:1px solid #9bbca9;border-radius:7px;background:#fff;color:#006b50!important;font-size:.82rem;font-weight:700;white-space:nowrap;cursor:pointer}
.club-modal{max-height:min(85vh,800px);overflow:auto}
.club-modal-members{margin-top:1rem;padding-top:.7rem;border-top:1px solid #e4ede6}
.club-modal-members h3{margin:0 0 .45rem;font-size:.95rem}
.club-modal-members p{margin:.3rem 0;color:#516158;font-size:.87rem}
.club-modal-members ul{display:flex;flex-wrap:wrap;gap:.4rem;list-style:none;margin:.4rem 0;padding:0}
.club-modal-members li{padding:.3rem .55rem;border-radius:999px;background:#eef6f1;color:#126349;font-size:.8rem}
@media(max-width:600px){.club-filters{flex-wrap:wrap}.club-clear{width:100%}.club-modal-actions button{width:100%}}
</style>
