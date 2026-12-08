export type InstrumentType = 'survey' | 'quiz'
export type QuizScore = { earned: number; possible: number }
export function instrumentLink(slug: string, type: InstrumentType = 'survey') {
  return (type === 'quiz' ? '/quiz/' : '/?survey=') + encodeURIComponent(slug)
}

export type InstrumentSummary = {
  slug: string; instrument_type?: InstrumentType; title: string; status: string; project_id: number | null; published: string | null; responses: number
}
export type PersonalProfile = { display_name: string; affiliation: string; bio: string }
export type WorkspaceData = {
  projects: { id: number; title: string; target: number | null; archived_at?: string | null; standalone?: boolean }[]
  instruments: InstrumentSummary[]
  daily_chart: string
  daily: { day: string; responses: number }[]
  activity: { id: number; event: string; target: string; created: string }[]
  profile: { username: string; role: string; email: string | null; account_code: string; deployment_managed?: boolean; personal: PersonalProfile }
}
export type WorkspaceView = 'projects' | 'instruments' | 'quizzes' | 'builder' | 'collection' | 'analysis' | 'exports' | 'ethics' | 'audit' | 'settings'
export const workspaceGroups: { title: string; type?: InstrumentType; items: [WorkspaceView, string][] }[] = [
  { title: 'Surveys', type: 'survey', items: [['instruments', 'My questionnaires'], ['collection', 'Responses'], ['analysis', 'Analysis'], ['exports', 'Exports']] },
  { title: 'Quizzes', type: 'quiz', items: [['quizzes', 'My quizzes'], ['collection', 'Attempts'], ['analysis', 'Quiz analysis'], ['exports', 'Quiz exports']] },
  { title: 'Academic safeguards', items: [['ethics', 'Ethics & consent'], ['audit', 'Audit records']] },
  { title: 'Workspace', items: [['projects', 'Folders'], ['settings', 'Settings']] },
]
export const statusLabel: Record<string, string> = {
  draft: 'Unpublished draft', ready: 'Unpublished draft', open: 'Published', paused: 'Paused',
  closed: 'Ended', revoked: 'Revoked', archived: 'Archived', deleted: 'Deleted',
}
