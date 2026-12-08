<script setup lang="ts">
defineProps<{ page: 'how-it-works' | 'community' | 'contact' }>()
</script>

<template>
  <div class="info-page">
    <div class="info-inner">
      <template v-if="page === 'how-it-works'">
        <p class="info-kicker">SynSport / How it works</p>
        <h1>From finding a game to playing it.</h1>
        <p class="info-lead">Find a session, join a game, or bring your own group together.</p>
        <section><span class="step">01</span><div><h2>Discover a session</h2><p>Filter by sport, place and date. Check the session details before joining.</p><a href="/sports">Find games ↗</a></div></section>
        <section><span class="step">02</span><div><h2>Join with a sports profile</h2><p>Save your sports, skill level and availability in your profile.</p><a href="/register">Create an account ↗</a></div></section>
        <section><span class="step">03</span><div><h2>Organise the next game</h2><p>Set the time, venue and capacity, then publish and manage your session.</p><a href="/sports?view=manage">Organise a session ↗</a></div></section>
      </template>
      <template v-else-if="page === 'community'">
        <p class="info-kicker">SynSport / Community</p>
        <h1>Make room for one more.</h1>
        <p class="info-lead">Find a game that fits. Meet people who want to play.</p>
        <section><span class="step">01</span><div><h2>Find your people</h2><p>Browse sessions that match your sport and schedule.</p><a href="/sports">Browse activities ↗</a></div></section>
        <section><span class="step">02</span><div><h2>Bring a session together</h2><p>Share the plan and manage available places. Check organiser-reported booking details before travelling.</p><a href="/sports?view=manage">Organise a session ↗</a></div></section>
        <section><span class="step">03</span><div><h2>Play responsibly</h2><p>Communicate clearly and respect other players.</p><a href="/guidelines">Read community guidelines ↗</a></div></section>
      </template>
      <template v-else>
        <p class="info-kicker">SynSport / Contact us</p>
        <h1>Get in touch.</h1>
        <p class="info-lead">Questions or feedback? Contact the SynSport team.</p>
        <section><span class="step">01</span><div><h2>Email</h2><p><a href="mailto:changqing.se@gmail.com">changqing.se@gmail.com</a></p><p>Include the relevant page or session. Do not send passwords.</p></div></section>
        <section><span class="step">02</span><div><h2>Quick answers</h2><p>Find answers about accounts and sessions.</p><a href="/help">Visit the help centre ↗</a></div></section>
      </template>
    </div>
  </div>
</template>
