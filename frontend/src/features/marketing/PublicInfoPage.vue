<script setup lang="ts">
type Page = 'help' | 'guidelines' | 'privacy' | 'terms'
const props = defineProps<{ page: Page }>()
const titles: Record<Page, string> = {
  help: 'Help centre', guidelines: 'Community guidelines', privacy: 'Privacy policy', terms: 'Terms of service',
}
</script>

<template>
  <div class="info-page">
    <div class="info-inner">
      <p class="info-kicker">SynSport / {{ titles[props.page] }}</p>
      <h1>{{ titles[props.page] }}</h1>
      <template v-if="page === 'help'">
        <p class="info-lead">Quick answers for players and organisers.</p>
        <section><h2>How do I find a session?</h2><p>Browse <a href="/sports">activities</a> and filter by sport, place or date. Open a session for full details.</p></section>
        <section><h2>How do I organise a session?</h2><p>Sign in, add the sport, time, venue and capacity, then publish your session.</p></section>
        <section><h2>How do I update my profile?</h2><p>Sign in to edit your sports, availability and visibility.</p></section>
        <section><h2>Need more help?</h2><p>Visit <a href="/contact">Contact us</a> for support.</p></section>
      </template>
      <template v-else-if="page === 'guidelines'">
        <p class="info-lead">Good games depend on clear plans and respect for everyone taking part.</p>
        <section><h2>Participate responsibly</h2><p>Read the session details and rules before joining. Arrive on time, communicate if your plans change, and treat other players and venue staff respectfully.</p></section>
        <section><h2>Organise clearly</h2><p>Use accurate dates, locations, capacity and booking status. Explain any equipment, skill or access requirements. Cancel a session if it can no longer take place.</p></section>
        <section><h2>Protect privacy</h2><p>Share only information needed to coordinate a game. Do not publish another person’s contact details or images without their permission.</p></section>
        <section><h2>Report a concern</h2><p>Use <a href="/contact">Contact us</a> and include the session details.</p></section>
      </template>
      <template v-else-if="page === 'privacy'">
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
        <section><h2>Community conduct</h2><p>Use SynSport respectfully. Do not post misleading session information, misuse another person’s information or interfere with other users’ participation. Follow the <a href="/guidelines">community guidelines</a>.</p></section>
        <section><h2>Questions</h2><p>Contact <a href="mailto:changqing.se@gmail.com">changqing.se@gmail.com</a> with questions about these terms.</p></section>
      </template>
    </div>
  </div>
</template>
