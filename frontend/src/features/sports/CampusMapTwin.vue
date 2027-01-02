<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Crosshair, ExternalLink, Grid3x3, Layers, MapPin, Maximize2, Minimize2, Navigation, RotateCcw, Users, ZoomIn, ZoomOut } from 'lucide-vue-next'

export type MapPinItem = {
  id: string | number
  title: string
  venue: string
  sport?: string
  x: number
  y: number
  count?: number
  capacity?: number
  href?: string
  meta?: string
}

type PinCluster = {
  id: string
  x: number
  y: number
  pins: MapPinItem[]
  count: number
  capacity: number
}

type Landmark = { id: string; name: string; location: string; x: number; y: number }

const landmarks: Landmark[] = [
  { id: 'n28', name: 'N28 Faculty of Computing', location: 'UTM Faculty of Computing', x: 47, y: 19 },
  { id: 'ktdi', name: 'KTDI', location: 'Kolej Tun Dr Ismail, UTM', x: 22.5, y: 18 },
  { id: 'utmdigital', name: 'UTMDigital', location: 'Jalan Amal / UTMDigital', x: 52, y: 38 },
  { id: 'l50', name: 'Dewan Kuliah L50', location: 'UTM Dewan Kuliah L50', x: 29.8, y: 53.5 },
  { id: 'c10', name: 'C10 Court Area', location: 'C10, UTM JB', x: 44.2, y: 57.5 },
  { id: 'meranti', name: 'Arked Meranti', location: 'Arked Meranti UTM', x: 21.5, y: 72.5 },
  { id: 'dsi', name: 'Dewan Sultan Iskandar', location: 'DSI Main Hall, UTM', x: 49.5, y: 76.5 },
  { id: 'fke', name: 'Faculty of Electrical', location: 'FKE, UTM JB', x: 61.5, y: 84 },
  { id: 'p24', name: 'P24 Zone', location: 'P24, UTM Skudai', x: 89.2, y: 33 },
  { id: 'p16', name: 'P16 Zone', location: 'P16, UTM Skudai', x: 82.5, y: 75 },
]

const GPS_BOUNDS = { north: 1.5648, south: 1.5534, west: 103.6312, east: 103.6498 }

const props = withDefaults(defineProps<{
  mode: 'picker' | 'view'
  modelX?: number | null
  modelY?: number | null
  pins?: MapPinItem[]
  title?: string
}>(), {
  modelX: null,
  modelY: null,
  pins: () => [],
  title: 'UTM Campus Digital Twin',
})

const emit = defineEmits<{
  'update:modelX': [value: number | null]
  'update:modelY': [value: number | null]
  selectLandmark: [landmark: { name: string; location: string; x: number; y: number }]
  selectPin: [pin: MapPinItem]
}>()

const container = ref<HTMLElement>()
const viewport = ref<HTMLElement>()
const surface = ref<HTMLElement>()
const draggingPin = ref(false)
const panning = ref(false)
const panOrigin = ref({ x: 0, y: 0, tx: 0, ty: 0 })
const pan = ref({ x: 0, y: 0 })
const zoom = ref(1)
const showGrid = ref(true)
const showLandmarks = ref(false)
const showHeat = ref(props.mode === 'view')
const isFullscreen = ref(false)
const activeClusterId = ref<string | null>(null)
const activePinId = ref<string | number | null>(null)

const hasCoords = computed(() => props.modelX !== null && props.modelY !== null)
const displayX = computed(() => hasCoords.value ? Number(props.modelX).toFixed(1) : '—')
const displayY = computed(() => hasCoords.value ? Number(props.modelY).toFixed(1) : '—')

const clusters = computed<PinCluster[]>(() => {
  const groups: PinCluster[] = []
  const radius = 5
  for (const pin of props.pins) {
    const match = groups.find(group => Math.hypot(group.x - pin.x, group.y - pin.y) <= radius)
    if (match) {
      const n = match.pins.length
      match.x = (match.x * n + pin.x) / (n + 1)
      match.y = (match.y * n + pin.y) / (n + 1)
      match.pins.push(pin)
      match.count += pin.count ?? 0
      match.capacity += pin.capacity ?? 0
    } else {
      groups.push({
        id: String(pin.id),
        x: pin.x,
        y: pin.y,
        pins: [pin],
        count: pin.count ?? 0,
        capacity: pin.capacity ?? 0,
      })
    }
  }
  return groups
})

