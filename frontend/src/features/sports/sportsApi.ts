import { isWorkspacePath } from '../../shared/routes'

export const sports = ['badminton', 'basketball', 'football', 'running', 'tennis', 'volleyball', 'table-tennis', 'other'] as const
export const skills = ['beginner', 'intermediate', 'advanced'] as const
export const weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
export const bookings = ['unconfirmed', 'pending', 'booked', 'not-required'] as const

export type Sport = typeof sports[number]
export type Skill = typeof skills[number]

export type Profile = {
  display_name: string
  visibility: 'private' | 'members'
  share_availability: boolean
  contact_email: string
  contact_phone: string
  share_contact: boolean
  avatar_url: string | null
  preferences: { sport: Sport; skill: Skill }[]
  availability: { weekday: number; start: string; end: string }[]
}

export type Session = {
  id: number
  title: string
  sport: Sport
  skill: Skill | 'all'
  starts_at: string
  ends_at: string
  venue: string
  location: string
  booking: typeof bookings[number]
  capacity: number
  rules: string
  map_x?: number | null
  map_y?: number | null
  status: 'draft' | 'published' | 'cancelled'
  organizer_code: string
  participant_count: number
  places: number
  owned: boolean
  participation?: 'organizer' | 'confirmed' | 'waitlisted' | 'none'
  attendance?: 'present' | 'absent' | null
  match?: { score: number; reasons: string[] }
  conflicts?: { id: number; title: string; starts_at: string; ends_at: string; relation: 'organizer' | 'participant' }[]
}

export function label(value: string) {
  return value.replaceAll('-', ' ')
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch('/api/' + path, {
    method,
    headers: method === 'GET' ? undefined : {
      'Content-Type': 'application/json', 'X-SynSport-Request': '1',
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (response.status === 401) {
    const next = isWorkspacePath(location.pathname) ? location.pathname + location.search : '/dashboard'
    location.assign('/login?' + new URLSearchParams({ next }))
    throw new Error('Sign in to continue.')
  }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = data.detail
    throw new Error(typeof detail === 'string' ? detail
      : detail?.[0]?.msg?.replace(/^Value error, /, '') ?? 'The request could not be completed.')
  }
  return data
}

export function errorText(cause: unknown) {
  return cause instanceof Error ? cause.message : 'The request could not be completed.'
}
