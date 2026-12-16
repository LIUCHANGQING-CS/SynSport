<script setup lang="ts">
import CookieNotice from './CookieNotice.vue'
import { Github } from 'lucide-vue-next'
const githubUrl = /^https:\/\/github\.com\/[^/]+\/[^/]+\/?$/.test(import.meta.env.VITE_GITHUB_REPO_URL ?? '') ? import.meta.env.VITE_GITHUB_REPO_URL as string : ''
defineProps<{ showCookieSettings: boolean }>()
const primaryLinks = [
  { label: 'About us', href: '/about' },
  { label: 'Help centre', href: '/help' },
  { label: 'Contact us', href: '/contact' },
  { label: 'Community guidelines', href: '/guidelines' },
]
</script>

<template>
  <footer class="global-footer">
    <div class="footer-container">
      <div class="footer-row footer-primary">
        <div class="footer-brand-group"><a class="footer-brand" href="/" aria-label="SynSport home"><img src="/synsport-mark.png" alt="" width="36" height="36"><strong>SynSport</strong></a><a v-if="githubUrl" class="footer-github" :href="githubUrl" target="_blank" rel="noopener noreferrer" aria-label="SynSport on GitHub"><Github :size="20" aria-hidden="true" /></a></div>
        <nav aria-label="Footer navigation"><a v-for="link in primaryLinks" :key="link.href" :href="link.href">{{ link.label }}</a></nav>
      </div>
      <div class="footer-row footer-legal">
        <p>© {{ new Date().getFullYear() }} SynSport</p>
        <nav aria-label="Legal and cookie settings">
          <a href="/privacy">Privacy policy</a>
          <a href="/terms">Terms of service</a>
          <CookieNotice v-if="showCookieSettings" />
        </nav>
      </div>
    </div>
  </footer>
</template>

<style scoped>
.global-footer { width: 100%; margin-top: auto; border-top: 1px solid #c9d2ca; background: #f2f1ed; color: #26352e; }
.footer-container { width: min(calc(100% - 3rem), 90rem); margin-inline: auto; }
.footer-row { display: flex; align-items: center; justify-content: space-between; gap: 1rem 2rem; }
.footer-primary { min-height: 4.25rem; padding-block: .6rem; }
.footer-brand-group { display: inline-flex; align-items: center; gap: 1rem; }
.footer-github { display: inline-flex; width: 2.75rem; height: 2.75rem; align-items: center; justify-content: center; color: #46574e; }
.footer-github:hover { color: #126d60; }
.footer-brand { display: inline-flex; flex: none; align-items: center; gap: .55rem; color: #208f7f; font-size: 1.1rem; letter-spacing: -.035em; }
.footer-brand img { display: block; width: 2rem; height: 2rem; object-fit: contain; }
.footer-row nav { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem clamp(.9rem, 2vw, 1.75rem); }
.footer-row nav a { display: inline-flex; min-height: 2.75rem; align-items: center; color: #46574e; font-size: .85rem; font-weight: 600; text-decoration: none; }
.footer-row nav a:hover { color: #126d60; text-decoration: underline; text-underline-offset: .2rem; }
.footer-legal { min-height: 3.1rem; border-top: 1px solid #c9d2ca; color: #52615a; font-size: .8rem; }
.global-footer a:focus-visible, .global-footer button:focus-visible { outline: 2px solid #126d60; outline-offset: 3px; }
@media (max-width: 700px) { .footer-row { align-items: start; flex-direction: column; gap: .15rem; padding-block: .8rem; }.footer-row nav { gap: .1rem 1.15rem; }.footer-legal { gap: .35rem; } }
@media (max-width: 480px) { .footer-container { width: calc(100% - 2rem); } }
</style>
