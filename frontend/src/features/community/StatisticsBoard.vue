<script setup lang="ts">
import { computed } from 'vue'
import {
  Activity,
  AlertCircle,
  ArrowRight,
  CalendarCheck2,
  CalendarPlus,
  CheckCircle2,
  ClipboardCheck,
  Clock3,
  ShieldCheck,
  XCircle,
} from 'lucide-vue-next'

type Stats = {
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

const props = defineProps<{ stats: Stats }>()

const num = (value?: number) => value ?? 0

const organized = computed(() => num(props.stats.organized))
const upcoming = computed(() => num(props.stats.upcoming))
const sports = computed(() => num(props.stats.sports))
const joined = computed(() => num(props.stats.joined))
const waitlisted = computed(() => num(props.stats.waitlisted))
const attended = computed(() => num(props.stats.attended))
const absent = computed(() => num(props.stats.absent))
const disputed = computed(() => num(props.stats.disputed))
const pending = computed(() => num(props.stats.pending))
const completed = computed(() => num(props.stats.completed))
const organizedAttendance = computed(() => num(props.stats.organized_attendance))

const decided = computed(() => attended.value + absent.value)
const attendanceRate = computed(() =>
  decided.value > 0 ? Math.round((attended.value / decided.value) * 100) : null,
)

const breakdownTotal = computed(() => attended.value + absent.value + pending.value + disputed.value)

function pct(count: number) {
  if (!breakdownTotal.value) return 0
  return Math.round((count / breakdownTotal.value) * 100)
}

const breakdownRows = computed(() => [
  { key: 'attended', label: 'Verified attended', count: attended.value, pct: pct(attended.value), color: '#06744f', icon: CheckCircle2 },
  { key: 'absent', label: 'Recorded absent', count: absent.value, pct: pct(absent.value), color: '#c24136', icon: XCircle },
  { key: 'pending', label: 'Awaiting attendance', count: pending.value, pct: pct(pending.value), color: '#8fa096', icon: Clock3 },
  { key: 'disputed', label: 'Correction requested', count: disputed.value, pct: pct(disputed.value), color: '#d97706', icon: AlertCircle },
])

const kpiCards = computed(() => [
  {
    key: 'attended',
    label: 'Verified attended',
    value: attended.value,
    hint: attendanceRate.value === null ? 'No decided records yet' : `${attendanceRate.value}% attendance rate`,
    icon: CheckCircle2,
    tone: 'emerald',
  },
  {
    key: 'joined',
    label: 'Confirmed RSVPs',
    value: joined.value,
    hint: waitlisted.value ? `${waitlisted.value} waitlisted` : 'Active & past bookings',
    icon: CalendarCheck2,
    tone: 'teal',
  },
  {
    key: 'organized',
    label: 'Organised sessions',
    value: organized.value,
    hint: upcoming.value ? `${upcoming.value} upcoming` : 'No upcoming sessions',
    icon: CalendarPlus,
    tone: 'emerald',
  },
  {
    key: 'sports',
    label: 'Sports organised',
    value: sports.value,
    hint: sports.value === 1 ? '1 sport category' : `${sports.value} sport categories`,
    icon: Activity,
    tone: 'amber',
  },
])

const secondaryMetrics = computed(() => [
  { label: 'Attendance places recorded', value: organizedAttendance.value, hint: 'Across your organised sessions', icon: ClipboardCheck },
  { label: 'Upcoming organised', value: upcoming.value, hint: 'Published future sessions', icon: CalendarPlus },
  { label: 'Completed participations', value: completed.value, hint: 'Finished sessions you joined', icon: CheckCircle2 },
  { label: 'Waitlisted RSVPs', value: waitlisted.value, hint: 'Awaiting an open spot', icon: Clock3 },
])</script>

<template>
  <div class="stat-board">
    <section class="stat-kpis" aria-label="Key statistics">
      <article v-for="card in kpiCards" :key="card.key" class="stat-kpi-card" :class="'tone-' + card.tone">
        <div class="stat-kpi-head">
          <span class="stat-kpi-label">{{ card.label }}</span>
          <span class="stat-kpi-icon" aria-hidden="true">
            <component :is="card.icon" :size="17" />
          </span>
        </div>
        <strong class="stat-kpi-value">{{ card.value }}</strong>
        <span class="stat-kpi-hint">{{ card.hint }}</span>
      </article>
    </section>

    <div class="stat-split">
      <section class="stat-panel" aria-labelledby="attendance-breakdown-title">
        <header class="stat-panel-head">
          <div>
            <h2 id="attendance-breakdown-title">Attendance breakdown</h2>
            <p>Verified participation outcomes for your completed sessions.</p>
          </div>
          <div class="stat-rate-pill">
            <span>Rate</span>
            <strong>{{ attendanceRate === null ? '—' : attendanceRate + '%' }}</strong>
          </div>
        </header>

        <div class="stat-bar-wrap" aria-hidden="true">
          <div v-if="breakdownTotal > 0" class="stat-stacked-bar">
            <span
              v-for="row in breakdownRows.filter(item => item.count > 0)"
              :key="row.key"
              :style="{ width: row.pct + '%', backgroundColor: row.color }"
              :title="`${row.label}: ${row.count}`"
            ></span>
          </div>
          <div v-else class="stat-stacked-bar is-empty"></div>
        </div>

        <ul class="stat-breakdown-list">
          <li v-for="row in breakdownRows" :key="row.key">
            <span class="stat-dot" :style="{ backgroundColor: row.color }" aria-hidden="true"></span>
            <component :is="row.icon" :size="15" class="stat-row-icon" aria-hidden="true" />
            <span class="stat-row-label">{{ row.label }}</span>
            <strong class="stat-row-count">{{ row.count }}</strong>
            <small class="stat-row-pct">{{ breakdownTotal > 0 ? row.pct + '%' : '—' }}</small>
          </li>
        </ul>

        <p v-if="!breakdownTotal" class="stat-empty-note">
          Once you complete a session and the organiser records attendance, your breakdown will appear here.
        </p>
      </section>

      <section class="stat-panel" aria-labelledby="activity-summary-title">
        <header class="stat-panel-head">
          <div>
            <h2 id="activity-summary-title">Organising &amp; records</h2>
            <p>Operational counts across your sessions and RSVPs.</p>
          </div>
        </header>

        <dl class="stat-detail-list">
          <div v-for="item in secondaryMetrics" :key="item.label">
            <span class="stat-detail-icon" aria-hidden="true">
              <component :is="item.icon" :size="16" />
            </span>
            <div class="stat-detail-copy">
              <dt>{{ item.label }}</dt>
              <small>{{ item.hint }}</small>
            </div>
            <dd>{{ item.value }}</dd>
          </div>
        </dl>

        <div class="stat-panel-links">
          <a href="/sports?view=manage" class="stat-action-link">
            Manage sessions
            <ArrowRight :size="14" aria-hidden="true" />
          </a>
          <a href="/history" class="stat-action-link is-secondary">
            Activity history
            <ArrowRight :size="14" aria-hidden="true" />
          </a>
        </div>
      </section>
    </div>

    <p class="stat-trust-note">
      <ShieldCheck :size="15" aria-hidden="true" />
      Private counts from your session records. Only organiser-verified attendance counts as present or absent; open correction requests are counted separately.
    </p>
  </div>
</template>

<style scoped>
.stat-board {
  display: grid;
  gap: 1.25rem;
  margin-top: 1.25rem;
}

.stat-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(12.5rem, 1fr));
  gap: 0.9rem;
}

