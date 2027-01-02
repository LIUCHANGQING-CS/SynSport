<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  AlertCircle,
  ArrowRight,
  Bell,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  Flag,
  Globe,
  Laptop,
  LifeBuoy,
  Lock,
  LogOut,
  MessageSquare,
  Search,
  ShieldCheck,
  Trash2,
  UserRound,
} from 'lucide-vue-next'
import { api, errorText } from '../sports/sportsApi'

const props = defineProps<{
  initialSettings: { discoverable: boolean; allow_messages: boolean }
}>()

const emit = defineEmits<{ saved: [next: { discoverable: boolean; allow_messages: boolean }] }>()

const form = ref({
  discoverable: props.initialSettings.discoverable,
  allow_messages: props.initialSettings.allow_messages,
})
const savedSnapshot = ref({ ...form.value })
const saving = ref(false)
const signingOut = ref(false)
const error = ref('')
const notice = ref('')

const account = ref<{ account_code: string; role: string } | null>(null)
const profileMeta = ref<{
  exists: boolean
  display_name: string
  visibility: 'private' | 'members'
  share_availability: boolean
  share_contact: boolean
} | null>(null)

type ActiveSession = { session_ref: string; expires_at: string; current: boolean }
type MyReport = { id: number; target_type: string; target_ref: string; reason: string; details: string; status: string; created_at: string }

const sessions = ref<ActiveSession[]>([])
const sessionBusy = ref(false)
const myReports = ref<MyReport[]>([])
const reportForm = ref({
  target_type: 'activity' as 'activity' | 'member' | 'message' | 'club' | 'tournament',
  target_ref: '',
  reason: 'no_show' as 'no_show' | 'cancellation' | 'harassment' | 'spam' | 'safety' | 'other',
  details: '',
})
const reportBusy = ref(false)
const dateFmt = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kuala_Lumpur' })

async function loadSessions() {
  try {
    sessions.value = (await api<{ sessions: ActiveSession[] }>('account/sessions')).sessions
  } catch {  }
}

async function loadMyReports() {
  try {
    myReports.value = (await api<{ reports: MyReport[] }>('reports/mine')).reports
  } catch {  }
}

async function revokeSession(refId: string) {
  sessionBusy.value = true
  error.value = ''
  notice.value = ''
  try {
    await api('account/sessions/' + encodeURIComponent(refId), 'DELETE')
    notice.value = 'Session revoked.'
    await loadSessions()
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    sessionBusy.value = false
  }
}

async function revokeOthers() {
  sessionBusy.value = true
  error.value = ''
  notice.value = ''
  try {
    const res = await api<{ revoked: number }>('account/sessions/others', 'DELETE')
    notice.value = res.revoked ? `Signed out ${res.revoked} other session(s).` : 'No other active sessions found.'
    await loadSessions()
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    sessionBusy.value = false
  }
}

async function submitReport() {
  reportBusy.value = true
  error.value = ''
  notice.value = ''
  try {
    const created = await api<{ id: number }>('reports', 'POST', {
      ...reportForm.value,
      target_ref: reportForm.value.target_ref.trim(),
      details: reportForm.value.details.trim(),
    })
    reportForm.value.target_ref = ''
    reportForm.value.details = ''
    notice.value = `Report #${created.id} submitted for review.`
    await loadMyReports()
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    reportBusy.value = false
  }
}

const dirty = computed(
  () =>
    form.value.discoverable !== savedSnapshot.value.discoverable ||
    form.value.allow_messages !== savedSnapshot.value.allow_messages,
)

onMounted(async () => {
  const [meRes, profRes] = await Promise.allSettled([
    api<{ account_code: string; role: string }>('auth/me'),
    api<{
      profile: {
        display_name: string
        visibility: 'private' | 'members'
        share_availability: boolean
        share_contact: boolean
      } | null
    }>('sports/profiles/me'),
  ])
  if (meRes.status === 'fulfilled') account.value = meRes.value
  if (profRes.status === 'fulfilled') {
    const p = profRes.value.profile
    profileMeta.value = p
      ? {
          exists: true,
          display_name: p.display_name,
          visibility: p.visibility,
          share_availability: p.share_availability,
          share_contact: p.share_contact,
        }
      : {
          exists: false,
          display_name: '',
          visibility: 'private',
          share_availability: false,
          share_contact: false,
        }
  }
  await Promise.all([loadSessions(), loadMyReports()])
})

