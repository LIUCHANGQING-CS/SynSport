export const fontOptions = {
  system: 'System sans-serif', serif: 'Georgia', humanist: 'Humanist sans-serif',
  classic: 'Classic serif', mono: 'Monospace',
} as const

export type Font = keyof typeof fontOptions

export type Appearance = {
  heading_font: Font | 'inherit'
  text_size: 'standard' | 'large' | 'extra_large'
  spacing: 'compact' | 'standard' | 'relaxed'
  corners: 'square' | 'soft' | 'rounded'
  palette: 'preset' | 'custom'
  accent: string
  surface: string
  ink: string
}

export const appearanceDefaults = (): Appearance => ({
  heading_font: 'inherit', text_size: 'standard', spacing: 'standard', corners: 'soft',
  palette: 'preset', accent: '#174fae', surface: '#ffffff', ink: '#14243c',
})

const fonts: Record<Font, string> = {
  system: 'system-ui, sans-serif',
  serif: 'Georgia, "Times New Roman", serif',
  humanist: '"Trebuchet MS", "Segoe UI", sans-serif',
  classic: 'Palatino, "Palatino Linotype", Georgia, serif',
  mono: 'ui-monospace, Menlo, Consolas, monospace',
}

const palettes = {
  academic: ['#174fae', '#ffffff', '#14243c'],
  forest: ['#476133', '#f9fcf4', '#202f17'],
  slate: ['#315670', '#f6f9fc', '#14243c'],
} as const

function luminance(color: string) {
  return [1, 3, 5].map((offset, index) => {
    const value = parseInt(color.slice(offset, offset + 2), 16) / 255
    const linear = value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4
    return linear * [.2126, .7152, .0722][index]
  }).reduce((sum, value) => sum + value)
}

export function paletteReadable(appearance: Appearance) {
  if (appearance.palette !== 'custom') return true
  const { accent, surface, ink } = appearance
  if (![accent, surface, ink].every(color => /^#[a-f0-9]{6}$/i.test(color))) return false
  return [[ink, surface], [accent, surface], ['#ffffff', accent]].every(([first, second]) => {
    const [low, high] = [luminance(first), luminance(second)].sort((a, b) => a - b)
    return (high + .05) / (low + .05) >= 4.5
  })
}

export function appearanceStyle(experience: Experience) {
  const appearance = experience.appearance ?? appearanceDefaults()
  const [accent, surface, ink] = appearance.palette === 'custom' && paletteReadable(appearance)
    ? [appearance.accent, appearance.surface, appearance.ink] : palettes[experience.theme] ?? palettes.academic
  return {
    '--experience-accent': accent, '--question-surface': surface, '--question-ink': ink,
    '--question-font': fonts[experience.font] ?? fonts.system,
    '--question-heading-font': fonts[appearance.heading_font === 'inherit' ? experience.font : appearance.heading_font] ?? fonts.system,
    '--question-size': { standard: '1rem', large: '1.125rem', extra_large: '1.25rem' }[appearance.text_size],
    '--question-padding': { compact: '.625rem', standard: '.875rem', relaxed: '1.125rem' }[appearance.spacing],
    '--question-radius': { square: '0', soft: '4px', rounded: '12px' }[appearance.corners],
  }
}

export type ParticipationMode = 'anonymous' | 'identified' | 'choice'
export type IdentityField = { key: string; label: string }
export type ParticipationPolicy = { mode: ParticipationMode; fields: IdentityField[]; legacy?: boolean }

export function participationPolicy(experience: Pick<Experience, 'participation_mode' | 'identity_fields' | 'allow_identified'>): ParticipationPolicy {
  if (experience.participation_mode) {
    return { mode: experience.participation_mode, fields: experience.identity_fields ?? [] }
  }
  return experience.allow_identified
    ? { mode: 'choice', fields: [{ key: 'name', label: 'Name' }, { key: 'student_id', label: 'Student ID' }], legacy: true }
    : { mode: 'anonymous', fields: [] }
}

export function identityPayload(policy: ParticipationPolicy, identified: boolean, values: Record<string, string>) {
  if (policy.mode === 'anonymous' || (policy.mode === 'choice' && !identified)) return {}
  return { identity: { fields: Object.fromEntries(policy.fields.map(field => [field.key, values[field.key]?.trim() ?? ''])) } }
}

export interface Experience {
  recruitment_mode?: 'open' | 'invitation'
  collection_protocol?: 'session_v1' | null
  opens_at?: string | null
  closes_at?: string | null
  theme: 'academic' | 'forest' | 'slate'
  font: Font
  appearance?: Appearance | null
  allow_anonymous_withdrawal?: boolean
  allow_identified: boolean
  participation_mode?: ParticipationMode | null
  identity_fields?: IdentityField[]
  progress: boolean
  animate_progress: boolean
  feedback: string
  feedback_every: number
  break_every: number
  estimated_minutes: number
  assistant: boolean
  illustration: 'none' | 'classroom'
  completion_animation: boolean
  thanks: string
}

export function defaults(): Experience {
  return {
    recruitment_mode: 'open', theme: 'academic', font: 'system', allow_identified: false, progress: true, animate_progress: false,
    feedback: '', feedback_every: 3, break_every: 0, estimated_minutes: 0,
    assistant: false, illustration: 'none', completion_animation: false, thanks: '',
  }
}
