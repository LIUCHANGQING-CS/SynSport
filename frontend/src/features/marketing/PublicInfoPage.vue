<script setup lang="ts">
type Page = 'privacy' | 'terms'
const props = defineProps<{ page: Page }>()
const titles: Record<Page, string> = {
privacy: 'Privacy policy', terms: 'Terms of service',
}
</script>

<template>
  <div class="info-page">
    <div class="info-inner">
      <p class="info-kicker">SynSport / {{ titles[props.page] }}</p>
      <h1>{{ titles[props.page] }}</h1>
      <template v-if="page === 'privacy'">
        <p class="info-lead">This page explains the information used to operate SynSport’s current account and sports session features.</p>
        <section><h2>Information you provide</h2><p>Registration uses your email and password. Your profile may include sports preferences, skill level, weekly availability and visibility choices. Sessions include information entered by organisers, such as time, venue, rules and capacity. Joining a session records your participation.</p></section>
        <section><h2>How information is used</h2><p>SynSport uses account information for sign-in and account management. Profile and session information supports discovery, organisation and participation. Profile visibility settings control whether your profile is shown to other users.</p></section>
        <section><h2>Cookies</h2><p>Essential cookies support sign-in and remember your cookie choice. You can review that choice using Cookie settings in the footer.</p></section>
        <section><h2>Questions</h2><p>For questions about your information, contact <a href="mailto:changqing.se@gmail.com">changqing.se@gmail.com</a>.</p></section>
      </template>
      <template v-else>
        <p class="info-lead">These terms describe how to use SynSport’s sports community features.</p>
        <section><h2>Your account</h2><p>Provide accurate account information and keep your sign-in details private. You are responsible for activity carried out through your account.</p></section>
        <section><h2>Sessions and participation</h2><p>Organisers are responsible for accurately describing their sessions, including venue booking status, time, capacity and requirements. Participants should review those details before joining and communicate changes to their plans.</p></section>
        <section><h2>Community conduct</h2><p>Use SynSport respectfully. Do not post misleading session information, misuse another person’s information or interfere with other users’ participation.</p></section>
        <section><h2>Questions</h2><p>Contact <a href="mailto:changqing.se@gmail.com">changqing.se@gmail.com</a> with questions about these terms.</p></section>
      </template>
    </div>
  </div>
</template>