async function save() {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    const updated = await api<{ discoverable: boolean; allow_messages: boolean }>(
      'community/settings',
      'PUT',
      form.value,
    )
    form.value = { discoverable: updated.discoverable, allow_messages: updated.allow_messages }
    savedSnapshot.value = { ...form.value }
    emit('saved', { ...form.value })
    notice.value = 'Privacy and messaging preferences saved.'
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    saving.value = false
  }
}

async function signOut() {
  signingOut.value = true
  error.value = ''
  try {
    await api('auth/logout', 'POST')
    location.assign('/')
  } catch (cause) {
    error.value = errorText(cause)
  } finally {
    signingOut.value = false
  }
}</script>

<template>
  <div class="set-layout">
    <div v-if="error" class="set-alert is-error" role="alert">
      <AlertCircle :size="17" aria-hidden="true" />
      <span>{{ error }}</span>
    </div>
    <div v-if="notice" class="set-alert is-success" role="status">
      <CheckCircle2 :size="17" aria-hidden="true" />
      <span>{{ notice }}</span>
    </div>

    
    <section class="set-card" aria-labelledby="set-privacy-title">
      <header class="set-card-head">
        <span class="set-card-icon" aria-hidden="true"><ShieldCheck :size="18" /></span>
        <div class="set-card-titles">
          <h2 id="set-privacy-title">Visibility &amp; messaging</h2>
          <p>Control whether verified UTM members can find you in partner search or send direct messages.</p>
        </div>
        <span v-if="dirty" class="set-dirty-pill">Unsaved changes</span>
      </header>

      <form class="set-card-body" @submit.prevent="save">
        <label class="set-toggle-row">
          <span class="set-row-icon" aria-hidden="true"><Search :size="16" /></span>
          <span class="set-row-copy">
            <strong>Show my member profile in partner search</strong>
            <small>
              When enabled, members can discover your sports profile if its visibility is set to Verified UTM members.
            </small>
          </span>
          <span class="set-switch">
            <input v-model="form.discoverable" type="checkbox" :disabled="saving">
            <span class="set-switch-track" aria-hidden="true"></span>
          </span>
        </label>

        <label class="set-toggle-row">
          <span class="set-row-icon" aria-hidden="true"><MessageSquare :size="16" /></span>
          <span class="set-row-copy">
            <strong>Allow members to message me</strong>
            <small>
              Let other verified UTM members start a direct conversation with you. Existing conversations remain readable.
            </small>
          </span>
          <span class="set-switch">
            <input v-model="form.allow_messages" type="checkbox" :disabled="saving">
            <span class="set-switch-track" aria-hidden="true"></span>
          </span>
        </label>

        <div class="set-card-foot">
          <span class="set-foot-note">Saved to your SynSport account immediately.</span>
          <button type="submit" class="set-btn-primary" :disabled="saving || !dirty">
            {{ saving ? 'Saving…' : 'Save settings' }}
          </button>
        </div>
      </form>
    </section>

    
    <section class="set-card" aria-labelledby="set-profile-title">
      <header class="set-card-head">
        <span class="set-card-icon tone-teal" aria-hidden="true"><UserRound :size="18" /></span>
        <div class="set-card-titles">
          <h2 id="set-profile-title">Profile visibility summary</h2>
          <p>These fields are configured in Sports profile and determine what appears when others view you.</p>
        </div>
        <a href="/sports?view=profile" class="set-link-btn">
          Edit profile
          <ArrowRight :size="14" aria-hidden="true" />
        </a>
      </header>

      <div class="set-card-body">
        <dl class="set-kv-grid">
          <div>
            <dt>Profile visibility</dt>
            <dd>
              <span
                class="set-pill"
                :class="profileMeta?.exists && profileMeta.visibility === 'members' ? 'is-on' : 'is-off'"
              >
                <Eye v-if="profileMeta?.exists && profileMeta.visibility === 'members'" :size="12" aria-hidden="true" />
                <Lock v-else :size="12" aria-hidden="true" />
                {{
                  !profileMeta
                    ? 'Loading…'
                    : !profileMeta.exists
                      ? 'Not created yet'
                      : profileMeta.visibility === 'members'
                        ? 'Verified UTM members'
                        : 'Only me'
                }}
              </span>
            </dd>
          </div>
          <div>
            <dt>Weekly availability</dt>
            <dd>
              <span class="set-pill" :class="profileMeta?.share_availability ? 'is-on' : 'is-off'">
                {{ !profileMeta ? 'Loading…' : profileMeta.share_availability ? 'Shared with members' : 'Private' }}
              </span>
            </dd>
          </div>
          <div>
            <dt>Contact details</dt>
            <dd>
              <span class="set-pill" :class="profileMeta?.share_contact ? 'is-on' : 'is-off'">
                {{ !profileMeta ? 'Loading…' : profileMeta.share_contact ? 'Shared with members' : 'Private' }}
              </span>
            </dd>
          </div>
        </dl>
      </div>
    </section>

    
    <section class="set-card" aria-labelledby="set-account-title">
      <header class="set-card-head">
        <span class="set-card-icon tone-amber" aria-hidden="true"><Lock :size="18" /></span>
        <div class="set-card-titles">
          <h2 id="set-account-title">Account &amp; session</h2>
          <p>Your campus identity, verification status, and active browser session.</p>
        </div>
      </header>

      <div class="set-card-body">
        <dl class="set-kv-grid">
          <div>
            <dt>Member code</dt>
            <dd class="is-mono">{{ account?.account_code || '—' }}</dd>
          </div>
          <div>
            <dt>Email verification</dt>
            <dd>
              <span class="set-pill is-on">
                <CheckCircle2 :size="12" aria-hidden="true" />
                Verified student account
              </span>
            </dd>
          </div>
          <div>
            <dt>Campus timezone</dt>
            <dd class="is-inline">
              <Globe :size="14" aria-hidden="true" />
              Asia/Kuala_Lumpur (MYT)
            </dd>
          </div>
        </dl>

        <div class="set-card-foot">
          <span class="set-foot-note">End your current session on this browser.</span>
          <button type="button" class="set-btn-danger" :disabled="signingOut" @click="signOut">
            <LogOut :size="15" aria-hidden="true" />
            <span>{{ signingOut ? 'Signing out…' : 'Sign out' }}</span>
          </button>
        </div>
      </div>
    </section>

    
    <section class="set-card" aria-labelledby="set-sessions-title">
      <header class="set-card-head">
        <span class="set-card-icon tone-teal" aria-hidden="true"><Laptop :size="18" /></span>
        <div class="set-card-titles">
          <h2 id="set-sessions-title">Active browser sessions</h2>
          <p>Review signed-in sessions and revoke access from any other device immediately.</p>
        </div>
        <button
          v-if="sessions.some(s => !s.current)"
          type="button"
          class="set-btn-danger"
          :disabled="sessionBusy"
          @click="revokeOthers"
        >
          Sign out other devices
        </button>
      </header>
      <div class="set-card-body">
        <ul v-if="sessions.length" class="set-session-list">
          <li v-for="s in sessions" :key="s.session_ref" class="set-session-row">
            <span class="set-row-icon" aria-hidden="true"><Laptop :size="15" /></span>
            <div class="set-row-copy">
              <strong>
                Session <span class="is-mono">{{ s.session_ref }}</span>
                <span v-if="s.current" class="set-pill is-on">Current</span>
              </strong>
              <small>Expires {{ dateFmt.format(new Date(s.expires_at)) }} MYT</small>
            </div>
            <button
              v-if="!s.current"
              type="button"
              class="set-revoke-btn"
              :disabled="sessionBusy"
              @click="revokeSession(s.session_ref)"
            >
              <Trash2 :size="13" aria-hidden="true" />
              Revoke
            </button>
          </li>
        </ul>
        <p v-else class="set-foot-note">No active sessions loaded.</p>

        <div class="set-card-foot">
          <span class="set-foot-note">Download a JSON copy of your profile, sessions, messages, and records.</span>
          <a href="/api/account/export" download class="set-link-btn">
            <Download :size="14" aria-hidden="true" />
            Export my data (JSON)
          </a>
        </div>
      </div>
    </section>

    
    <section class="set-card" aria-labelledby="set-report-title">
      <header class="set-card-head">
        <span class="set-card-icon tone-amber" aria-hidden="true"><Flag :size="18" /></span>
        <div class="set-card-titles">
          <h2 id="set-report-title">Report an issue or concern</h2>
          <p>Flag a session, member, club, tournament, or message for administrator review.</p>
        </div>
      </header>
      <div class="set-card-body">
        <form class="set-report-form" @submit.prevent="submitReport">
          <div class="set-report-grid">
            <label class="set-field">
              <span>Target type</span>
              <select v-model="reportForm.target_type">
                <option value="activity">Session</option>
                <option value="member">Member</option>
                <option value="message">Message</option>
                <option value="club">Club</option>
                <option value="tournament">Tournament</option>
              </select>
            </label>
            <label class="set-field">
              <span>Target ID / code</span>
              <input v-model.trim="reportForm.target_ref" required maxlength="80" placeholder="e.g. SS0002 or session #12">
            </label>
            <label class="set-field">
              <span>Reason</span>
              <select v-model="reportForm.reason">
                <option value="no_show">Repeated no-show</option>
                <option value="cancellation">Last-minute cancellation</option>
                <option value="harassment">Harassment or misconduct</option>
                <option value="spam">Spam</option>
                <option value="safety">Safety concern</option>
                <option value="other">Other</option>
              </select>
            </label>
          </div>
          <label class="set-field">
            <span>Details</span>
            <textarea v-model="reportForm.details" required minlength="10" maxlength="2000" rows="3" placeholder="Provide clear details so an administrator can review this report."></textarea>
          </label>
          <div class="set-card-foot">
            <span class="set-foot-note">Reports are reviewed privately and logged in the audit trail.</span>
            <button type="submit" class="set-btn-primary" :disabled="reportBusy || !reportForm.target_ref.trim() || reportForm.details.trim().length < 10">
              {{ reportBusy ? 'Submitting…' : 'Submit report' }}
            </button>
          </div>
        </form>

        <div v-if="myReports.length" class="set-my-reports">
          <h3>Your submitted reports</h3>
          <ul>
            <li v-for="r in myReports" :key="r.id">
              <span><strong>#{{ r.id }}</strong> · {{ r.target_type }}:{{ r.target_ref }} · {{ r.reason.replaceAll('_', ' ') }}</span>
              <span class="set-pill" :class="r.status === 'resolved' ? 'is-on' : 'is-off'">{{ r.status }}</span>
            </li>
          </ul>
        </div>
      </div>
    </section>

    
    <section class="set-links-grid" aria-label="Related settings and help">
      <a href="/notifications" class="set-quick-card">
        <span class="set-quick-icon" aria-hidden="true"><Bell :size="17" /></span>
        <div>
          <strong>Notifications</strong>
          <small>Review session alerts, replies, and updates.</small>
        </div>
        <ArrowRight :size="15" class="set-quick-arrow" aria-hidden="true" />
      </a>
      <a href="/ticket" class="set-quick-card">
        <span class="set-quick-icon" aria-hidden="true"><LifeBuoy :size="17" /></span>
        <div>
          <strong>Ticket centre</strong>
          <small>Contact support or report an issue.</small>
        </div>
        <ArrowRight :size="15" class="set-quick-arrow" aria-hidden="true" />
      </a>
      <a href="/privacy" class="set-quick-card">
        <span class="set-quick-icon" aria-hidden="true"><FileText :size="17" /></span>
        <div>
          <strong>Privacy policy</strong>
          <small>Learn how SynSport handles your data.</small>
        </div>
        <ArrowRight :size="15" class="set-quick-arrow" aria-hidden="true" />
      </a>
    </section>
  </div>
