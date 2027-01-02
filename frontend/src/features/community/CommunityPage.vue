<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api, errorText, label } from '../sports/sportsApi'
import FindPartners from './FindPartners.vue'
import FacilitiesDiscovery from './FacilitiesDiscovery.vue'
import SportsClubs from './SportsClubs.vue'
import TournamentsDiscovery from './TournamentsDiscovery.vue'
import SportsCalendar from '../sports/SportsCalendar.vue'
import AchievementsBoard from './AchievementsBoard.vue'
import StatisticsBoard from './StatisticsBoard.vue'
import SettingsPanel from './SettingsPanel.vue'

type Page = 'notifications'|'partners'|'facilities'|'calendar'|'tournaments'|'clubs'|'messages'|'history'|'statistics'|'achievements'|'settings'
const props = defineProps<{ page: Page }>()
const emit = defineEmits<{ notificationsChanged: [] }>()
const titles: Record<Page,string> = { notifications:'Notifications', partners:'Find partners', facilities:'Facilities', calendar:'Sports calendar', tournaments:'Tournaments', clubs:'Sports clubs', messages:'Messages', history:'Activity history', statistics:'Statistics', achievements:'Achievements', settings:'Settings' }
const loading = ref(true), busy = ref(false), error = ref(''), notice = ref('')
const loadFailed = ref(false)
type CommunityNotification = { id: number; text: string; created: string; href: string; read_at: string | null }
type CommunityConversation = { person: { account_code: string; display_name: string | null }; last: { body: string } | null; unread: number }
type CommunitySession = { id: number; title: string; sport: string; venue: string; starts_at: string; status: string; relation: string; attendance: string | null; dispute_status: string | null }
type CommunityAchievement = { name: string; description: string; earned: boolean; progress: number; target: number }
type CommunityData = {
  notifications?: CommunityNotification[]
  conversations?: CommunityConversation[]
  sessions?: CommunitySession[]
  achievements?: CommunityAchievement[]
  discoverable?: boolean
  allow_messages?: boolean
  organized?: number
  upcoming?: number
  sports?: number
  joined?: number
  waitlisted?: number
  attended?: number
  absent?: number
  disputed?: number
  pending?: number
  completed?: number
  organized_attendance?: number
}
const data = ref<CommunityData>({})
const sport = ref(''), search = ref(''), selected = ref(''), body = ref('')
const settings = ref({ discoverable:true, allow_messages:true })
const correctionNotes = ref<Record<number, string>>({})
const historySport = ref(''), historyAttendance = ref(''), historyFrom = ref(''), historyTo = ref('')
const visibleHistory = computed(() => (data.value.sessions ?? []).filter((item: { sport: string; attendance: string | null; starts_at: string }) => {
  const day = new Intl.DateTimeFormat('en-CA', { timeZone:'Asia/Kuala_Lumpur', year:'numeric', month:'2-digit', day:'2-digit' }).format(new Date(item.starts_at))
  return (!historySport.value || item.sport === historySport.value) && (!historyAttendance.value || (item.attendance ?? 'organizer') === historyAttendance.value) && (!historyFrom.value || day >= historyFrom.value) && (!historyTo.value || day <= historyTo.value)
}))
const historySports = computed<string[]>(() => [...new Set<string>((data.value.sessions ?? []).map((item: { sport: string }) => item.sport))].sort())
const thread = ref<{person:{account_code:string;display_name:string|null};messages:{id:number;body:string;created:string;mine:boolean}[]} | null>(null)
function date(value: string) { return new Intl.DateTimeFormat('en-GB',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kuala_Lumpur'}).format(new Date(value.endsWith('Z') || value.includes('+') ? value : value.replace(' ','T')+'Z')) }
async function load() {
  loading.value = true; error.value = ''; loadFailed.value = false
  if (props.page === 'tournaments' || props.page === 'calendar') { data.value = {}; loading.value = false; return }
  try {
    const params = props.page === 'partners' ? '?' + new URLSearchParams({ ...(sport.value ? { sport:sport.value } : {}), ...(search.value ? { q:search.value } : {}) }) : ''
    data.value = await api<CommunityData>('community/' + props.page + params)
    if (props.page === 'settings') settings.value = { discoverable: Boolean(data.value.discoverable), allow_messages: Boolean(data.value.allow_messages) }
    if (props.page === 'messages') { const fromUrl = new URLSearchParams(location.search).get('with'); if (fromUrl) await openThread(fromUrl) }
  } catch (cause) { error.value = errorText(cause); loadFailed.value = true }
  finally { loading.value = false }
}
async function act(path:string, method='POST', payload?:unknown, success='Saved.') {
  busy.value = true; error.value = ''; notice.value = ''
  try { await api(path,method,payload); notice.value = success; await load(); if (path.includes("notifications/") && path.endsWith("/read")) emit("notificationsChanged") }
  catch (cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}
async function openThread(code:string) {
  selected.value = code; error.value = ''
  try { thread.value = await api('community/messages/' + encodeURIComponent(code)); const conversation = data.value.conversations?.find((item: { person: { account_code: string } }) => item.person.account_code === code); if (conversation) conversation.unread = 0; history.replaceState(null,'','/messages?with='+encodeURIComponent(code)) }
  catch(cause) { error.value = errorText(cause) }
}
async function send() {
  if (!selected.value || !body.value.trim()) return
  busy.value = true; error.value = ''
  try { await api('community/messages/'+encodeURIComponent(selected.value),'POST',{body:body.value.trim()}); body.value=''; await openThread(selected.value) }
  catch(cause) { error.value = errorText(cause) }
  finally { busy.value = false }
}
async function requestAttendanceCorrection(id: number) {
  const note = correctionNotes.value[id]?.trim() ?? ''
  if (note.length < 10) { error.value = 'Explain the correction in at least 10 characters.'; return }
  await act(`sports/activities/${id}/attendance/dispute`, 'POST', { note }, 'Correction requested.')
  if (!error.value) correctionNotes.value[id] = ''
}
watch(() => props.page, () => { selected.value=''; thread.value=null; notice.value=''; void load() })
onMounted(load)</script>

<template>
  <section class="community-page" :class="{ 'community-page-facilities': page === 'facilities', 'community-page-clubs': page === 'clubs', 'community-page-tournaments': page === 'tournaments' }">
    <header v-if="page !== 'calendar'" class="console-page-heading"><div><p class="console-eyebrow">SynSport / {{ titles[page] }}</p><h1>{{ page === 'tournaments' ? 'Campus Tournaments' : titles[page] }}</h1><p v-if="page === 'facilities'">View sports facilities, check upcoming organiser-reported bookings, and find sessions at each venue.</p><p v-else-if="page === 'clubs'">Create or join sports clubs, connect with teammates, and stay updated on club activities.</p><p v-else-if="page === 'tournaments'">Discover competitions, challenge yourself, and play together with the UTM community.</p></div></header>
    <p v-if="error" class="community-alert" role="alert">{{ error }} <button type="button" @click="load">Retry</button></p>
    <p v-if="notice" class="community-success" role="status">{{ notice }}</p>
    <div v-if="loading" role="status" class="community-skeleton" aria-label="Loading">
      <div class="community-skel-bar is-wide"></div>
      <div class="community-skel-grid">
        <span></span>
        <span></span>
      </div>
    </div>
    <template v-else-if="!loadFailed">
      <template v-if="page === 'notifications'">
        <p v-if="!data.notifications?.length" class="community-empty">No notifications yet.</p>
        <ul v-else class="community-list"><li v-for="item in data.notifications" :key="item.id"><div><strong>{{ item.text }}</strong><small>{{ date(item.created) }}</small></div><a :href="item.href">Open</a><button v-if="!item.read_at" :disabled="busy" @click="act(`community/notifications/${item.id}/read`,'POST',undefined,'Marked as read.')">Mark read</button></li></ul>
      </template>
      <template v-else-if="page === 'partners'">
        <FindPartners />
      </template>
      <template v-else-if="page === 'messages'">
        <p v-if="!data.conversations?.length" class="community-empty">Find a member with a visible sports profile to start a conversation.</p>
        <div v-else class="community-split"><ul class="community-list"><li v-for="item in data.conversations" :key="item.person.account_code"><button @click="openThread(item.person.account_code)"><strong>{{ item.person.display_name || item.person.account_code }}</strong><small>{{ item.last?.body || 'Start a conversation' }}</small><span v-if="item.unread" class="direct-unread">{{ item.unread > 99 ? '99+' : item.unread }} unread</span></button></li></ul><div class="community-thread"><p v-if="!thread" class="community-empty">Select a conversation.</p><template v-else><h2>{{ thread.person.display_name || thread.person.account_code }}</h2><ol class="community-messages"><li v-for="message in thread.messages" :key="message.id" :class="{mine:message.mine}"><p>{{ message.body }}</p><small>{{ date(message.created) }}</small></li></ol><form @submit.prevent="send"><label class="sr-only" for="message-body">Message</label><textarea id="message-body" v-model="body" maxlength="2000" required placeholder="Write a message"></textarea><button :disabled="busy" type="submit">Send</button></form></template></div></div>
      </template>
      <template v-else-if="page === 'facilities'">
        <FacilitiesDiscovery />
      </template>
      <template v-else-if="page === 'calendar'">
        <SportsCalendar />
      </template>
      <template v-else-if="page === 'history'">
        <p class="community-context">RSVPs show participation; attendance appears only after the organiser records it. Cancelled sessions do not count as absences.</p>
        <div class="history-filters"><label>From<input v-model="historyFrom" type="date"></label><label>To<input v-model="historyTo" type="date"></label><label>Sport<select v-model="historySport"><option value="">All sports</option><option v-for="item in historySports" :key="item" :value="item">{{ label(item) }}</option></select></label><label>Attendance<select v-model="historyAttendance"><option value="">All attendance</option><option value="present">Present</option><option value="absent">Absent</option><option value="pending">Pending</option><option value="organizer">Organised</option></select></label></div>
        <p v-if="!data.sessions?.length" class="community-empty">No completed sessions yet.</p>
        <p v-else-if="!visibleHistory.length" class="community-empty">No history matches these filters.</p>
        <ul v-else class="community-list"><li v-for="item in visibleHistory" :key="item.id"><div><strong>{{ item.title }}</strong><small>{{ label(item.sport) }} · {{ item.venue }} · {{ date(item.starts_at) }} · {{ item.relation }}</small>
          <p v-if="item.relation === 'participant'">Attendance: {{ item.status === 'cancelled' ? 'Session cancelled' : item.attendance === 'pending' ? 'Not recorded yet' : item.attendance }}<span v-if="item.dispute_status === 'open'"> · Correction requested</span></p>
          <div v-if="item.relation === 'participant' && item.status === 'published' && item.attendance !== 'pending' && item.dispute_status !== 'open'" class="mt-2 flex flex-wrap items-end gap-2"><label>Request a correction<input v-model="correctionNotes[item.id]" minlength="10" maxlength="500" placeholder="Explain what should be corrected"></label><button type="button" :disabled="busy || !(correctionNotes[item.id]?.trim().length >= 10)" @click="requestAttendanceCorrection(item.id)">Send request</button></div>
        </div><a v-if="item.relation === 'organizer'" :href="'/sports?view=manage&activity='+item.id">Manage</a></li></ul>
      </template>
      <template v-else-if="page === 'statistics'">
        <StatisticsBoard :stats="data" />
      </template>
      <template v-else-if="page === 'achievements'">
        <AchievementsBoard :achievements="data.achievements ?? []" />
      </template>
      <template v-else-if="page === 'clubs'"><SportsClubs /></template>
      <template v-else-if="page === 'tournaments'"><TournamentsDiscovery /></template>
      <template v-else-if="page === 'settings'">
        <SettingsPanel :initial-settings="settings" @saved="next => settings = next" />
      </template>
    </template>
  </section>
</template>

<style scoped>
.history-filters{display:flex;flex-wrap:wrap;gap:.7rem;margin:1rem 0;padding:1rem;border:1px solid #e1e9e3;border-radius:.75rem;background:#fff}.history-filters label{display:grid;gap:.25rem;color:#53635a;font-size:.75rem;font-weight:700}.history-filters input,.history-filters select{min-height:2.25rem;padding:.35rem .55rem;border:1px solid #d1ddd4;border-radius:.4rem;background:white;color:#1b2920;font-size:.82rem}
.community-page{min-width:0}
.community-skeleton{display:grid;gap:.9rem;margin:1.25rem 0}
.community-skel-bar{height:4.5rem;border-radius:.85rem;background:linear-gradient(90deg,#eef3f0 25%,#e4ece7 50%,#eef3f0 75%);background-size:200% 100%;animation:community-shimmer 1.2s ease-in-out infinite}
.community-skel-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(14rem,1fr));gap:.9rem}
.community-skel-grid span{height:8.5rem;border-radius:.85rem;background:linear-gradient(90deg,#eef3f0 25%,#e4ece7 50%,#eef3f0 75%);background-size:200% 100%;animation:community-shimmer 1.2s ease-in-out infinite}
@keyframes community-shimmer{0%{background-position:200% 0}100%{background-position:-200% 0}}
@media(prefers-reduced-motion:reduce){.community-skel-bar,.community-skel-grid span{animation:none}}.community-page>h2{font-size:1.2rem;margin:2rem 0 .8rem}.community-context{color:#52605b;margin:1.2rem 0}.community-alert,.community-success,.community-empty{padding:1rem;border:1px solid #ccd4cf;margin:1.2rem 0}.community-alert{border-color:#ad6868;color:#8a2020}.community-success{border-color:#83b5aa;color:#126c61}.community-list{list-style:none;margin:1.2rem 0;padding:0;border-top:1px solid #d3dad5}.community-list li{display:flex;align-items:center;gap:1rem;padding:1rem .2rem;border-bottom:1px solid #d3dad5}.community-list li>div:first-child{flex:1;min-width:0}.community-list strong,.community-list small{display:block}.community-list small{color:#5d6864;margin-top:.25rem;line-height:1.4}.community-list p{margin:.4rem 0 0}.community-page button,.community-page a{color:#0c7067}.community-list button,.community-form button,.community-filter button,.community-thread form button{border:1px solid #7a9d94;background:#fff;padding:.5rem .8rem;cursor:pointer;white-space:nowrap}.community-page button:focus-visible,.community-page a:focus-visible,.community-page input:focus-visible,.community-page select:focus-visible,.community-page textarea:focus-visible{outline:2px solid #0c8175;outline-offset:2px}.community-page button:disabled{opacity:.5;cursor:not-allowed}.community-form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.8rem;border:1px solid #d3dad5;padding:1rem;margin:1.3rem 0}.community-form h2,.community-form>p{grid-column:1/-1;margin:0}.community-form label{display:grid;gap:.35rem;font-weight:600}.community-form label:has(textarea){grid-column:1/-1}.community-form input,.community-form select,.community-form textarea,.community-thread textarea{min-width:0;width:100%;padding:.55rem;border:1px solid #a9b4ae;background:#fff;color:#18231e;font:inherit}.community-form button{justify-self:start}.community-form .community-check{display:flex;align-items:center;grid-column:1/-1;font-weight:400}.community-check input{width:auto}.community-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));border-top:1px solid #d3dad5;margin:1rem 0}.community-stats div{padding:1.1rem;border-bottom:1px solid #d3dad5}.community-stats dt{color:#52605b}.community-stats dd{font-size:2rem;font-weight:700;margin:.3rem 0}.community-split{display:grid;grid-template-columns:minmax(180px,260px) 1fr;gap:1.5rem}.community-split .community-list button{border:0;text-align:left;white-space:normal}.community-thread{min-width:0}.community-thread h2{margin:1rem 0}.community-messages{list-style:none;padding:0;max-height:440px;overflow:auto}.community-messages li{max-width:80%;padding:.6rem;margin:.5rem 0;background:#eef3f0}.community-messages li.mine{margin-left:auto;background:#e1f1eb}.community-messages p{margin:0}.community-messages small{color:#52605b}.community-thread form{display:grid;gap:.5rem}.community-thread form button{justify-self:end}@media(max-width:700px){.community-form,.community-split{grid-template-columns:1fr}.community-list li{flex-wrap:wrap}.community-list li>div:first-child{flex-basis:100%}}
</style>

<style scoped>
.community-page-facilities .console-page-heading,
.community-page-clubs .console-page-heading,
.community-page-tournaments .console-page-heading{position:relative;display:flex;align-items:center;min-height:168px;padding:1.5rem 2rem;margin-bottom:1.25rem;border:1px solid #e1e8e4;border-radius:16px;overflow:hidden;background-color:#fff;box-shadow:0 2px 10px rgb(15 41 28 / 4%)}
.community-page-facilities .console-page-heading{background-image:linear-gradient(90deg,#ffffff 0%,#ffffff 40%,rgb(255 255 255 / 0%) 66%),url('/facilities-banner.jpg');background-position:left center,right center;background-size:100% 100%,auto 115%;background-repeat:no-repeat}
.community-page-clubs .console-page-heading{background-image:linear-gradient(90deg,#ffffff 0%,#ffffff 40%,rgb(255 255 255 / 0%) 66%),url('/clubs-banner.jpg');background-position:left center,right center;background-size:100% 100%,auto 115%;background-repeat:no-repeat}
.community-page-tournaments .console-page-heading{background-image:linear-gradient(90deg,#ffffff 0%,#ffffff 40%,rgb(255 255 255 / 0%) 66%),url('/tournaments-banner.jpg');background-position:left center,right center;background-size:100% 100%,auto 115%;background-repeat:no-repeat}
.community-page-facilities .console-page-heading>div,
.community-page-clubs .console-page-heading>div,
.community-page-tournaments .console-page-heading>div{position:relative;z-index:1;max-width:52%}
.community-page-facilities .console-page-heading h1,
.community-page-clubs .console-page-heading h1,
.community-page-tournaments .console-page-heading h1{margin-top:.32rem;font-size:clamp(1.85rem,3vw,2.45rem);font-weight:800;letter-spacing:-.03em;color:#12211a}
.community-page-facilities .console-page-heading>div>p:last-child,
.community-page-clubs .console-page-heading>div>p:last-child,
.community-page-tournaments .console-page-heading>div>p:last-child{margin-top:.45rem;color:#4a5d53;font-size:.92rem;line-height:1.45}
@media(max-width:760px){
  .community-page-facilities .console-page-heading,
  .community-page-clubs .console-page-heading,
  .community-page-tournaments .console-page-heading{min-height:140px;padding:1.25rem;background-image:linear-gradient(90deg,#ffffff 0%,rgb(255 255 255 / 88%) 68%,rgb(255 255 255 / 35%) 100%),url('/clubs-banner.jpg')}
  .community-page-facilities .console-page-heading{background-image:linear-gradient(90deg,#ffffff 0%,rgb(255 255 255 / 88%) 68%,rgb(255 255 255 / 35%) 100%),url('/facilities-banner.jpg')}
  .community-page-tournaments .console-page-heading{background-image:linear-gradient(90deg,#ffffff 0%,rgb(255 255 255 / 88%) 68%,rgb(255 255 255 / 35%) 100%),url('/tournaments-banner.jpg')}
  .community-page-facilities .console-page-heading>div,
  .community-page-clubs .console-page-heading>div,
  .community-page-tournaments .console-page-heading>div{max-width:100%}
}
</style>
