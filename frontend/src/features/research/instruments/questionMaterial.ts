export type Material = { id: string; name: string; kind: 'pdf' | 'image' | 'video' | 'audio' | 'document' }

export type Placement = { x: number; y: number; width: number; height: number }
export type ContentBlock = { placement?: Placement | null } & (
  | { kind: 'text'; text: string }
  | { kind: 'code'; text: string; language: string }
  | { kind: 'link'; url: string; label: string }
  | { kind: 'file'; material_id: string; label: string }
)

export function defaultPlacement(index: number): Placement {
  return { x: 2 + (index % 4) * 24, y: 2 + Math.floor(index / 4) * 19, width: 22, height: 17 }
}

export function fitPlacement({ x, y, width, height }: Placement): Placement {
  const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, Math.round(value)))
  width = clamp(width, 15, 100)
  height = clamp(height, 12, 100)
  return { x: clamp(x, 0, 100 - width), y: clamp(y, 0, 100 - height), width, height }
}

export function validPlacement(value: Placement | null | undefined) {
  if (!value) return undefined
  const fitted = fitPlacement(value)
  return value.x === fitted.x && value.y === fitted.y &&
    value.width === fitted.width && value.height === fitted.height ? fitted : undefined
}

export function placementStyle({ x, y, width, height }: Placement, order: number) {
  return { '--block-x': x + '%', '--block-y': y + '%', '--block-width': width + '%', '--block-height': height + '%', '--block-order': order }
}

export const acceptedFiles = '.pdf,.png,.jpg,.jpeg,.webp,.gif,.mp4,.webm,.mp3,.m4a,.wav,.ogg,.oga,.doc,.docx,.pptx,.xlsx,.txt,.csv,.odt'

export function webLink(value: string) {
  const raw = value.trim()
  if (!/^https?:\/\//i.test(raw) || /[\s\\]/.test(raw)) return undefined
  try {
    const url = new URL(raw)
    if (url.hostname && !url.username && !url.password) return url.href
  } catch {
    return undefined
  }
}

export function contentBlocks(question: { content_blocks?: ContentBlock[] | null; materials?: Material[] }): ContentBlock[] {
  return question.content_blocks ?? (question.materials ?? []).map(item => ({ kind: 'file', material_id: item.id, label: '' }))
}

export function previewFileKind(filename: string): Material['kind'] {
  const extension = filename.split('.').pop()?.toLowerCase() ?? ''
  if (['png', 'jpg', 'jpeg', 'gif', 'webp'].includes(extension)) return 'image'
  if (['mp4', 'webm'].includes(extension)) return 'video'
  if (['mp3', 'm4a', 'wav', 'ogg', 'oga'].includes(extension)) return 'audio'
  return extension === 'pdf' ? 'pdf' : 'document'
}