</template>

<style scoped>
.set-layout {
  display: grid;
  gap: 1.15rem;
  max-width: 58rem;
  margin-top: 1.25rem;
}

.set-alert {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.75rem 1rem;
  border-radius: 0.65rem;
  font-size: 0.82rem;
  font-weight: 550;
}

.set-alert.is-error {
  border: 1px solid #ecc6bc;
  background: #fff4f1;
  color: #8f311d;
}

.set-alert.is-success {
  border: 1px solid #b9e0cc;
  background: #f0faf4;
  color: #075f42;
}

.set-card {
  border: 1px solid #e1e8e4;
  border-radius: 0.9rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
  overflow: hidden;
}

.set-card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.85rem;
  padding: 1.1rem 1.35rem;
  border-bottom: 1px solid #eef2ef;
  background: #fcfdfc;
}

.set-card-icon {
  display: grid;
  width: 2.3rem;
  height: 2.3rem;
  flex: none;
  place-items: center;
  border-radius: 0.6rem;
  background: #e8f4ee;
  color: #06744f;
}

.set-card-icon.tone-teal {
  background: #e6f4f2;
  color: #0d6f67;
}

.set-card-icon.tone-amber {
  background: #fef5e2;
  color: #b45309;
}

.set-card-titles {
  flex: 1;
  min-width: 12rem;
}