.stat-kpi-card {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  padding: 1.15rem 1.2rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.85rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.stat-kpi-card:hover {
  border-color: #c8d9cf;
  box-shadow: 0 6px 18px rgb(15 41 28 / 6%);
}

.stat-kpi-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.stat-kpi-label {
  color: #53645b;
  font-size: 0.78rem;
  font-weight: 600;
}

.stat-kpi-icon {
  display: grid;
  width: 2rem;
  height: 2rem;
  flex: none;
  place-items: center;
  border-radius: 0.55rem;
  background: #edf6f1;
  color: #06744f;
}

.stat-kpi-card.tone-amber .stat-kpi-icon {
  background: #fef5e2;
  color: #b45309;
}

.stat-kpi-card.tone-teal .stat-kpi-icon {
  background: #e6f4f2;
  color: #0d6f67;
}

.stat-kpi-value {
  color: #12211a;
  font-size: 1.95rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.05;
  font-variant-numeric: tabular-nums;
}

.stat-kpi-hint {
  margin-top: auto;
  color: #77877e;
  font-size: 0.73rem;
}

.stat-split {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

.stat-panel {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem 1.35rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.85rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
}

.stat-panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.stat-panel-head h2 {
  color: #13221b;
  font-size: 0.98rem;
  font-weight: 750;
  letter-spacing: -0.015em;
}

.stat-panel-head p {
  margin-top: 0.18rem;
  color: #63736a;
  font-size: 0.77rem;
}

.stat-rate-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  flex: none;
  padding: 0.28rem 0.65rem;
  border: 1px solid #d5e5dc;
  border-radius: 999px;
  background: #f3f9f6;
  font-size: 0.72rem;
}

.stat-rate-pill span {
  color: #556b60;
  font-weight: 600;
}

.stat-rate-pill strong {
  color: #06744f;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.stat-stacked-bar {
  display: flex;
  height: 0.65rem;
  overflow: hidden;
  border-radius: 999px;
  background: #edf2ef;
}

.stat-stacked-bar span {
  display: block;
  height: 100%;
  transition: width 0.35s ease;
}

.stat-stacked-bar.is-empty {
  background: repeating-linear-gradient(
    -45deg,
    #eef3f0,
    #eef3f0 6px,
    #e4ece7 6px,
    #e4ece7 12px
  );
}

.stat-breakdown-list {
  display: grid;
  list-style: none;
  margin: 0;
  padding: 0;
}

.stat-breakdown-list li {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.62rem 0;
  border-bottom: 1px solid #eef2ef;
  font-size: 0.82rem;
}

.stat-breakdown-list li:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}

