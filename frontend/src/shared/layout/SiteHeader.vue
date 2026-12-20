<script setup lang="ts">
defineProps<{ session: 'checking' | 'signed-in' | 'signed-out' }>()
const path = location.pathname.replace(/\/$/, '')
</script>

<template>
  <header class="site-header">
    <div class="site-container header-layout">
      <a href="/" class="site-brand"><img src="/synsport-mark.png" alt="" width="42" height="42"><span>SynSport</span></a>
      <nav class="site-nav" aria-label="Primary navigation">
        <a href="/sports" :aria-current="path === '/sports' ? 'page' : undefined">Find games</a>
        <a href="/how-it-works" :aria-current="path === '/how-it-works' ? 'page' : undefined">How it works</a>
        <a href="/community" :aria-current="path === '/community' ? 'page' : undefined">Community</a>
        <a href="/about" :aria-current="path === '/about' ? 'page' : undefined">About us</a>
      </nav>
      <div class="ms-auto flex flex-wrap items-center gap-2" aria-label="SynSport account" role="group">
        <a v-if="session === 'signed-in'" href="/dashboard" class="header-access">Sports workspace</a>
        <template v-else-if="session === 'signed-out'">
          <a href="/login" class="header-signin" :aria-current="path === '/login' ? 'page' : undefined">Sign in</a>
          <a href="/register" class="header-register" :aria-current="path === '/register' ? 'page' : undefined">Register</a>
        </template>
      </div>
    </div>
  </header>
</template>