.set-card-titles h2 {
  color: #13221b;
  font-size: 0.96rem;
  font-weight: 750;
  letter-spacing: -0.015em;
}

.set-card-titles p {
  margin-top: 0.14rem;
  color: #63736a;
  font-size: 0.78rem;
}

.set-dirty-pill {
  padding: 0.2rem 0.58rem;
  border-radius: 999px;
  background: #fef3c7;
  color: #92400e;
  font-size: 0.7rem;
  font-weight: 700;
}

.set-card-body {
  display: grid;
  gap: 0.9rem;
  padding: 1.2rem 1.35rem;
}

.set-toggle-row {
  display: flex;
  align-items: center;
  gap: 0.9rem;
  padding: 0.9rem 1rem;
  border: 1px solid #e5ece8;
  border-radius: 0.75rem;
  background: #fafcfb;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.set-toggle-row:hover {
  border-color: #c9dad0;
  background: #f5faf7;
}

.set-row-icon {
  display: grid;
  width: 2rem;
  height: 2rem;
  flex: none;
  place-items: center;
  border-radius: 0.5rem;
  background: #ffffff;
  border: 1px solid #e1e8e4;
  color: #466053;
}

.set-row-copy {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 0.18rem;
}

.set-row-copy strong {
  color: #14241c;
  font-size: 0.85rem;
  font-weight: 650;
}

