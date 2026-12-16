<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api, errorText, sports, label } from '../sports/sportsApi'

type Page = 'notifications'|'partners'|'facilities'|'calendar'|'tournaments'|'clubs'|'messages'|'connections'|'history'|'statistics'|'achievements'|'settings'
const props = defineProps<{ page: Page }>()
const titles: Record<Page,string> = { notifications:'Notifications', partners:'Find partners', facilities:'Facilities', calendar:'Sports calendar', tournaments:'Tournaments', clubs:'Sports clubs', messages:'Messages', connections:'Connections', history:'Activity history', statistics:'Statistics', achievements:'Achievements', settings:'Settings' }
const loading = ref(true), busy = ref(false), error = ref(''), notice = ref('')
const loadFailed = ref(false)
// Responses cover independent community resources with different item shapes.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const data = ref<Record<string, any>>({})
const sport = ref(''), search = ref(''), selected = ref(''), body = ref('')
const club = ref({ name:'', sport:'badminton', description:'' })
const editingClub = ref<number | null>(null)
const tournament = ref({ title:'', sport:'badminton', venue:'', starts_at:'', capacity:16, description:'' })
const settings = ref({ discoverable:true, allow_messages:true })
const thread = ref<{person:{account_code:string;display_name:string|null};messages:{id:number;body:string;created:string;mine:boolean}[]} | null>(null)
function date(value: string) { return new Intl.DateTimeFormat('en-GB',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kuala_Lumpur'}).format(new Date(value.endsWith('Z') || value.includes('+') ? value : value.replace(' ','T')+'Z')) }
async function load() {
  loading.value = true; error.value = ''; loadFailed.value = false
  try {
    const params = props.page === 'partners' ? '?' + new URLSearchParams({ ...(sport.value ? { sport:sport.value } : {}), ...(search.value ? { q:search.value } : {}) }) : ''
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    data.value = await api<Record<string,any>>('community/' + props.page + params)
    if (props.page === 'settings') settings.value = { discoverable:data.value.discoverable, allow_messages:data.value.allow_messages }
    if (props.page === 'messages') { const fromUrl = new URLSearchParams(location.search).get('with'); if (fromUrl) await openThread(fromUrl) }
  } catch (cause) { error.value = errorText(cause); loadFailed.value = true }
  finally { loading.value = false }
}
async function act(path:string, method='POST', payload?:unknown, success='Saved.') {
  busy.value = true; error.value = ''; notice.value = ''
  try { await api(path,method,payload); notice.value = success; await load() }
  catch (cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}
async function openThread(code:string) {
  selected.value = code; error.value = ''
  try { thread.value = await api('community/messages/' + encodeURIComponent(code)); history.replaceState(null,'','/messages?with='+encodeURIComponent(code)) }
  catch(cause) { error.value = errorText(cause) }
}
async function send() {
  if (!selected.value || !body.value.trim()) return
  busy.value = true; error.value = ''
  try { await api('community/messages/'+encodeURIComponent(selected.value),'POST',{body:body.value.trim()}); body.value=''; await openThread(selected.value) }
  catch(cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}
function createTournament() {
  if (!tournament.value.starts_at) return
  const payload = {...tournament.value, starts_at:new Date(tournament.value.starts_at).toISOString()}
  void act('community/tournaments','POST',payload,'Tournament created.')
}
async function saveClub() {
  const path = editingClub.value === null ? 'community/clubs' : `community/clubs/${editingClub.value}`
  await act(path, editingClub.value === null ? 'POST' : 'PUT', club, editingClub.value === null ? 'Club created.' : 'Club updated.')
  if (!error.value) { editingClub.value = null; club.value = { name:'', sport:'badminton', description:'' } }
}
function editClub(item:{id:number;name:string;sport:string;description:string}) {
  editingClub.value = item.id
  club.value = { name:item.name, sport:item.sport, description:item.description }
  document.getElementById('club-form')?.scrollIntoView({behavior:'smooth',block:'start'})
}
function deleteClub(id:number) { if (window.confirm('Delete this club? Members will be notified.')) void act(`community/clubs/${id}`,'DELETE',undefined,'Club deleted.') }
function cancelTournament(id:number) { if (window.confirm('Cancel this tournament? Participants will be notified.')) void act(`community/tournaments/${id}/cancel`,'POST',undefined,'Tournament cancelled.') }
watch(() => props.page, () => { selected.value=''; thread.value=null; notice.value=''; void load() })
onMounted(load)
</script>

<template>
  <section class="community-page">
    <header class="console-page-heading"><div><p class="console-eyebrow">SynSport / {{ titles[page] }}</p><h1>{{ titles[page] }}</h1></div></header>
    <p v-if="error" class="community-alert" role="alert">{{ error }} <button type="button" @click="load">Retry</button></p>
    <p v-if="notice" class="community-success" role="status">{{ notice }}</p>
    <p v-if="loading" role="status" class="community-empty">Loading…</p>
    <template v-else-if="!loadFailed">
      <template v-if="page === 'notifications'">
        <p v-if="!data.notifications?.length" class="community-empty">No notifications yet.</p>
        <ul v-else class="community-list"><li v-for="item in data.notifications" :key="item.id"><div><strong>{{ item.text }}</strong><small>{{ date(item.created) }}</small></div><a :href="item.href">Open</a><button v-if="!item.read_at" :disabled="busy" @click="act(`community/notifications/${item.id}/read`,'POST',undefined,'Marked as read.')">Mark read</button></li></ul>
      </template>
      <template v-else-if="page === 'partners'">
        <form class="community-form community-filter" @submit.prevent="load"><label>Sport<select v-model="sport"><option value="">All sports</option><option v-for="s in sports" :key="s" :value="s">{{ label(s) }}</option></select></label><label>Name or member ID<input v-model.trim="search" maxlength="80" placeholder="Search members"></label><button type="submit">Search</button></form>
        <p v-if="!data.people?.length" class="community-empty">No visible members match your search. Members choose whether to appear here.</p>
        <ul v-else class="community-list"><li v-for="person in data.people" :key="person.account_code"><div><strong>{{ person.profile.display_name }}</strong><small>{{ person.account_code }} · {{ person.profile.preferences?.map((p:any)=>label(p.sport)).join(', ') || 'No sports selected' }}</small></div><button v-if="!person.connection" :disabled="busy" @click="act('community/connections','POST',{account_code:person.account_code},'Connection request sent.')">Connect</button><span v-else>{{ person.connection === 'accepted' ? 'Connected' : person.requested_by_me ? 'Request sent' : 'Request received' }}</span></li></ul>
      </template>
      <template v-else-if="page === 'connections'">
        <p v-if="!data.connections?.length" class="community-empty">No connections yet. Find members with a visible sports profile.</p>
        <ul v-else class="community-list"><li v-for="item in data.connections" :key="item.id"><div><strong>{{ item.person.display_name || item.person.account_code }}</strong><small>{{ item.person.account_code }} · {{ item.state }}</small></div><template v-if="item.state === 'pending' && !item.requested_by_me"><button :disabled="busy" @click="act(`community/connections/${item.id}`,'POST',{decision:'accept'},'Connection accepted.')">Accept</button><button :disabled="busy" @click="act(`community/connections/${item.id}`,'POST',{decision:'decline'},'Request declined.')">Decline</button></template><a v-if="item.state === 'accepted'" :href="'/messages?with='+encodeURIComponent(item.person.account_code)">Message</a><button :disabled="busy" @click="act(`community/connections/${item.id}`,'DELETE',undefined,'Connection removed.')">Remove</button></li></ul>
      </template>
      <template v-else-if="page === 'messages'">
        <p v-if="!data.conversations?.length" class="community-empty">Connect with another member to exchange messages.</p>
        <div v-else class="community-split"><ul class="community-list"><li v-for="item in data.conversations" :key="item.person.account_code"><button @click="openThread(item.person.account_code)"><strong>{{ item.person.display_name || item.person.account_code }}</strong><small>{{ item.last?.body || 'Start a conversation' }}</small></button></li></ul><div class="community-thread"><p v-if="!thread" class="community-empty">Select a conversation.</p><template v-else><h2>{{ thread.person.display_name || thread.person.account_code }}</h2><ol class="community-messages"><li v-for="message in thread.messages" :key="message.id" :class="{mine:message.mine}"><p>{{ message.body }}</p><small>{{ date(message.created) }}</small></li></ol><form @submit.prevent="send"><label class="sr-only" for="message-body">Message</label><textarea id="message-body" v-model="body" maxlength="2000" required placeholder="Write a message"></textarea><button :disabled="busy" type="submit">Send</button></form></template></div></div>
      </template>
      <template v-else-if="page === 'facilities'">
        <p class="community-context">Venues reported by organisers for upcoming published sessions. Booking is reported by organisers, not confirmed by UTM.</p>
        <p v-if="!data.facilities?.length" class="community-empty">No venues are listed in upcoming sessions.</p><ul v-else class="community-list"><li v-for="item in data.facilities" :key="item.venue+item.location"><div><strong>{{ item.venue }}</strong><small>{{ item.location }} · {{ item.session_count }} {{ item.session_count === 1 ? 'session' : 'sessions' }} · Next {{ date(item.next_at) }}</small></div><a :href="'/sports?view=discover&q='+encodeURIComponent(item.venue)">View sessions</a></li></ul>
      </template>
      <template v-else-if="page === 'calendar' || page === 'history'">
        <p v-if="!data.sessions?.length" class="community-empty">{{ page === 'history' ? 'No completed sessions yet.' : 'Your organised sessions will appear here.' }}</p><ul v-else class="community-list"><li v-for="item in data.sessions" :key="item.id"><div><strong>{{ item.title }}</strong><small>{{ label(item.sport) }} · {{ item.venue }} · {{ date(item.starts_at) }} · {{ item.relation }}</small></div><a :href="'/sports?view=discover&activity='+item.id">View</a></li></ul>
      </template>
      <template v-else-if="page === 'statistics'"><p class="community-context">Counts from your actual session and participation records.</p><dl class="community-stats"><div v-for="item in [{key:'organized',title:'Organised sessions'},{key:'upcoming',title:'Upcoming organised'},{key:'sports',title:'Sports organised'},{key:'joined',title:'Sessions joined'},{key:'attended',title:'Completed sessions attended'}]" :key="item.key"><dt>{{ item.title }}</dt><dd>{{ data[item.key] ?? 0 }}</dd></div></dl></template>
      <template v-else-if="page === 'achievements'"><p class="community-context">Milestones are calculated from your actual profile and sessions.</p><ul class="community-list"><li v-for="item in data.achievements" :key="item.name"><div><strong>{{ item.name }}</strong><small>{{ item.description }}</small></div><span>{{ item.earned ? 'Earned' : 'Not yet earned' }}</span></li></ul></template>
      <template v-else-if="page === 'clubs'"><form id="club-form" class="community-form" @submit.prevent="saveClub"><h2>{{ editingClub === null ? 'Create a sports club' : 'Edit sports club' }}</h2><label>Club name<input v-model.trim="club.name" required minlength="2" maxlength="120"></label><label>Sport<select v-model="club.sport"><option v-for="s in sports" :key="s" :value="s">{{ label(s) }}</option></select></label><label>Description<textarea v-model.trim="club.description" maxlength="500"></textarea></label><button :disabled="busy">{{ editingClub === null ? 'Create club' : 'Save changes' }}</button><button v-if="editingClub !== null" type="button" @click="editingClub = null; club = { name:'', sport:'badminton', description:'' }">Cancel editing</button></form><h2>Clubs</h2><p v-if="!data.clubs?.length" class="community-empty">No sports clubs have been created.</p><ul v-else class="community-list"><li v-for="item in data.clubs" :key="item.id"><div><strong>{{ item.name }}</strong><small>{{ label(item.sport) }} · {{ item.members }} members · Organised by {{ item.owner_code }}</small><p>{{ item.description }}</p></div><template v-if="item.owned"><button type="button" @click="editClub(item)">Edit</button><button type="button" :disabled="busy" @click="deleteClub(item.id)">Delete</button></template><button v-else-if="item.joined" :disabled="busy" @click="act(`community/clubs/${item.id}/join`,'DELETE',undefined,'Left club.')">Leave</button><button v-else :disabled="busy" @click="act(`community/clubs/${item.id}/join`,'POST',undefined,'Joined club.')">Join</button></li></ul></template>
      <template v-else-if="page === 'tournaments'"><form class="community-form" @submit.prevent="createTournament"><h2>Organise a tournament</h2><label>Title<input v-model.trim="tournament.title" required minlength="2" maxlength="120"></label><label>Sport<select v-model="tournament.sport"><option v-for="s in sports" :key="s" :value="s">{{ label(s) }}</option></select></label><label>Venue<input v-model.trim="tournament.venue" required minlength="2" maxlength="120"></label><label>Date and time<input v-model="tournament.starts_at" type="datetime-local" required></label><label>Capacity<input v-model.number="tournament.capacity" type="number" min="2" max="200" required></label><label>Details<textarea v-model.trim="tournament.description" maxlength="1000"></textarea></label><button :disabled="busy">Create tournament</button></form><h2>Tournaments</h2><p v-if="!data.tournaments?.length" class="community-empty">No tournaments have been created.</p><ul v-else class="community-list"><li v-for="item in data.tournaments" :key="item.id"><div><strong>{{ item.title }}</strong><small>{{ label(item.sport) }} · {{ item.venue }} · {{ date(item.starts_at) }} · {{ item.entries }}/{{ item.capacity }} registered · {{ item.status }}</small><p>{{ item.description }}</p></div><button v-if="item.owned && item.status === 'open'" :disabled="busy" @click="cancelTournament(item.id)">Cancel</button><button v-else-if="item.joined && item.status === 'open'" :disabled="busy" @click="act(`community/tournaments/${item.id}/join`,'DELETE',undefined,'Registration cancelled.')">Leave</button><button v-else-if="item.status === 'open' && item.entries < item.capacity" :disabled="busy" @click="act(`community/tournaments/${item.id}/join`,'POST',undefined,'Registered.')">Register</button></li></ul></template>
      <template v-else-if="page === 'settings'"><form class="community-form" @submit.prevent="act('community/settings','PUT',settings,'Settings saved.')"><h2>Member visibility and messages</h2><label class="community-check"><input v-model="settings.discoverable" type="checkbox"> Show my member profile in partner search</label><label class="community-check"><input v-model="settings.allow_messages" type="checkbox"> Allow accepted connections to message me</label><p>Only profiles visible to members can appear in partner search. Profile visibility and contact sharing are managed in Sports profile.</p><button :disabled="busy">Save settings</button></form></template>
    </template>
  </section>
</template>

<style scoped>
.community-page{min-width:0}.community-page>h2{font-size:1.2rem;margin:2rem 0 .8rem}.community-context{color:#52605b;margin:1.2rem 0}.community-alert,.community-success,.community-empty{padding:1rem;border:1px solid #ccd4cf;margin:1.2rem 0}.community-alert{border-color:#ad6868;color:#8a2020}.community-success{border-color:#83b5aa;color:#126c61}.community-list{list-style:none;margin:1.2rem 0;padding:0;border-top:1px solid #d3dad5}.community-list li{display:flex;align-items:center;gap:1rem;padding:1rem .2rem;border-bottom:1px solid #d3dad5}.community-list li>div:first-child{flex:1;min-width:0}.community-list strong,.community-list small{display:block}.community-list small{color:#5d6864;margin-top:.25rem;line-height:1.4}.community-list p{margin:.4rem 0 0}.community-page button,.community-page a{color:#0c7067}.community-list button,.community-form button,.community-filter button,.community-thread form button{border:1px solid #7a9d94;background:#fff;padding:.5rem .8rem;cursor:pointer;white-space:nowrap}.community-page button:focus-visible,.community-page a:focus-visible,.community-page input:focus-visible,.community-page select:focus-visible,.community-page textarea:focus-visible{outline:2px solid #0c8175;outline-offset:2px}.community-page button:disabled{opacity:.5;cursor:not-allowed}.community-form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.8rem;border:1px solid #d3dad5;padding:1rem;margin:1.3rem 0}.community-form h2,.community-form>p{grid-column:1/-1;margin:0}.community-form label{display:grid;gap:.35rem;font-weight:600}.community-form label:has(textarea){grid-column:1/-1}.community-form input,.community-form select,.community-form textarea,.community-thread textarea{min-width:0;width:100%;padding:.55rem;border:1px solid #a9b4ae;background:#fff;color:#18231e;font:inherit}.community-form button{justify-self:start}.community-form .community-check{display:flex;align-items:center;grid-column:1/-1;font-weight:400}.community-check input{width:auto}.community-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));border-top:1px solid #d3dad5;margin:1rem 0}.community-stats div{padding:1.1rem;border-bottom:1px solid #d3dad5}.community-stats dt{color:#52605b}.community-stats dd{font-size:2rem;font-weight:700;margin:.3rem 0}.community-split{display:grid;grid-template-columns:minmax(180px,260px) 1fr;gap:1.5rem}.community-split .community-list button{border:0;text-align:left;white-space:normal}.community-thread{min-width:0}.community-thread h2{margin:1rem 0}.community-messages{list-style:none;padding:0;max-height:440px;overflow:auto}.community-messages li{max-width:80%;padding:.6rem;margin:.5rem 0;background:#eef3f0}.community-messages li.mine{margin-left:auto;background:#e1f1eb}.community-messages p{margin:0}.community-messages small{color:#52605b}.community-thread form{display:grid;gap:.5rem}.community-thread form button{justify-self:end}@media(max-width:700px){.community-form,.community-split{grid-template-columns:1fr}.community-list li{flex-wrap:wrap}.community-list li>div:first-child{flex-basis:100%}}
</style>
