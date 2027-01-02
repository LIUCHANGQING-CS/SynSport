<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  ArrowRight,
  Award,
  CalendarPlus,
  CheckCircle2,
  Crown,
  Lock,
  ShieldCheck,
  Sparkles,
  Trophy,
  UserCheck,
} from 'lucide-vue-next'

type Achievement = {
  name: string
  description: string
  earned: boolean
  progress: number
  target: number
}

const props = defineProps<{
  achievements: Achievement[]
}>()

const filter = ref<'all' | 'earned' | 'progress' | 'locked'>('all')

const metaByName: Record<
  string,
  { category: string; icon: typeof Award; href: string; cta: string; tone: 'emerald' | 'amber' | 'teal' }
> = {
  'Ready to play': {
    category: 'Profile',
    icon: UserCheck,
    href: '/sports?view=profile',
    cta: 'Open profile',
    tone: 'teal',
  },
  'Game organiser': {
    category: 'Organising',
    icon: CalendarPlus,
    href: '/sports?view=manage',
    cta: 'Manage sessions',
    tone: 'emerald',
  },
  'Regular organiser': {
    category: 'Organising',
    icon: Crown,
    href: '/sports?view=manage',
    cta: 'Host a session',
    tone: 'amber',
  },
  'Played together': {
    category: 'Participation',
    icon: CheckCircle2,
    href: '/sports?view=discover',
    cta: 'Discover sessions',
    tone: 'emerald',
  },
  'Regular player': {
    category: 'Participation',
    icon: Trophy,
    href: '/sports?view=discover',
    cta: 'Join a game',
    tone: 'amber',
  },
}

function metaFor(name: string) {
  return (
    metaByName[name] ?? {
      category: 'Milestone',
      icon: Award,
      href: '/dashboard',
      cta: 'Go to dashboard',
      tone: 'emerald' as const,
    }
  )
}

function statusOf(item: Achievement): 'earned' | 'progress' | 'locked' {
  if (item.earned) return 'earned'
  if (item.progress > 0) return 'progress'
  return 'locked'
}

function percentOf(item: Achievement) {
  if (item.earned) return 100
  if (!item.target) return 0
  return Math.min(100, Math.round((item.progress / item.target) * 100))
}

const stats = computed(() => {
  const total = props.achievements.length
  const earned = props.achievements.filter(item => item.earned).length
  const inProgress = props.achievements.filter(item => !item.earned && item.progress > 0).length
  const locked = total - earned - inProgress
  const completionPct = total ? Math.round((earned / total) * 100) : 0
  return { total, earned, inProgress, locked, completionPct }
})

const ringRadius = 36
const ringCircumference = 2 * Math.PI * ringRadius
const ringOffset = computed(() => ringCircumference * (1 - stats.value.completionPct / 100))

const filtered = computed(() =>
  props.achievements.filter(item => filter.value === 'all' || statusOf(item) === filter.value),
)

const filterTabs = computed(() => [
  { id: 'all' as const, label: 'All', count: stats.value.total },
  { id: 'earned' as const, label: 'Unlocked', count: stats.value.earned },
  { id: 'progress' as const, label: 'In progress', count: stats.value.inProgress },
  { id: 'locked' as const, label: 'Locked', count: stats.value.locked },
])

const nextMilestone = computed(
  () =>
    props.achievements.find(item => !item.earned && item.progress > 0) ??
    props.achievements.find(item => !item.earned) ??
    null,
)</script>