.set-row-copy small {
  color: #63736a;
  font-size: 0.75rem;
  line-height: 1.4;
}

.set-switch {
  position: relative;
  display: inline-flex;
  flex: none;
  width: 2.65rem;
  height: 1.5rem;
}

.set-switch input {
  position: absolute;
  inset: 0;
  margin: 0;
  opacity: 0;
  cursor: pointer;
  z-index: 1;
}

.set-switch-track {
  position: relative;
  width: 100%;
  height: 100%;
  border-radius: 999px;
  background: #cfd9d3;
  transition: background-color 0.18s ease;
}

.set-switch-track::after {
  position: absolute;
  top: 0.18rem;
  left: 0.18rem;
  width: 1.14rem;
  height: 1.14rem;
  border-radius: 999px;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 20%);
  content: '';
  transition: transform 0.18s ease;
}

.set-switch input:checked + .set-switch-track {
  background: #06744f;
}

.set-switch input:checked + .set-switch-track::after {
  transform: translateX(1.15rem);
}

.set-switch input:focus-visible + .set-switch-track {
  outline: 2px solid #06744f;
  outline-offset: 2px;
}

.set-kv-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.85rem;
  margin: 0;
}

.set-kv-grid > div {
  display: grid;
  gap: 0.35rem;
  padding: 0.85rem 0.95rem;
  border: 1px solid #e7ede9;
  border-radius: 0.7rem;
  background: #fafcfb;
}

.set-kv-grid dt {
  color: #6b7b72;
  font-size: 0.72rem;
  font-weight: 600;
}

.set-kv-grid dd {
  color: #13221b;
  font-size: 0.83rem;
  font-weight: 650;
}

.set-kv-grid dd.is-mono {
  font-variant-numeric: tabular-nums;
  font-size: 0.95rem;
  font-weight: 750;
}

.set-kv-grid dd.is-inline {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.set-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  width: fit-content;
  padding: 0.18rem 0.55rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 650;
}

.set-pill.is-on {
  background: #dff3e9;
  color: #056343;
}

.set-pill.is-off {
  background: #eef2f0;
  color: #5b6b62;
}

.set-card-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding-top: 0.9rem;
  border-top: 1px solid #eef2ef;
}