const selectedCluster = computed(() => clusters.value.find(c => c.id === activeClusterId.value) ?? clusters.value[0] ?? null)
const selectedPin = computed(() => {
  if (!selectedCluster.value) return null
  return selectedCluster.value.pins.find(pin => pin.id === activePinId.value) ?? selectedCluster.value.pins[0] ?? null
})

const totalParticipants = computed(() => props.pins.reduce((sum, pin) => sum + (pin.count ?? 0), 0))
const totalCapacity = computed(() => props.pins.reduce((sum, pin) => sum + (pin.capacity ?? 0), 0))
const occupancyPercent = computed(() => totalCapacity.value ? Math.round((totalParticipants.value / totalCapacity.value) * 100) : 0)

function toGps(x: number, y: number) {
  const lat = GPS_BOUNDS.north - (y / 100) * (GPS_BOUNDS.north - GPS_BOUNDS.south)
  const lng = GPS_BOUNDS.west + (x / 100) * (GPS_BOUNDS.east - GPS_BOUNDS.west)
  return { lat: lat.toFixed(6), lng: lng.toFixed(6) }
}

function mapsUrl(x: number, y: number) {
  const { lat, lng } = toGps(x, y)
  return `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`
}

function clampCoord(value: number) {
  return Math.round(Math.min(97, Math.max(3, value)) * 100) / 100
}

function clampPan(nx: number, ny: number, scale = zoom.value) {
  const el = viewport.value
  if (!el || scale <= 1) return { x: 0, y: 0 }
  const maxX = ((scale - 1) * el.clientWidth) / 2
  const maxY = ((scale - 1) * el.clientHeight) / 2
  return { x: Math.min(maxX, Math.max(-maxX, nx)), y: Math.min(maxY, Math.max(-maxY, ny)) }
}

function updatePinFromPointer(event: PointerEvent) {
  if (props.mode !== 'picker' || !surface.value) return
  const rect = surface.value.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  const rawX = ((event.clientX - rect.left) / rect.width) * 100
  const rawY = ((event.clientY - rect.top) / rect.height) * 100
  emit('update:modelX', clampCoord(rawX))
  emit('update:modelY', clampCoord(rawY))
}

function onPointerDown(event: PointerEvent) {
  if (props.mode === 'picker') {
    draggingPin.value = true
    ;(event.currentTarget as HTMLElement | null)?.setPointerCapture?.(event.pointerId)
    updatePinFromPointer(event)
  } else if (zoom.value > 1) {
    panning.value = true
    panOrigin.value = { x: event.clientX, y: event.clientY, tx: pan.value.x, ty: pan.value.y }
    ;(event.currentTarget as HTMLElement | null)?.setPointerCapture?.(event.pointerId)
  }
}

function onPointerMove(event: PointerEvent) {
  if (draggingPin.value) {
    updatePinFromPointer(event)
  } else if (panning.value) {
    pan.value = clampPan(
      panOrigin.value.tx + (event.clientX - panOrigin.value.x),
      panOrigin.value.ty + (event.clientY - panOrigin.value.y),
    )
  }
}

function stopInteraction() {
  draggingPin.value = false
  panning.value = false
}

function setZoom(next: number) {
  const clamped = Math.round(Math.min(2.6, Math.max(1, next)) * 10) / 10
  zoom.value = clamped
  pan.value = clampPan(pan.value.x, pan.value.y, clamped)
}

function onWheel(event: WheelEvent) {
  if (!event.ctrlKey && !event.metaKey && zoom.value === 1) return
  event.preventDefault()
  setZoom(zoom.value + (event.deltaY < 0 ? 0.2 : -0.2))
}

function resetView() {
  zoom.value = 1
  pan.value = { x: 0, y: 0 }
}

function snapTo(landmark: Landmark) {
  emit('update:modelX', landmark.x)
  emit('update:modelY', landmark.y)
  emit('selectLandmark', { name: landmark.name, location: landmark.location, x: landmark.x, y: landmark.y })
}

function clearPin() {
  emit('update:modelX', null)
  emit('update:modelY', null)
}

function pickCluster(cluster: PinCluster) {
  activeClusterId.value = cluster.id
  activePinId.value = cluster.pins[0]?.id ?? null
  if (cluster.pins[0]) emit('selectPin', cluster.pins[0])
}

function pickPin(pin: MapPinItem) {
  activePinId.value = pin.id
  emit('selectPin', pin)
}

function clusterHeatColor(cluster: PinCluster) {
  if (!cluster.capacity) return 'rgba(16, 185, 129, 0.34)'
  const ratio = cluster.count / cluster.capacity
  if (ratio >= 0.85) return 'rgba(239, 68, 68, 0.38)'
  if (ratio >= 0.5) return 'rgba(245, 158, 11, 0.36)'
  return 'rgba(16, 185, 129, 0.34)'
}