<template>
  <div class="ach-board">
    <section class="ach-summary" aria-label="Achievement progress summary">
      <div class="ach-ring-block">
        <div class="ach-ring-wrap">
          <svg viewBox="0 0 88 88" class="ach-ring" aria-hidden="true">
            <circle cx="44" cy="44" :r="ringRadius" class="ach-ring-track" />
            <circle
              cx="44"
              cy="44"
              :r="ringRadius"
              class="ach-ring-fill"
              :stroke-dasharray="ringCircumference"
              :stroke-dashoffset="ringOffset"
            />
          </svg>
          <span class="ach-ring-value">{{ stats.completionPct }}%</span>
        </div>
        <div class="ach-ring-copy">
          <span class="ach-kicker">
            <Sparkles :size="13" aria-hidden="true" />
            Milestone progress
          </span>
          <h2>{{ stats.earned }} of {{ stats.total }} unlocked</h2>
          <p v-if="nextMilestone">
            Next up: <strong>{{ nextMilestone.name }}</strong>
          </p>
          <p v-else>You have unlocked every available milestone.</p>
        </div>
      </div>

      <dl class="ach-kpis">
        <div>
          <dt>Unlocked</dt>
          <dd class="is-earned">{{ stats.earned }}</dd>
        </div>
        <div>
          <dt>In progress</dt>
          <dd>{{ stats.inProgress }}</dd>
        </div>
        <div>
          <dt>Locked</dt>
          <dd class="is-muted">{{ stats.locked }}</dd>
        </div>
      </dl>
    </section>

    <div class="ach-toolbar">
      <div class="ach-segmented" role="group" aria-label="Filter achievements">
        <button
          v-for="tab in filterTabs"
          :key="tab.id"
          type="button"
          :aria-pressed="filter === tab.id"
          @click="filter = tab.id"
        >
          <span>{{ tab.label }}</span>
          <small>{{ tab.count }}</small>
        </button>
      </div>
    </div>

    <p v-if="!filtered.length" class="ach-empty">
      No milestones in this category yet. Keep playing and organising sessions to unlock badges.
    </p>

    <ul v-else class="ach-grid">
      <li
        v-for="item in filtered"
        :key="item.name"
        class="ach-card"
        :class="[
          'is-' + statusOf(item),
          'tone-' + metaFor(item.name).tone,
        ]"
      >
        <div class="ach-card-top">
          <span class="ach-medal" aria-hidden="true">
            <component :is="metaFor(item.name).icon" :size="20" />
          </span>
          <div class="ach-badges">
            <span class="ach-category">{{ metaFor(item.name).category }}</span>
            <span v-if="item.earned" class="ach-status-pill is-earned">
              <CheckCircle2 :size="12" aria-hidden="true" />
              Unlocked
            </span>
            <span v-else-if="item.progress > 0" class="ach-status-pill is-progress">
              In progress
            </span>
            <span v-else class="ach-status-pill is-locked">
              <Lock :size="11" aria-hidden="true" />
              Locked
            </span>
          </div>
        </div>

        <div class="ach-card-body">
          <h3>{{ item.name }}</h3>
          <p>{{ item.description }}</p>
        </div>

        <div class="ach-progress-block">
          <div class="ach-progress-meta">
            <span>{{ item.earned ? 'Completed' : `${item.progress} / ${item.target}` }}</span>
            <small>{{ percentOf(item) }}%</small>
          </div>
          <div
            class="ach-progress-track"
            role="progressbar"
            :aria-valuenow="percentOf(item)"
            aria-valuemin="0"
            aria-valuemax="100"
            :aria-label="item.name + ' progress'"
          >
            <span class="ach-progress-fill" :style="{ width: percentOf(item) + '%' }"></span>
          </div>
        </div>

        <div v-if="!item.earned" class="ach-card-foot">
          <a :href="metaFor(item.name).href" class="ach-card-link">
            {{ metaFor(item.name).cta }}
            <ArrowRight :size="14" aria-hidden="true" />
          </a>
        </div>
      </li>
    </ul>

    <p class="ach-trust-note">
      <ShieldCheck :size="15" aria-hidden="true" />
      Attendance milestones use organiser-verified records. Open correction requests pause counting until resolved.
    </p>
  </div>
</template>

<style scoped>
.ach-board {
  display: grid;
  gap: 1.25rem;
  margin-top: 1.25rem;
}

.ach-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 1.5rem;
  padding: 1.35rem 1.5rem;
  border: 1px solid #dfe8e2;
  border-radius: 0.9rem;
  background: linear-gradient(135deg, #ffffff 0%, #f4faf7 100%);
  box-shadow: 0 2px 10px rgb(15 41 28 / 4%);
}

.ach-ring-block {
  display: flex;
  align-items: center;
  gap: 1.15rem;
  min-width: 0;
}

.ach-ring-wrap {
  position: relative;
  width: 5.5rem;
  height: 5.5rem;
  flex: none;
}

.ach-ring {
  width: 100%;
  height: 100%;
  transform: rotate(-90deg);
}

.ach-ring-track {
  fill: none;
  stroke: #e4ece7;
  stroke-width: 7;
}

.ach-ring-fill {
  fill: none;
  stroke: #06744f;
  stroke-width: 7;
  stroke-linecap: round;
  transition: stroke-dashoffset 0.45s ease;
}