.set-foot-note {
  color: #6d7d74;
  font-size: 0.76rem;
}

.set-btn-primary,
.set-btn-danger,
.set-link-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  height: 2.25rem;
  padding: 0 0.95rem;
  border-radius: 0.55rem;
  font-size: 0.79rem;
  font-weight: 650;
  white-space: nowrap;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.set-btn-primary {
  background: #06744f;
  color: #ffffff;
}

.set-btn-primary:hover:not(:disabled) {
  background: #055f41;
}

.set-btn-primary:disabled {
  background: #cfd9d3;
  color: #ffffff;
  cursor: not-allowed;
}

.set-btn-danger {
  border: 1px solid #ecc6bc;
  background: #fff5f2;
  color: #9b3421;
}

.set-btn-danger:hover:not(:disabled) {
  background: #ffe8e1;
}

.set-link-btn {
  border: 1px solid #d5e0da;
  background: #ffffff;
  color: #1c3327;
}

.set-link-btn:hover {
  background: #f2f7f4;
}

.set-links-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.85rem;
}

.set-quick-card {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 1rem 1.05rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.8rem;
  background: #ffffff;
  color: inherit;
  box-shadow: 0 1px 3px rgb(15 41 28 / 3%);
  transition: border-color 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
}

.set-quick-card:hover {
  border-color: #c2d6ca;
  box-shadow: 0 6px 16px rgb(15 41 28 / 6%);
  transform: translateY(-1px);
}

.set-quick-icon {
  display: grid;
  width: 2.2rem;
  height: 2.2rem;
  flex: none;
  place-items: center;
  border-radius: 0.55rem;
  background: #eff6f2;
  color: #06744f;
}

.set-quick-card div {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 0.12rem;
}

.set-quick-card strong {
  color: #13221b;
  font-size: 0.83rem;
  font-weight: 700;
}

.set-quick-card small {
  color: #66766d;
  font-size: 0.72rem;
  line-height: 1.35;
}

.set-quick-arrow {
  flex: none;
  color: #829389;
}

@media (max-width: 780px) {
  .set-kv-grid,
  .set-links-grid,
  .set-report-grid {
    grid-template-columns: 1fr;
  }
}

.set-session-list {
  display: grid;
  gap: 0.55rem;
  list-style: none;
  margin: 0;
  padding: 0;
}

.set-session-row {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.75rem 0.9rem;
  border: 1px solid #e5ece8;
  border-radius: 0.65rem;
  background: #fafcfb;
}

.set-session-row strong {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
}

.set-revoke-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  height: 1.9rem;
  padding: 0 0.65rem;
  border: 1px solid #ecc6bc;
  border-radius: 0.45rem;
  background: #fff5f2;
  color: #9b3421;
  font-size: 0.73rem;
  font-weight: 650;
}

.set-report-form {
  display: grid;
  gap: 0.85rem;
}

.set-report-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.75rem;
}

.set-field {
  display: grid;
  gap: 0.35rem;
}

.set-field span {
  color: #25382e;
  font-size: 0.77rem;
  font-weight: 650;
}

.set-field input,
.set-field select,
.set-field textarea {
  width: 100%;
  min-width: 0;
  padding: 0.55rem 0.7rem;
  border: 1px solid #d5dfd9;
  border-radius: 0.55rem;
  background: #ffffff;
  color: #13221b;
  font: inherit;
  font-size: 0.82rem;
  outline: none;
}

.set-field input:focus,
.set-field select:focus,
.set-field textarea:focus {
  border-color: #0b7b56;
  box-shadow: 0 0 0 3px rgb(11 123 86 / 10%);
}

.set-my-reports {
  display: grid;
  gap: 0.5rem;
  padding-top: 0.85rem;
  border-top: 1px solid #eef2ef;
}

.set-my-reports h3 {
  font-size: 0.8rem;
  font-weight: 700;
  color: #21342b;
}

.set-my-reports ul {
  display: grid;
  gap: 0.4rem;
  list-style: none;
  margin: 0;
  padding: 0;
}

.set-my-reports li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.5rem 0.7rem;
  border: 1px solid #e7ede9;
  border-radius: 0.5rem;
  background: #fafcfb;
  font-size: 0.77rem;
  color: #364940;
}
</style>
