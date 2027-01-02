<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CalendarDays, ChevronRight, Clock3, Info, MapPin, Search, Trophy, Users } from 'lucide-vue-next'
import { api, errorText, label, sports } from '../sports/sportsApi'
import CampusMapTwin, { type MapPinItem } from '../sports/CampusMapTwin.vue'

type VenueSession = { id: number; title: string; sport: string; starts_at: string; booking: string; participant_count: number; capacity: number; map_x?: number | null; map_y?: number | null }
type Facility = { venue: string; location: string; session_count: number; next_at: string; map_x?: number | null; map_y?: number | null; sports: string[]; sessions: VenueSession[] }
const venue = ref(''), sport = ref(''), day = ref(''), facilities = ref<Facility[]>([])
const loading = ref(true), error = ref('')
let request = 0
const upcoming = computed(() => facilities.value.flatMap(facility => facility.sessions.map(session => ({ ...session, venue: facility.venue, location: facility.location }))).sort((a, b) => a.starts_at.localeCompare(b.starts_at)).slice(0, 5))
const twinPins = computed<MapPinItem[]>(() => facilities.value.flatMap(facility =>
  facility.sessions
    .filter(session => session.map_x !== null && session.map_x !== undefined && session.map_y !== null && session.map_y !== undefined)
    .map(session => ({
      id: session.id,
      title: session.title,
      venue: facility.venue,
      sport: session.sport,
      x: session.map_x as number,
      y: session.map_y as number,
      count: session.participant_count,
      capacity: session.capacity,
      href: sessionLink(session.id),
      meta: bookingLabel(session.booking),
    })),
))
const dateLabel = (value: string) => new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' }).format(new Date(value))
const sessionLink = (id: number) => `/sports?view=discover&activity=${id}`
const venueLink = (name: string) => `/sports?view=discover&q=${encodeURIComponent(name)}`
const bookingLabel = (value: string) => ({ booked: 'Organiser reports booked', pending: 'Booking pending', unconfirmed: 'Unconfirmed', 'not-required': 'Booking not required' }[value] ?? 'Booking not reported')
async function load() {
  const current = ++request
  loading.value = true; error.value = ''
  try {
    const params = new URLSearchParams()
    if (venue.value.trim()) params.set('q', venue.value.trim())
    if (sport.value) params.set('sport', sport.value)
    if (day.value) params.set('day', day.value)
    const result = await api<{ facilities: Facility[] }>('community/facilities?' + params)
    if (current === request) facilities.value = result.facilities
  } catch (cause) { if (current === request) error.value = errorText(cause) }
  finally { if (current === request) loading.value = false }
}
function reset() { venue.value = ''; sport.value = ''; day.value = ''; void load() }
onMounted(load)</script>

<template>
  <div class="facilities-page">
    <form class="facilities-filter" @submit.prevent="load">
      <label>Venue<input v-model="venue" type="search" maxlength="120" placeholder="Search venue (e.g. UTM Sports Hall)"></label>
      <label>Sport<select v-model="sport"><option value="">All Sports</option><option v-for="item in sports" :key="item" :value="item">{{ label(item) }}</option></select></label>
      <label>Date<input v-model="day" type="date"></label>
      <div class="facilities-filter-actions"><button type="submit" class="facilities-primary"><Search :size="16" />Search</button><button type="button" class="facilities-secondary" @click="reset">Reset</button></div>
    </form>
    <p class="facilities-disclaimer"><Info :size="17" /> Bookings are reported by organisers and are not officially confirmed by UTM.</p>
    <div v-if="!loading && !error" class="mb-5">
      <CampusMapTwin
        mode="view"
        title="UTM Campus Digital Twin — Live Venues"
        :pins="twinPins"
      />
    </div>
    <div v-if="loading" class="facilities-state" role="status">Loading facilities…</div>
    <div v-else-if="error" class="facilities-state facilities-error" role="alert">{{ error }} <button type="button" @click="load">Try again</button></div>
    <template v-else>
      <div v-if="!facilities.length" class="facilities-state"><strong>No facilities found</strong><span>Facilities appear when organisers publish upcoming sessions. Try broader filters.</span><button type="button" @click="reset">Reset filters</button></div>
      <ul v-else class="facilities-grid"><li v-for="facility in facilities" :key="facility.venue+facility.location" class="facility-card">
        <div class="facility-main"><div class="facility-visual" aria-hidden="true"><img src="/facility-court.jpg" alt=""></div><div><h2>{{ facility.venue }}</h2><p><MapPin :size="16" /> {{ facility.location }}</p><div class="facility-sports"><span v-for="item in facility.sports" :key="item">{{ label(item) }}</span></div></div></div>
        <div class="facility-bottom"><span><CalendarDays :size="16" /> {{ facility.session_count }} {{ facility.session_count === 1 ? 'session' : 'sessions' }}</span><span class="facility-status">Upcoming</span><a :href="venueLink(facility.venue)">View sessions <ChevronRight :size="16" /></a></div>
      </li></ul>
      <div class="facilities-lower"><section class="facilities-panel"><div class="facilities-panel-header"><h2><CalendarDays :size="19" /> Upcoming bookings</h2><a href="/sports?view=discover">View all <ChevronRight :size="16" /></a></div><p v-if="!upcoming.length" class="facilities-muted">No upcoming sessions for these filters.</p><ul v-else class="facilities-bookings"><li v-for="session in upcoming" :key="session.id"><div class="booking-icon"><Trophy :size="21" /></div><div class="booking-name"><a :href="sessionLink(session.id)">{{ session.title }}</a><small>{{ session.venue }} · {{ session.location }}</small></div><span class="booking-date"><Clock3 :size="16" />{{ dateLabel(session.starts_at) }}</span><span class="booking-count"><Users :size="16" />{{ session.participant_count }} / {{ session.capacity }}</span><span class="booking-status">{{ bookingLabel(session.booking) }}</span></li></ul></section>
        <section class="facilities-panel facilities-info"><div class="facilities-panel-header"><h2><Info :size="19" /> Facility information</h2></div><dl><div><dt>Operating hours</dt><dd>Not provided by organisers</dd></div><div><dt>Booking policy</dt><dd>Organiser reported, not UTM official</dd></div><div><dt>Venue details</dt><dd>Check the linked session for current details</dd></div></dl><p>Bookings are reported by organisers and are not officially confirmed by UTM.</p></section></div>
    </template>
  </div>
