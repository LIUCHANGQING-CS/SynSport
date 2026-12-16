<script setup lang="ts">
const features = [
  { index: '01', title: 'Set your availability', detail: 'Share the times that work for you and discover sessions around your schedule.' },
  { index: '02', title: 'Create a session', detail: 'Choose a sport, set a time and venue, then invite others to join.' },
  { index: '03', title: 'Find your level', detail: 'See the skill level, group size and session details before you commit.' },
]
</script>

<template>
  <section class="feature-section" aria-labelledby="feature-title">
    <div class="feature-heading">
      <p class="eyebrow"><span></span>BUILT FOR THE WAY YOU PLAY</p>
      <h2 id="feature-title">Your game.<br><em>Your people.</em></h2>
    </div>
    <div class="feature-list">
      <article v-for="feature in features" :key="feature.index" class="feature-row">
        <span class="feature-index">{{ feature.index }}</span>
        <div><h3>{{ feature.title }}</h3><p>{{ feature.detail }}</p></div>
        <span class="feature-plus" aria-hidden="true">+</span>
      </article>
    </div>
  </section>
</template>