.ach-ring-value {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: #10241b;
  font-size: 1rem;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.ach-ring-copy {
  display: grid;
  gap: 0.25rem;
  min-width: 0;
}

.ach-kicker {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  color: #06744f;
  font-size: 0.7rem;
  font-weight: 750;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.ach-ring-copy h2 {
  color: #12211a;
  font-size: 1.3rem;
  font-weight: 800;
  letter-spacing: -0.025em;
}

.ach-ring-copy p {
  color: #5b6d63;
  font-size: 0.82rem;
}

.ach-ring-copy p strong {
  color: #193126;
  font-weight: 650;
}

.ach-kpis {
  display: grid;
  grid-template-columns: repeat(3, minmax(5.2rem, auto));
  gap: 0.5rem;
  border-left: 1px solid #e1eae4;
  padding-left: 1.5rem;
}

.ach-kpis div {
  display: grid;
  gap: 0.2rem;
  padding: 0 0.5rem;
}

.ach-kpis dt {
  color: #6b7b72;
  font-size: 0.72rem;
  font-weight: 600;
}

.ach-kpis dd {
  color: #14251d;
  font-size: 1.45rem;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}

.ach-kpis dd.is-earned {
  color: #06744f;
}

.ach-kpis dd.is-muted {
  color: #7b8a82;
}

.ach-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.ach-segmented {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 0.2rem;
  padding: 0.22rem;
  border-radius: 0.65rem;
  background: #eff4f1;
}

.ach-segmented button {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 2rem;
  padding: 0 0.8rem;
  border-radius: 0.48rem;
  color: #506158;
  font-size: 0.79rem;
  font-weight: 600;
  transition: background-color 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
}

.ach-segmented button small {
  color: #7f8f87;
  font-size: 0.7rem;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.ach-segmented button[aria-pressed='true'] {
  background: #ffffff;
  color: #10241b;
  box-shadow: 0 1px 2px rgb(16 32 24 / 8%), 0 0 0 1px rgb(16 32 24 / 4%);
}

.ach-segmented button[aria-pressed='true'] small {
  color: #06744f;
}

.ach-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(17.5rem, 1fr));
  gap: 1rem;
  list-style: none;
  margin: 0;
  padding: 0;
}

.ach-card {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  padding: 1.2rem;
  border: 1px solid #e1e8e4;
  border-radius: 0.85rem;
  background: #ffffff;
  box-shadow: 0 1px 3px rgb(15 41 28 / 4%);
  transition: border-color 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
}

.ach-card:hover {
  border-color: #c6d8ce;
  box-shadow: 0 6px 18px rgb(15 41 28 / 6%);
  transform: translateY(-1px);
}

.ach-card.is-earned {
  border-color: #b7decb;
  background: linear-gradient(180deg, #f6fcf9 0%, #ffffff 60%);
}

.ach-card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.ach-medal {
  display: grid;
  width: 2.75rem;
  height: 2.75rem;
  flex: none;
  place-items: center;
  border-radius: 0.75rem;
  background: #f1f5f3;
  color: #6b7b72;
}

.ach-card.is-progress .ach-medal {
  background: #e6f4ee;
  color: #06744f;
}

.ach-card.is-earned .ach-medal {
  background: #06744f;
  color: #ffffff;
  box-shadow: 0 4px 12px rgb(6 116 79 / 24%);
}

.ach-card.is-earned.tone-amber .ach-medal {
  background: #b45309;
  box-shadow: 0 4px 12px rgb(180 83 9 / 22%);
}

.ach-badges {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.35rem;
}

.ach-category {
  padding: 0.14rem 0.5rem;
  border-radius: 999px;
  background: #f2f5f3;
  color: #54665c;
  font-size: 0.67rem;
  font-weight: 650;
}

.ach-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.14rem 0.52rem;
  border-radius: 999px;
  font-size: 0.67rem;
  font-weight: 700;
}

.ach-status-pill.is-earned {
  background: #dff3e9;
  color: #056343;
}

.ach-status-pill.is-progress {
  background: #fef3c7;
  color: #92400e;
}

.ach-status-pill.is-locked {
  background: #eef2f0;
  color: #67776e;
}

.ach-card-body {
  display: grid;
  gap: 0.25rem;
}

.ach-card-body h3 {
  color: #13221b;
  font-size: 0.98rem;
  font-weight: 750;
  letter-spacing: -0.015em;
}

.ach-card-body p {
  color: #5d6f65;
  font-size: 0.8rem;
  line-height: 1.45;
}

.ach-progress-block {
  display: grid;
  gap: 0.38rem;
  margin-top: auto;
}

.ach-progress-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.75rem;
  font-variant-numeric: tabular-nums;
}

.ach-progress-meta span {
  color: #2c4337;
  font-weight: 650;
}

.ach-card.is-earned .ach-progress-meta span {
  color: #06744f;
}

.ach-progress-meta small {
  color: #7c8b83;
  font-weight: 600;
}

.ach-progress-track {
  height: 0.45rem;
  overflow: hidden;
  border-radius: 999px;
  background: #e9efec;
}

.ach-progress-fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: #06744f;
  transition: width 0.35s ease;
}

.ach-card.is-progress .ach-progress-fill {
  background: #d97706;
}

.ach-card-foot {
  padding-top: 0.75rem;
  border-top: 1px solid #eef2ef;
}

.ach-card-link {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  color: #06744f;
  font-size: 0.77rem;
  font-weight: 650;
  transition: gap 0.15s ease;
}

.ach-card-link:hover {
  gap: 0.48rem;
}

.ach-empty {
  padding: 2.5rem 1.25rem;
  border: 1px dashed #d3ded7;
  border-radius: 0.85rem;
  background: #fafcfb;
  color: #607168;
  font-size: 0.84rem;
  text-align: center;
}

.ach-trust-note {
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

.ach-trust-note svg {
  flex: none;
  color: #06744f;
}

@media (max-width: 780px) {
  .ach-kpis {
    width: 100%;
    border-left: 0;
    border-top: 1px solid #e1eae4;
    padding-left: 0;
    padding-top: 1rem;
  }
  .ach-summary {
    padding: 1.15rem;
  }
}
</style>