</template>

<style scoped>
.facilities-page{min-width:0}.facilities-subtitle{margin:.1rem 0 1.3rem;color:#54635c}.facilities-filter{display:grid;grid-template-columns:1.3fr 1fr .85fr auto;align-items:end;gap:.9rem;padding:1.15rem;background:#fff;border:1px solid #dce5df;border-radius:13px;box-shadow:0 5px 20px #173d2910}.facilities-filter label{display:grid;gap:.45rem;font-size:.85rem;font-weight:700}.facilities-filter input,.facilities-filter select{width:100%;min-width:0;min-height:40px;border:1px solid #cad5ce;border-radius:7px;background:#fff;padding:.55rem .65rem;color:#1d2922;font:inherit;font-weight:500}.facilities-filter-actions{display:flex;gap:.5rem}.facilities-filter button{display:flex;align-items:center;justify-content:center;gap:.35rem;min-height:40px;padding:.55rem .85rem;border-radius:7px;font-weight:700;white-space:nowrap;cursor:pointer}.facilities-primary{border:1px solid #007d5d;background:#007d5d;color:#fff!important}.facilities-secondary{border:1px solid #8ab5a4;background:#fff;color:#00674e!important}.facilities-disclaimer{display:flex;align-items:center;gap:.5rem;margin:1rem 0;color:#52675b;font-size:.85rem}.facilities-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;list-style:none;margin:0;padding:0}.facility-card{min-width:0;padding:1rem;background:#fff;border:1px solid #dce5df;border-radius:13px;box-shadow:0 4px 15px #183d2810}.facility-main{display:flex;align-items:start;gap:.8rem;min-height:115px}.facility-visual{display:grid;place-items:center;flex:none;width:86px;height:86px;border-radius:10px;background:linear-gradient(135deg,#d9f1e5,#b7e1d2);color:#08775b}.facility-main>div:last-child{min-width:0}.facility-main h2{font-size:1rem;margin:.15rem 0 .45rem;line-height:1.3}.facility-main p,.facility-bottom span{display:flex;align-items:center;gap:.3rem;margin:0;color:#55645b;font-size:.78rem}.facility-sports{display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.6rem}.facility-sports span{background:#f0f5f1;border-radius:5px;padding:.2rem .4rem;font-size:.76rem;text-transform:capitalize}.facility-bottom{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap;border-top:1px solid #e7eee9;padding-top:.8rem;margin-top:.8rem}.facility-bottom .facility-status{color:#087455;font-weight:700}.facility-bottom a{display:flex;align-items:center;gap:.1rem;margin-left:auto;padding:.4rem .55rem;border:1px solid #b5d6c6;border-radius:999px;color:#065f47!important;text-decoration:none;font-size:.77rem;font-weight:700;white-space:nowrap}.facilities-lower{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(260px,1fr);gap:1rem;margin-top:1.3rem}.facilities-panel{min-width:0;padding:1rem;background:#fff;border:1px solid #dce5df;border-radius:13px;box-shadow:0 4px 15px #183d2810}.facilities-panel-header{display:flex;align-items:center;justify-content:space-between;gap:.5rem}.facilities-panel-header h2{display:flex;align-items:center;gap:.45rem;margin:0;font-size:1rem}.facilities-panel-header a{display:flex;align-items:center;color:#087455!important;text-decoration:none;font-size:.83rem;font-weight:700;white-space:nowrap}.facilities-bookings{list-style:none;margin:.8rem 0 0;padding:0}.facilities-bookings li{display:flex;align-items:center;gap:.6rem;border-top:1px solid #e7eee9;padding:.7rem 0;font-size:.77rem}.booking-icon{display:grid;place-items:center;flex:none;width:38px;height:38px;border-radius:8px;background:#edf6f1;color:#087455}.booking-name{min-width:0;flex:1}.booking-name a{display:block;color:#1b2922!important;font-weight:700;text-decoration:none}.booking-name small{display:block;margin-top:.2rem;color:#65726a}.booking-date,.booking-count{display:flex;align-items:center;gap:.25rem;white-space:nowrap}.booking-status{background:#e8f3ec;color:#126644;border-radius:7px;padding:.3rem .45rem;white-space:nowrap}.facilities-info dl{margin:.8rem 0}.facilities-info dl div{display:flex;justify-content:space-between;gap:.6rem;border-top:1px solid #e7eee9;padding:.7rem 0;font-size:.8rem}.facilities-info dt{font-weight:700}.facilities-info dd{text-align:right;color:#52635a;margin:0}.facilities-info p,.facilities-muted{color:#5b6a61;font-size:.82rem}.facilities-state{display:flex;flex-direction:column;align-items:center;gap:.5rem;border:1px dashed #cbdcd3;border-radius:12px;padding:2.5rem;text-align:center;color:#5b6a61}.facilities-state button{border:1px solid #008061;border-radius:6px;background:#fff;padding:.5rem .8rem;color:#007456;cursor:pointer}.facilities-error{color:#9c2f2f;border-color:#dbb2b2}@media(max-width:1350px){.facilities-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.facilities-filter{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:850px){.facilities-lower{grid-template-columns:1fr}.facilities-bookings li{flex-wrap:wrap}.booking-name{flex-basis:calc(100% - 50px)}}@media(max-width:600px){.facilities-filter,.facilities-grid{grid-template-columns:1fr}.facilities-filter-actions{justify-content:stretch}.facilities-filter-actions button{flex:1}.facility-main{min-height:0}.booking-status{margin-left:0}}
</style>

<style scoped>
.facilities-page{padding-top:1.05rem}
.facilities-filter{grid-template-columns:1.35fr 1.05fr 1.05fr auto;gap:1.15rem;padding:1.35rem 1.45rem;border-color:#e4e8e5;border-radius:14px;box-shadow:0 5px 18px #173d2909}
.facilities-filter label{font-size:.92rem;gap:.52rem}
.facilities-filter input,.facilities-filter select{height:46px;padding:.65rem .85rem;border-color:#d7dfda;border-radius:8px;font-size:.92rem}
.facilities-filter button{height:46px;min-width:105px;font-size:.9rem}
.facilities-grid{gap:1.15rem}
.facility-card{padding:1.25rem;border-color:#e2e8e3;border-radius:14px;box-shadow:0 5px 20px #193d2910;transition:border-color .15s,box-shadow .15s,transform .15s}
.facility-card:hover{border-color:#8ec8af;box-shadow:0 9px 25px #193d2918;transform:translateY(-2px)}
.facility-card:first-child{border-color:#4ab28c}
.facility-main{min-height:120px;gap:1.05rem}
.facility-visual{position:relative;display:block;width:115px;height:115px;overflow:hidden;border:1px solid #dce5df;border-radius:12px;background:#e8f3ed}
.facility-visual img{width:100%;height:100%;object-fit:cover;display:block}
.facility-main h2{font-size:1.08rem;font-weight:760;margin:.22rem 0 .65rem}
.facility-main p{font-size:.86rem;color:#394940}
.facility-sports{margin-top:.8rem;gap:.4rem}
.facility-sports span{padding:.32rem .55rem;border-radius:999px;background:#f1f5f2;color:#2a3b31;font-size:.8rem}
.facility-bottom{gap:.55rem;min-height:56px;margin-top:1.05rem;padding-top:1.05rem;flex-wrap:nowrap}
.facility-bottom span{font-size:.82rem;color:#23372c}
.facility-bottom .facility-status{color:#087455;font-weight:750}
.facility-bottom a{padding:.55rem .8rem;font-size:.8rem}
.facilities-lower{margin-top:1.7rem;gap:1.25rem}
.facilities-panel{padding:1.35rem 1.5rem;border-color:#e2e8e3;border-radius:14px;box-shadow:0 5px 20px #193d290a}
.facilities-panel-header h2{font-size:1.07rem;font-weight:760}
.facilities-bookings{margin-top:1.05rem}
.facilities-bookings li{gap:.8rem;padding:.95rem 0;font-size:.84rem}
.booking-icon{width:45px;height:45px}
.booking-name a{font-size:.9rem}
.booking-name small{font-size:.8rem}
.booking-status{padding:.4rem .65rem;font-weight:700}
.facilities-info dl div{padding:.9rem 0;font-size:.85rem}
.facilities-disclaimer{margin:.8rem 0 1.05rem;font-size:.82rem}
@media(max-width:1350px){.facilities-filter{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:850px){.facilities-lower{grid-template-columns:1fr}}
@media(max-width:600px){.facilities-filter,.facilities-grid{grid-template-columns:1fr}.facility-visual{width:95px;height:95px}.facility-main{min-height:0}.facility-bottom{flex-wrap:wrap}.facilities-panel{padding:1rem}.booking-status{white-space:normal}}
</style>
