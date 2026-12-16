<script setup lang="ts">
import { CalendarDays, Compass, MapPin, Users, UserRound, ClipboardList, ShieldCheck, SlidersHorizontal } from 'lucide-vue-next'
import type { PublicStudy } from './studies'

defineProps<{ studies: PublicStudy[]; loading: boolean; unavailable: boolean }>()
const steps = [
  { number: '01', title: 'Discover', detail: 'Filter upcoming sessions by sport, place and date.' },
  { number: '02', title: 'Choose your game', detail: 'Check the venue, skill level, timing and available places.' },
  { number: '03', title: 'Join or organise', detail: 'Take part in a published session or create one for your community.' },
]
const features = [
  { icon: Compass, title: 'Activity discovery', text: 'Browse published sessions and combine sport, date, skill and search filters.', href: '/sports' },
  { icon: SlidersHorizontal, title: 'Sports profile', text: 'Save your preferred sports, skill levels and weekly availability.', href: '/sports?view=profile' },
  { icon: CalendarDays, title: 'Session scheduling', text: 'Set a clear start time, end time and participant capacity.', href: '/sports?view=manage' },
  { icon: MapPin, title: 'Venue context', text: 'See the venue and location supplied by the activity organiser.', href: '/sports' },
  { icon: Users, title: 'Participant management', text: 'Organisers can review the confirmed participant list for their sessions.', href: '/sports?view=manage' },
  { icon: ClipboardList, title: 'Activity organisation', text: 'Create drafts, publish sessions, edit details and cancel when needed.', href: '/sports?view=manage' },
  { icon: UserRound, title: 'Member profiles', text: 'Control whether your sports profile is visible to other members.', href: '/sports?view=profile' },
  { icon: ShieldCheck, title: 'Account access', text: 'Use your account to manage your profile and sports activities.', href: '/login' },
]
const questions = [
  { question: 'How do I find a session?', answer: 'Use the search and filters on this page, then open full discovery to see session details and take part.' },
  { question: 'Can I organise my own activity?', answer: 'Yes. Signed-in members can create a draft, add the time, venue, capacity and rules, then publish it.' },
  { question: 'Is a venue booking guaranteed?', answer: 'No. Booking status is supplied by the organiser. Check the session details and confirm arrangements before travelling.' },
  { question: 'Can I change my sports profile?', answer: 'Yes. You can edit your sports, skill levels, weekly availability and profile visibility from the sports workspace.' },
]
</script>

<template>
  <div class="home-page">
    <section class="hero-block" aria-labelledby="home-title">
      <div class="hero-copy">
        <p class="eyebrow">SPORTS, BETTER TOGETHER</p>
        <h1 id="home-title"><span class="hero-line">Find your people.</span><span class="hero-line hero-accent">Play your game.</span></h1>
        <p class="hero-description">Discover sports sessions, meet players at your level and make room for more time on the court, field or track.</p>
        <div class="hero-actions">
          <a class="primary" href="/sports">Explore sessions <span aria-hidden="true">↗</span></a>
          <a class="quiet-action" href="/register">Create your account</a>
        </div>
      </div>
      <div class="hero-visual"><img class="hero-community-art" src="/synsport-community.png" alt="Illustration of people gathering to play" width="2880" height="1620" fetchpriority="high"></div>
    </section>

    <section id="how-it-works" class="landing-section landing-how" aria-labelledby="how-title">
      <div class="landing-section-head"><div><p class="landing-kicker">HOW SYNSPORT WORKS</p><h2 id="how-title">Less planning.<br>More <em>playing.</em></h2></div><a href="/sports" class="landing-text-link">Get started ↗</a></div>
      <ol class="landing-step-grid"><li v-for="step in steps" :key="step.number"><span>{{ step.number }}</span><h3>{{ step.title }}</h3><p>{{ step.detail }}</p></li></ol>
    </section>

    <section id="features" class="landing-section" aria-labelledby="features-title">
      <div class="landing-section-head"><div><p class="landing-kicker">THE PLATFORM</p><h2 id="features-title">Everything around the game.</h2></div><p class="landing-head-copy">Tools for finding, joining and organising sports sessions, all in one place.</p></div>
      <div class="feature-grid"><article v-for="feature in features" :key="feature.title"><component :is="feature.icon" :size="24" :stroke-width="1.7" aria-hidden="true" /><h3>{{ feature.title }}</h3><p>{{ feature.text }}</p><a :href="feature.href">Explore <span aria-hidden="true">↗</span></a></article></div>
    </section>

    <section id="community" class="landing-section landing-community" aria-labelledby="community-title">
      <div><p class="landing-kicker">A PLACE TO PLAY TOGETHER</p><h2 id="community-title">More than a game.</h2></div>
      <div><p>SynSport brings the practical details of a sports session together: who is playing, where to meet, when to arrive and how many places remain. Build a sports profile so you can find activities that fit your interests and schedule.</p><div class="landing-link-row"><a href="/register" class="landing-button-primary">Join the community ↗</a><a href="/sports?view=profile" class="landing-text-link">Explore sports profiles ↗</a></div></div>
    </section>

    <section id="organisers" class="landing-section landing-organisers" aria-labelledby="organiser-title">
      <div><p class="landing-kicker">FOR ACTIVITY ORGANISERS</p><h2 id="organiser-title">Make the next session happen.</h2></div>
      <div><p>Set the sport, time, venue, skill level, capacity and participation rules. Publish when the details are ready, review the participant list and update or cancel the session when plans change.</p><a href="/sports?view=manage" class="landing-text-link">Organise an activity ↗</a></div>
    </section>

    <section id="guidelines" class="landing-section landing-trust" aria-labelledby="trust-title">
      <div class="landing-section-head"><div><p class="landing-kicker">PLAY RESPONSIBLY</p><h2 id="trust-title">Clear plans. Good games.</h2></div></div>
      <div class="trust-grid"><article><h3>Before you join</h3><p>Review the time, location, skill requirement and session rules. Venue booking information comes from the organiser.</p></article><article><h3>When you organise</h3><p>Keep details current, set a realistic capacity and tell participants promptly if a session changes or is cancelled.</p></article><article id="privacy"><h3>Your profile, your choice</h3><p>Choose profile visibility and whether your weekly availability is shared with other members. Manage those choices in your sports profile.</p></article></div>
    </section>

    <section id="faq" class="landing-section landing-faq" aria-labelledby="faq-title">
      <div><p class="landing-kicker">FREQUENTLY ASKED QUESTIONS</p><h2 id="faq-title">Good to know.</h2></div>
      <div class="faq-list"><details v-for="item in questions" :key="item.question"><summary>{{ item.question }}</summary><p>{{ item.answer }}</p></details></div>
    </section>
  </div>
</template>
