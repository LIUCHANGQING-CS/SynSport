<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { workspaceGroups, type WorkspaceData, type WorkspaceView, type InstrumentType } from './workspace'

const props = defineProps<{ view: WorkspaceView; type: InstrumentType; data: WorkspaceData; busy: boolean }>()
const emit = defineEmits<{ navigate: [view: WorkspaceView, type?: InstrumentType]; findInstrument: [slug: string]; signOut: [] }>()
const collapsed = ref(false)
const search = ref('')
const accountOpen = ref(false)
const actions = ref<HTMLElement>()
const accountButton = ref<HTMLButtonElement>()
function closeOnEscape(event: KeyboardEvent) {
  if (!accountOpen.value) return
  event.stopPropagation()
  accountOpen.value = false
  accountButton.value?.focus()
}
function closeOutside(event: PointerEvent) {
  if (event.target instanceof Node && !actions.value?.contains(event.target)) accountOpen.value = false
}
function closeOnFocusOut(event: FocusEvent) {
  if (event.relatedTarget instanceof Node && !actions.value?.contains(event.relatedTarget)) accountOpen.value = false
}
onMounted(() => document.addEventListener('pointerdown', closeOutside))
onUnmounted(() => document.removeEventListener('pointerdown', closeOutside))
const term = computed(() => search.value.trim().toLocaleLowerCase())
const instruments = computed(() => term.value ? props.data.instruments.filter(instrument => instrument.title.toLocaleLowerCase().includes(term.value)).slice(0, 5) : [])
const title = computed(() => workspaceGroups.filter(group => !group.type || group.type === props.type).flatMap(group => group.items).find(([id]) => id === props.view)?.[1] ?? (props.type === 'quiz' ? 'Quiz editor' : 'Questionnaire editor'))
</script>

<template>
  <div class="min-h-dvh bg-surface">
    <header class="workspace-top console-toolbar flex flex-wrap items-center gap-3 border-b border-rule bg-white px-4 py-3 md:px-6">
      <button type="button" class="workspace-brand-toggle" aria-controls="workspace-navigation"
        :aria-expanded="!collapsed" :aria-label="collapsed ? 'Expand workspace menu' : 'Collapse workspace menu'"
        :title="collapsed ? 'Expand menu' : 'Collapse menu'" @click="collapsed = !collapsed">
        <img src="/synsport-mark.png" alt="" width="40" height="40">
      </button>
      <a class="site-brand" href="/workspace"><span>SynSport</span></a>
      <div class="relative order-last w-full max-w-md md:order-none md:ms-auto">
        <label class="sr-only" for="workspace-search">Search questionnaires and quizzes</label>
        <input id="workspace-search" v-model="search" class="field mt-0" type="search" placeholder="Search questionnaires and quizzes" @keydown.esc="search = ''">
        <div v-if="term" class="absolute z-10 mt-1 w-full rounded-control border border-rule bg-white p-3">
          <p v-if="!instruments.length" class="text-muted" role="status">No matching questionnaires or quizzes.</p>
          <button v-for="item in instruments" :key="item.slug" class="block min-h-11 w-full px-2 text-start hover:bg-surface"
            @click="emit('findInstrument', item.slug); search = ''">{{ item.title }}</button>
        </div>
      </div>
      <div ref="actions" class="relative ms-auto flex shrink-0 gap-2 md:ms-0" @keydown.esc="closeOnEscape"
        @focusout="closeOnFocusOut">
        <a class="secondary text-sm" href="/workspace?view=audit" :aria-current="view === 'audit' ? 'page' : undefined" @click.exact.prevent="emit('navigate', 'audit')">Audit records</a>
        <button ref="accountButton" class="secondary text-sm" type="button" aria-controls="workspace-account"
          :aria-expanded="accountOpen" @click="accountOpen = !accountOpen">Account</button>

        <section v-show="accountOpen" id="workspace-account" aria-labelledby="workspace-account-title"
          class="absolute end-0 top-full z-30 mt-2 w-[min(19rem,calc(100vw-2rem))] rounded-control border border-rule bg-white shadow-lg">
          <header class="border-b border-rule bg-surface px-4 py-3">
            <h2 id="workspace-account-title" class="break-words font-semibold">{{ data.profile.personal?.display_name || data.profile.email || data.profile.username }}</h2>
            <p class="mt-1 text-xs text-muted">{{ data.profile.role === 'admin' ? 'Administrator' : 'Researcher' }} · {{ data.profile.account_code }}</p>
          </header>
          <div class="grid p-2 text-sm">
            <button class="min-h-11 rounded-control px-3 text-start hover:bg-surface" @click="emit('navigate', 'settings'); accountOpen = false">Account settings</button>
            <a v-if="data.profile.role === 'admin'" class="flex min-h-11 items-center rounded-control px-3 hover:bg-surface" href="/admin2223">Administration</a>
            <a class="flex min-h-11 items-center rounded-control px-3 hover:bg-surface" href="/">Public site</a>
          </div>
          <div class="border-t border-rule p-2">
            <button class="min-h-11 w-full rounded-control px-3 text-start text-sm font-medium text-red-800 hover:bg-red-50 disabled:opacity-50"
              :disabled="busy" @click="emit('signOut')">Sign out</button>
          </div>
        </section>
      </div>
    </header>
    <div class="grid min-w-0" :class="collapsed ? '' : 'lg:grid-cols-[15rem_minmax(0,1fr)]'">
      <nav v-show="!collapsed" id="workspace-navigation" aria-label="Survey workspace"
        class="workspace-sidebar border-b border-rule bg-white px-3 py-5 lg:min-h-[calc(100dvh-5rem)] lg:border-e lg:border-b-0">
        <section v-for="group in workspaceGroups" :key="group.title" class="mb-5 border-b border-rule pb-4">
          <h2 class="mb-2 px-3 text-xs font-semibold tracking-wide text-muted uppercase">{{ group.title }}</h2>
          <div class="flex flex-wrap gap-1 lg:grid">
            <template v-for="[id, label] in group.items" :key="id">
              <button v-if="id !== 'audit'" type="button"
                class="min-h-11 border-s-2 px-3 text-start hover:bg-[#e3efeb]"
                :class="view === id && (!group.type || group.type === type) ? 'border-brand bg-[#e3efeb] font-semibold text-brand' : 'border-transparent'"
                :aria-current="view === id && (!group.type || group.type === type) ? 'page' : undefined" @click="emit('navigate', id, group.type)">{{ label }}</button>
            </template>
            <a v-if="group.title === 'Workspace'" class="flex min-h-11 items-center px-3 hover:bg-[#e3efeb]" href="/workflow">Documentation</a>
          </div>
        </section>
      </nav>
      <div class="min-w-0 px-4 py-6 md:px-7">
        <nav class="mb-4 text-sm text-muted" aria-label="Breadcrumb">
          <ol class="flex flex-wrap gap-2"><li><button class="text-link" @click="emit('navigate', type === 'quiz' ? 'quizzes' : 'instruments')">{{ type === 'quiz' ? 'Quizzes' : 'Surveys' }}</button></li><li aria-hidden="true">/</li><li aria-current="page">{{ title }}</li></ol>
        </nav>
        <slot />
      </div>
    </div>
  </div>
</template>