.stat-dot {
  width: 0.5rem;
  height: 0.5rem;
  flex: none;
  border-radius: 999px;
}

.stat-row-icon {
  flex: none;
  color: #7c8b83;
}

.stat-row-label {
  flex: 1;
  min-width: 0;
  color: #273930;
  font-weight: 550;
}

.stat-row-count {
  color: #13221b;
  font-size: 0.88rem;
  font-weight: 750;
  font-variant-numeric: tabular-nums;
}

.stat-row-pct {
  width: 2.5rem;
  color: #7b8a82;
  font-size: 0.74rem;
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.stat-empty-note {
  padding: 0.65rem 0.8rem;
  border-radius: 0.55rem;
  background: #f7faf8;
  color: #63736a;
  font-size: 0.76rem;
  line-height: 1.45;
}

.stat-detail-list {
  display: grid;
  margin: 0;
}

.stat-detail-list > div {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.65rem 0;
  border-bottom: 1px solid #eef2ef;
}

.stat-detail-list > div:last-child {
  border-bottom: 0;
}

.stat-detail-icon {
  display: grid;
  width: 2.15rem;
  height: 2.15rem;
  flex: none;
  place-items: center;
  border-radius: 0.55rem;
  background: #f4f7f5;
  color: #4f6459;
}

.stat-detail-copy {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 0.1rem;
}

.stat-detail-copy dt {
  color: #182920;
  font-size: 0.82rem;
  font-weight: 650;
}

.stat-detail-copy small {
  color: #75847c;
  font-size: 0.72rem;
}

.stat-detail-list dd {
  color: #12211a;
  font-size: 1.2rem;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.stat-panel-links {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  margin-top: auto;
  padding-top: 0.75rem;
  border-top: 1px solid #eef2ef;
}

.stat-action-link {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 2.1rem;
  padding: 0 0.8rem;
  border-radius: 0.5rem;
  background: #06744f;
  color: #ffffff;
  font-size: 0.76rem;
  font-weight: 650;
  white-space: nowrap;
  transition: background-color 0.15s ease;
}

.stat-action-link:hover {
  background: #055f41;
}

.stat-action-link.is-secondary {
  border: 1px solid #d5e0da;
  background: #ffffff;
  color: #1e3328;
}

.stat-action-link.is-secondary:hover {
  background: #f3f7f5;
}

.stat-trust-note {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 1rem;
  border: 1px solid #e4ece7;
  border-radius: 0.65rem;
  background: #f7faf8;
  color: #55675e;
  font-size: 0.78rem;
}

.stat-trust-note svg {
  flex: none;
  color: #06744f;
}

@media (max-width: 860px) {
  .stat-split {
    grid-template-columns: 1fr;
  }
}
</style>
