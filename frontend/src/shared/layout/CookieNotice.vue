<script setup lang="ts">
import { ref } from 'vue'

const key = 'synsport_cookie_notice'
const preference = ref(document.cookie.split('; ').find(entry => entry.startsWith(key + '='))?.slice(key.length + 1) ?? '')
const dialog = ref<HTMLDialogElement>()
const trigger = ref<HTMLButtonElement>()
let openedFromSettings = false

function openSettings() {
  openedFromSettings = true
  dialog.value?.showModal()
}
function closeSettings() {
  if (dialog.value?.open) dialog.value.close()
  if (openedFromSettings) trigger.value?.focus({ preventScroll: true })
  openedFromSettings = false
}
function choose(value: 'accepted' | 'declined') {
  const secure = location.protocol === 'https:' ? '; Secure' : ''
  document.cookie = key + '=' + value + '; Path=/; Max-Age=15552000; SameSite=Lax' + secure
  preference.value = value
  closeSettings()
}
</script>

<template>
  <button ref="trigger" class="cookie-trigger" type="button" aria-haspopup="dialog" @click="openSettings">Cookie settings</button>
  <div v-if="preference !== 'accepted' && preference !== 'declined'" class="cookie-banner" role="region" aria-labelledby="cookie-banner-heading">
    <div class="cookie-banner-inner">
      <div class="cookie-banner-copy">
        <h2 id="cookie-banner-heading">Your cookie choices</h2>
        <p>Essential cookies support sign-in. Choose whether to allow optional cookies. <a href="/privacy">Privacy policy</a></p>
      </div>
      <div class="cookie-banner-actions">
        <button type="button" class="cookie-reject" @click="choose('declined')">Reject</button>
        <button type="button" class="cookie-accept" @click="choose('accepted')">Accept</button>
      </div>
    </div>
  </div>
  <dialog ref="dialog" class="cookie-dialog" aria-labelledby="cookie-heading" @close="closeSettings">
    <div class="cookie-dialog-content">
      <div class="cookie-dialog-heading"><h2 id="cookie-heading">Cookie settings</h2><button type="button" class="cookie-close" aria-label="Close cookie settings" @click="closeSettings">×</button></div>
      <p>Essential cookies keep sign-in working and remember your choice. SynSport currently uses no optional analytics or advertising cookies.</p>
      <div class="cookie-dialog-actions">
        <button class="cookie-reject" type="button" @click="choose('declined')">Reject optional</button>
        <button class="cookie-accept" type="button" @click="choose('accepted')">Accept optional</button>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.cookie-trigger { display: inline-flex; min-height: 2.75rem; align-items: center; color: #46574e; font-size: .85rem; font-weight: 600; }
.cookie-trigger:hover { color: #126d60; text-decoration: underline; text-underline-offset: .2rem; }
.cookie-banner { position: fixed; z-index: 50; right: 0; bottom: 0; left: 0; border-top: 1px solid #9bada1; background: #f2f1ed; box-shadow: 0 -6px 18px rgb(23 33 30 / 8%); color: #17211e; }
.cookie-banner-inner { display: flex; width: min(calc(100% - 3rem), 90rem); min-height: 6.5rem; align-items: center; justify-content: space-between; gap: 1.5rem 2rem; margin-inline: auto; padding-block: 1rem; }
.cookie-banner-copy h2 { font-size: 1rem; font-weight: 750; }
.cookie-banner-copy p { max-width: 42rem; margin-top: .3rem; color: #46574e; font-size: .88rem; line-height: 1.5; }
.cookie-banner-copy a { color: #126d60; text-decoration: underline; text-underline-offset: .2rem; }
.cookie-banner-actions, .cookie-dialog-actions { display: flex; flex-wrap: wrap; gap: .65rem; }
.cookie-banner-actions { flex: none; }
.cookie-reject, .cookie-accept { display: inline-flex; min-width: 7rem; min-height: 2.7rem; align-items: center; justify-content: center; padding: .55rem 1rem; border: 1px solid #247d70; font-size: .88rem; font-weight: 750; }
.cookie-reject { background: transparent; color: #155f56; }
.cookie-accept { background: #208f7f; color: #fff; }
.cookie-reject:hover { background: #e2ebe5; }.cookie-accept:hover { background: #126d60; }
.cookie-dialog { position: fixed; width: min(calc(100% - 2rem), 32rem); max-height: calc(100dvh - 2rem); margin: auto; padding: 0; border: 1px solid #9bada1; border-radius: 0; background: #f8f7f3; color: #17211e; }
.cookie-dialog::backdrop { background: rgb(16 32 26 / 60%); }
.cookie-dialog-content { padding: clamp(1.25rem, 3vw, 2rem); }
.cookie-dialog-heading { display: flex; align-items: start; justify-content: space-between; gap: 1rem; }
.cookie-dialog h2 { font-size: 1.4rem; font-weight: 750; letter-spacing: -.04em; }
.cookie-dialog p { margin-top: .8rem; color: #46574e; line-height: 1.55; }
.cookie-close { display: grid; width: 2rem; height: 2rem; place-items: center; font-size: 1.5rem; line-height: 1; }
.cookie-dialog-actions { margin-top: 1.5rem; }
:is(.cookie-trigger, .cookie-dialog button, .cookie-banner button, .cookie-banner a):focus-visible { outline: 2px solid #126d60; outline-offset: 3px; }
@media (max-width: 640px) { .cookie-banner-inner { width: calc(100% - 2rem); align-items: stretch; flex-direction: column; gap: 1rem; }.cookie-banner-actions > button { flex: 1; } }
</style>
