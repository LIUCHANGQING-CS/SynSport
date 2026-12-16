import { computed, onBeforeUnmount, ref, watch } from 'vue'

export const backgroundPalettes = {
  mist: { label: 'Blue mist', surface: '#edf5ff', ink: '#183553', accent: '#194fa3' },
  sand: { label: 'Warm sand', surface: '#faf2e4', ink: '#4e3425', accent: '#794221' },
  sage: { label: 'Soft sage', surface: '#edf5ec', ink: '#26452d', accent: '#315b39' },
  lavender: { label: 'Lavender', surface: '#f2edfa', ink: '#3d2f51', accent: '#5b3f80' },
  graphite: { label: 'Graphite', surface: '#263342', ink: '#ffffff', accent: '#8cd0ff' },
} as const

export type QuestionBackground =
  | { kind: 'preset'; palette: keyof typeof backgroundPalettes }
  | { kind: 'color'; color: string }
  | { kind: 'image'; material_id: string }

export const backgroundFileTypes = '.png,.jpg,.jpeg,.webp'

function contrastingInk(hex: string) {
  const luminance = [1, 3, 5].map((offset, index) => {
    const channel = parseInt(hex.slice(offset, offset + 2), 16) / 255
    const linear = channel <= .04045 ? channel / 12.92 : ((channel + .055) / 1.055) ** 2.4
    return linear * [.2126, .7152, .0722][index]
  }).reduce((sum, value) => sum + value)
  return luminance > .179 ? '#000000' : '#ffffff'
}

export function useQuestionBackground(
  getBackground: () => QuestionBackground | null | undefined,
  getBase: () => string,
  getPending: (id: string) => File | undefined,
) {
  const image = ref('')
  let blob = ''
  function release() {
    if (blob) URL.revokeObjectURL(blob)
    blob = ''
  }
  watch(() => {
    const background = getBackground()
    const id = background?.kind === 'image' && /^[a-f0-9]{32}$/.test(background.material_id) ? background.material_id : ''
    return [id, id ? getPending(id) : undefined, getBase()] as const
  }, ([id, file, base]) => {
    release()
    if (file) blob = URL.createObjectURL(file)
    image.value = blob || (id ? base + id : '')
  }, { immediate: true })
  onBeforeUnmount(release)

  const style = computed(() => {
    const background = getBackground()
    if (!background) return undefined
    if (background.kind === 'image' && image.value) return {
      '--question-photo': 'url("' + image.value + '")',
      '--question-surface': '#ffffff', '--question-ink': '#14243c', '--experience-accent': '#174fae',
    }
    if (background.kind === 'preset' && Object.hasOwn(backgroundPalettes, background.palette)) {
      const { surface, ink, accent } = backgroundPalettes[background.palette]
      return { '--question-surface': surface, '--question-ink': ink, '--experience-accent': accent, '--question-action-ink': contrastingInk(accent) }
    }
    if (background.kind === 'color' && /^#[a-fA-F0-9]{6}$/.test(background.color)) {
      const ink = contrastingInk(background.color)
      return { '--question-surface': background.color, '--question-ink': ink, '--experience-accent': ink, '--question-action-ink': contrastingInk(ink) }
    }
    return undefined
  })
  return { style, image }
}