async function toggleFullscreen() {
  if (!container.value) return
  if (document.fullscreenElement) {
    await document.exitFullscreen()
  } else {
    await container.value.requestFullscreen?.()
  }
}

function onFullscreenChange() {
  isFullscreen.value = document.fullscreenElement === container.value
}

onMounted(() => document.addEventListener('fullscreenchange', onFullscreenChange))
onBeforeUnmount(() => {
  stopInteraction()
  document.removeEventListener('fullscreenchange', onFullscreenChange)
})
</script>

<template>
  <div ref="container" class="overflow-hidden rounded-2xl border border-[#d6e4dc] bg-white shadow-[0_6px_24px_rgba(12,56,41,0.08)]">
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#e2ece6] bg-[#f7fbf9] px-4 py-3">
      <div class="flex min-w-0 items-center gap-2.5">
        <span class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#06744f] text-white shadow-sm">
          <Navigation :size="15" />
        </span>
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <h3 class="text-sm font-bold leading-snug text-[#152820]">{{ title }}</h3>
            <span class="inline-flex shrink-0 items-center gap-1 rounded-full bg-[#e3f4ec] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#066848]">
              <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-[#0a9e6d]" />
              Live
            </span>
          </div>
          <p class="text-xs text-[#54685f]">
            {{ mode === 'picker' ? 'Click or drag the pin on the satellite map to set the exact activity point.' : `${pins.length} session${pins.length === 1 ? '' : 's'} across ${clusters.length} campus zone${clusters.length === 1 ? '' : 's'}.` }}
          </p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <div class="inline-flex items-center gap-1.5">
          <button type="button" class="twin-tool" :data-active="showGrid" @click="showGrid = !showGrid">
            <Grid3x3 :size="13" /> Grid
          </button>
          <button type="button" class="twin-tool" :data-active="showLandmarks" @click="showLandmarks = !showLandmarks">
            <Layers :size="13" /> Zones
          </button>
          <button v-if="mode === 'view'" type="button" class="twin-tool" :data-active="showHeat" @click="showHeat = !showHeat">
            <Users :size="13" /> Load
          </button>
        </div>
        <div class="inline-flex shrink-0 items-center gap-1.5">
          <button type="button" class="twin-icon-btn" aria-label="Zoom out" :disabled="zoom <= 1" @click="setZoom(zoom - 0.4)">
            <ZoomOut :size="14" />
          </button>
          <span class="min-w-[2.4rem] text-center text-[11px] font-semibold text-[#3f554b]">{{ zoom.toFixed(1) }}×</span>
          <button type="button" class="twin-icon-btn" aria-label="Zoom in" :disabled="zoom >= 2.6" @click="setZoom(zoom + 0.4)">
            <ZoomIn :size="14" />
          </button>
          <button v-if="zoom > 1" type="button" class="twin-tool" @click="resetView">
            Reset
          </button>
          <button type="button" class="twin-icon-btn" :aria-label="isFullscreen ? 'Exit fullscreen' : 'Fullscreen'" @click="toggleFullscreen">
            <Minimize2 v-if="isFullscreen" :size="14" />
            <Maximize2 v-else :size="14" />
          </button>
          <button v-if="mode === 'picker' && hasCoords" type="button" class="twin-tool" @click="clearPin">
            <RotateCcw :size="13" /> Clear
          </button>
        </div>
      </div>
    </div>

    <div
      ref="viewport"
      class="relative overflow-hidden bg-[#0c1c16]"
      :style="{ aspectRatio: isFullscreen ? undefined : '2 / 1', height: isFullscreen ? 'calc(100vh - 140px)' : undefined }"
      @wheel="onWheel"
    >
      <div
        ref="surface"
        class="relative h-full w-full select-none"
        :class="mode === 'picker' ? 'cursor-crosshair' : (zoom > 1 ? (panning ? 'cursor-grabbing' : 'cursor-grab') : 'cursor-default')"
        :style="{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`, transformOrigin: 'center center', transition: panning || draggingPin ? 'none' : 'transform 160ms ease-out', touchAction: mode === 'picker' || zoom > 1 ? 'none' : 'auto' }"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="stopInteraction"
        @pointercancel="stopInteraction"
      >
        <img
          src="/utm-campus-map.jpg"
          alt="UTM Johor Bahru campus satellite map"
          draggable="false"
          class="pointer-events-none block h-full w-full object-cover"
        >

        <div v-if="showGrid" class="twin-grid pointer-events-none absolute inset-0" aria-hidden="true" />

        <template v-if="showLandmarks">
          <button
            v-for="landmark in landmarks"
            :key="landmark.id"
            type="button"
            class="absolute -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/80 bg-[#0d2f24]/85 px-2 py-0.5 text-[10px] font-semibold text-white shadow-md backdrop-blur-sm transition hover:scale-105 hover:bg-[#06744f]"
            :style="{ left: landmark.x + '%', top: landmark.y + '%' }"
            @pointerdown.stop
            @click.stop="mode === 'picker' ? snapTo(landmark) : undefined"
          >
            {{ landmark.name }}
          </button>
        </template>

        <template v-if="mode === 'picker' && hasCoords">
          <div
            class="pointer-events-none absolute -translate-x-1/2 -translate-y-full"
            :style="{ left: modelX + '%', top: modelY + '%' }"
          >
            <div class="relative flex flex-col items-center">
              <span class="mb-1 whitespace-nowrap rounded-md bg-[#06744f] px-2 py-0.5 text-[10px] font-bold text-white shadow-lg">
                Activity Point ({{ displayX }}, {{ displayY }})
              </span>
              <span class="flex h-9 w-9 items-center justify-center rounded-full border-2 border-white bg-[#06744f] text-white shadow-[0_6px_18px_rgba(6,116,79,0.55)]">
                <MapPin :size="18" />
              </span>
              <span class="mt-0.5 h-2.5 w-2.5 rounded-full bg-emerald-300/85 shadow-[0_0_0_6px_rgba(16,185,129,0.3)]" />
            </div>
          </div>
        </template>

        <template v-if="mode === 'view'">
          <div
            v-for="cluster in clusters"
            :key="'heat-' + cluster.id"
            v-show="showHeat"
            class="pointer-events-none absolute h-24 w-24 -translate-x-1/2 -translate-y-1/2 rounded-full blur-md"
            :style="{ left: cluster.x + '%', top: cluster.y + '%', background: clusterHeatColor(cluster) }"
          />
          <button
            v-for="cluster in clusters"
            :key="cluster.id"
            type="button"
            class="group absolute -translate-x-1/2 -translate-y-full focus:outline-none"
            :style="{ left: cluster.x + '%', top: cluster.y + '%' }"
            @pointerdown.stop
            @click.stop="pickCluster(cluster)"
          >
            <span class="relative flex flex-col items-center">
              <span
                class="flex h-9 min-w-[2.25rem] items-center justify-center gap-1 rounded-full border-2 border-white px-2 text-xs font-extrabold text-white shadow-lg transition group-hover:scale-110"
                :class="selectedCluster?.id === cluster.id ? 'bg-[#05583c] ring-4 ring-emerald-300/60' : 'bg-[#06744f]'"
              >
                <MapPin :size="14" />
                <span v-if="cluster.pins.length > 1">{{ cluster.pins.length }}</span>
              </span>
              <span class="mt-0.5 h-2 w-2 animate-ping rounded-full bg-emerald-300" />
            </span>
          </button>
        </template>
      </div>

      <div class="pointer-events-none absolute inset-x-0 bottom-0 flex items-center justify-between bg-gradient-to-t from-black/70 via-black/25 to-transparent px-3.5 pb-2.5 pt-8 text-[11px] font-medium text-white/90">
        <span class="inline-flex items-center gap-1.5 rounded-md bg-black/50 px-2.5 py-0.5 backdrop-blur-sm">
          <Crosshair :size="12" class="text-emerald-300" />
          <template v-if="mode === 'picker'">{{ hasCoords ? `X ${displayX}% · Y ${displayY}% · GPS ${toGps(modelX as number, modelY as number).lat}, ${toGps(modelX as number, modelY as number).lng}` : 'Pin not placed' }}</template>
          <template v-else>{{ totalCapacity ? `Occupancy ${occupancyPercent}% (${totalParticipants}/${totalCapacity})` : `${pins.length} pinned` }}</template>
        </span>
        <span class="rounded-md bg-black/50 px-2.5 py-0.5 text-[10px] tracking-wide text-emerald-100 backdrop-blur-sm">
          UTM JB · DIGITAL TWIN
        </span>
      </div>
    </div>

    <div v-if="mode === 'picker'" class="flex flex-wrap items-center gap-1.5 border-t border-[#e2ece6] bg-white px-4 py-2.5">
      <span class="mr-1 text-[11px] font-bold uppercase tracking-wider text-[#52695e]">Quick snap:</span>
      <button
        v-for="landmark in landmarks.slice(0, 7)"
        :key="'chip-' + landmark.id"
        type="button"
        class="rounded-full border px-2.5 py-1 text-xs font-semibold transition"
        :class="modelX === landmark.x && modelY === landmark.y ? 'border-[#06744f] bg-[#06744f] text-white' : 'border-[#cfe0d7] bg-[#f5faf7] text-[#184836] hover:border-[#06744f] hover:bg-[#e5f5ee]'"
        @click="snapTo(landmark)"
      >
        {{ landmark.name }}
      </button>
    </div>

    <div v-else-if="selectedCluster && selectedPin" class="grid gap-3 border-t border-[#e2ece6] bg-white px-4 py-3">
      <div v-if="selectedCluster.pins.length > 1" class="flex flex-wrap items-center gap-1.5">
        <span class="text-[11px] font-bold uppercase tracking-wider text-[#52695e]">{{ selectedCluster.pins.length }} sessions here:</span>
        <button
          v-for="item in selectedCluster.pins"
          :key="'sub-' + item.id"
          type="button"
          class="rounded-full border px-2.5 py-0.5 text-xs font-semibold transition"
          :class="selectedPin.id === item.id ? 'border-[#06744f] bg-[#06744f] text-white' : 'border-[#cfe0d7] bg-[#f5faf7] text-[#184836] hover:border-[#06744f]'"
          @click="pickPin(item)"
        >
          {{ item.title }}
        </button>
      </div>
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <strong class="text-sm font-bold text-[#14271f]">{{ selectedPin.title }}</strong>
            <span v-if="selectedPin.sport" class="rounded-full bg-[#e8f5ef] px-2 py-0.5 text-[11px] font-semibold capitalize text-[#066948]">
              {{ selectedPin.sport.replaceAll('-', ' ') }}
            </span>
          </div>
          <p class="mt-0.5 text-xs text-[#54685f]">
            {{ selectedPin.venue }} · GPS {{ toGps(selectedPin.x, selectedPin.y).lat }}, {{ toGps(selectedPin.x, selectedPin.y).lng }}
            <template v-if="selectedPin.meta"> · {{ selectedPin.meta }}</template>
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2.5">
          <div v-if="selectedPin.capacity" class="min-w-[110px]">
            <div class="mb-1 flex justify-between text-[11px] font-semibold text-[#314a3f]">
              <span>Load</span>
              <span>{{ selectedPin.count ?? 0 }} / {{ selectedPin.capacity }}</span>
            </div>
            <div class="h-1.5 overflow-hidden rounded-full bg-[#e4eee8]">
              <div
                class="h-full rounded-full bg-[#06744f] transition-all"
                :style="{ width: Math.min(100, ((selectedPin.count ?? 0) / selectedPin.capacity) * 100) + '%' }"
              />
            </div>
          </div>
          <a
            :href="mapsUrl(selectedPin.x, selectedPin.y)"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1 rounded-full border border-[#c6dad0] bg-white px-3 py-1.5 text-xs font-semibold text-[#184836] transition hover:border-[#06744f] hover:bg-[#f2faf6]"
          >
            Google Maps <ExternalLink :size="12" />
          </a>
          <a
            v-if="selectedPin.href"
            :href="selectedPin.href"
            class="inline-flex items-center gap-1 rounded-full bg-[#06744f] px-3.5 py-1.5 text-xs font-bold text-white transition hover:bg-[#055b3e]"
          >
            View session
          </a>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.twin-grid {
  background-image:
    linear-gradient(to right, rgba(110, 231, 183, 0.16) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(110, 231, 183, 0.16) 1px, transparent 1px);
  background-size: 10% 10%;
}
.twin-tool {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  border: 1px solid #c9dcd2;
  border-radius: 999px;
  background: #fff;
  padding: 0.28rem 0.65rem;
  font-size: 0.72rem;
  font-weight: 700;
  color: #294539;
  transition: background 0.15s, border-color 0.15s, color 0.15s;
}
.twin-tool[data-active='true'] {
  border-color: #06744f;
  background: #06744f;
  color: #fff;
}
.twin-icon-btn {
  display: inline-flex;
  height: 1.65rem;
  width: 1.65rem;
  align-items: center;
  justify-content: center;
  border: 1px solid #c9dcd2;
  border-radius: 999px;
  background: #fff;
  color: #294539;
}
.twin-icon-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
</style>
