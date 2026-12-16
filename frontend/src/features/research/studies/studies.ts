export const recruitmentLabels = { open: 'Recruiting', scheduled: 'Scheduled', paused: 'Paused', closed: 'Closed' }
export type RecruitmentStatus = keyof typeof recruitmentLabels
export type PublicStudy = {
  id: number
  title: string
  summary: string
  discipline: string
  status: RecruitmentStatus
}
export type PublicStudyDetail = PublicStudy & {
  questionnaires: {
    slug: string
    title: string
    description: string
    status: RecruitmentStatus
    participant_information: Record<string, string | null>
  }[]
}
