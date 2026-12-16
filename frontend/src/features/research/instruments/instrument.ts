import type { QuestionBackground } from './questionBackground'
import type { ContentBlock, Material } from './questionMaterial'

export type ResponseValue = number | string | number[] | Record<string, number> | null
export const itemKinds = {
  single: 'Single choice', multiple: 'Multiple choice', likert: 'Likert item',
  semantic: 'Semantic differential', text: 'Open text', number: 'Numeric input',
  slider: 'Numeric slider', ranking: 'Ranking', matrix: 'Matrix',
} as const
export type ItemKind = keyof typeof itemKinds
export type Question = {
  id?: string; title: string; options: string[]; variable?: string | null
  scale?: string; source?: string | null; materials?: Material[]; content_blocks?: ContentBlock[] | null; kind?: ItemKind
  time_limit_seconds?: number | null
  background?: QuestionBackground | null; canvas_layout?: 'compact' | null; grading?: { points: number; answers: number[] } | null
  required?: boolean; show_if?: { variable: string; option: number } | null; rows?: string[]; minimum?: number | null; maximum?: number | null
}

export function hasOptions(q: Question) {
  return !['text', 'number', 'slider'].includes(q.kind ?? 'single')
}

export function present(q: Question, value: ResponseValue | undefined) {
  if (value === null || value === undefined || value === '') return 'No recorded answer'
  if (Array.isArray(value)) return value.map(code => q.options[code]).join(q.kind === 'ranking' ? ' → ' : ', ') || 'No recorded answer'
  if (typeof value === 'object') return Object.entries(value).map(([row, code]) => (q.rows?.[Number(row)] ?? row) + ': ' + q.options[code]).join(' · ') || 'No recorded answer'
  if (typeof value === 'number' && hasOptions(q)) return q.options[value] ?? 'No recorded answer'
  return String(value)
}

export function complete(q: Question, value: ResponseValue | undefined) {
  if (value == null || value === '' || Array.isArray(value) && value.length === 0 ||
      typeof value === 'object' && Object.keys(value).length === 0) return q.required === false
  const isChoice = (code: unknown) => typeof code === 'number' &&
    Number.isInteger(code) && code >= 0 && code < q.options.length
  switch (q.kind) {
    case 'ranking':
    case 'multiple':
      return Array.isArray(value) && value.every(isChoice) && new Set(value).size === value.length &&
        (q.kind !== 'ranking' || value.length === q.options.length)
    case 'matrix':
      return typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === q.rows?.length &&
        q.rows.every((_, index) => isChoice(value[String(index)]))
    case 'number':
    case 'slider':
      return typeof value === 'number' && Number.isFinite(value) && Math.abs(value) <= 1e15 &&
        (q.kind !== 'slider' || Number.isInteger(value)) &&
        value >= (q.minimum ?? -1e15) && value <= (q.maximum ?? 1e15)
    case 'text':
      return typeof value === 'string' && !!value.trim() && Array.from(value).length <= 4000
    default:
      return isChoice(value)
  }
}


export function applicable(question: Question, questions: Question[], answers: (ResponseValue | undefined)[]): boolean {
  if (!question.show_if) return true
  const index = questions.findIndex(item => item.variable === question.show_if?.variable)
  return index >= 0 && applicable(questions[index], questions.slice(0, index), answers) &&
    answers[index] === question.show_if.option
}
