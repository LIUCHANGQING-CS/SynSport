<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { classroom } from './features/research/workspace/classroom'
import InstrumentMetadata from './features/research/instruments/InstrumentMetadata.vue'
import RevisionActions from './features/research/workspace/RevisionActions.vue'
import ExportActions from './features/research/analysis/ExportActions.vue'
import RetentionPanel from './features/research/collection/RetentionPanel.vue'
import ReliabilityPanel from './features/research/analysis/ReliabilityPanel.vue'
import CrossTabulation from './features/research/analysis/CrossTabulation.vue'
import ResponseDistribution from './features/research/analysis/ResponseDistribution.vue'
import QuestionMaterials from './features/research/instruments/QuestionMaterials.vue'
import QuestionCanvas from './features/research/instruments/QuestionCanvas.vue'
import QuestionView from './features/research/instruments/QuestionView.vue'
import QuestionCountdown from './features/research/instruments/QuestionCountdown.vue'
import { useQuestionTimer } from './features/research/instruments/questionTimer'
import { backgroundPalettes, type QuestionBackground } from './features/research/instruments/questionBackground'
import { contentBlocks, previewFileKind, validPlacement, webLink, type ContentBlock } from './features/research/instruments/questionMaterial'
import { useDraftHistory } from './features/research/workspace/draftHistory'
import { newDraftType, useWorkingDraft } from './features/research/workspace/workingDraft'
import QuizGrading from './features/research/analysis/QuizGrading.vue'
import { applicable, complete, hasOptions, itemKinds, present, type ItemKind, type Question, type ResponseValue } from './features/research/instruments/instrument'
import type { PaperRecord } from './features/research/collection/PaperEntry.vue'
import VersionRecord from './features/research/workspace/VersionRecord.vue'
import AboutResearch from './features/research/studies/AboutResearch.vue'
import PublicInfoPage from './features/marketing/PublicInfoPage.vue'
import SportsInfoPage from './features/sports/SportsInfoPage.vue'
import SiteFooter from './shared/layout/SiteFooter.vue'
import SiteHeader from './shared/layout/SiteHeader.vue'
import WithdrawalForm from './features/research/collection/WithdrawalForm.vue'
import StudyShare from './features/research/studies/StudyShare.vue'
import RecruitmentPanel from './features/research/collection/RecruitmentPanel.vue'
import WorkspaceShell from './features/research/workspace/WorkspaceShell.vue'
import WorkspaceCollection from './features/research/collection/WorkspaceCollection.vue'
import { instrumentLink, statusLabel, workspaceGroups, type InstrumentType, type QuizScore, type WorkspaceData, type WorkspaceView, type PersonalProfile } from './features/research/workspace/workspace'
import { isWorkspaceLocation, sessionRequiredEvent, signOutKey, workspaceFetch, workspaceLogin } from './features/research/workspace/workspaceSession'
import AuthPortal from './features/account/AuthPortal.vue'
import ResearchHome from './features/research/studies/ResearchHome.vue'
import StudyWorkflow from './features/research/studies/StudyWorkflow.vue'
import ResearchStudies from './features/research/studies/ResearchStudies.vue'
import ResearchStudyDetail from './features/research/studies/ResearchStudyDetail.vue'
import type { PublicStudy, PublicStudyDetail } from './features/research/studies/studies'
import QuestionAppearance from './features/research/instruments/QuestionAppearance.vue'
import ParticipantProgress from './features/research/collection/ParticipantProgress.vue'
import ParticipationSettings from './features/research/collection/ParticipationSettings.vue'
import ParticipationFields from './features/research/collection/ParticipationFields.vue'
import { appearanceStyle, defaults, identityPayload, paletteReadable, participationPolicy, type Experience, type ParticipationPolicy } from './features/research/instruments/experience'

function newQuestion(): Question { return { title: '', options: ['', ''], scale: 'nominal', kind: 'single', required: true } }
function changeItemKind(question: Question, kind: ItemKind) {
  if (question.kind !== kind) question.grading = null
  question.kind = kind
  if (kind === 'text' || kind === 'number' || kind === 'slider') question.options = []
  else if (question.options.length < 2) question.options = ['', '']
  if (kind === 'matrix' && !question.rows?.length) question.rows = ['']
  question.minimum = kind === 'slider' ? 0 : null
  question.maximum = kind === 'slider' ? 100 : null
  question.scale = kind === 'likert' || kind === 'semantic' || kind === 'ranking' ? 'ordinal' : 'nominal'
}
function removeOption(question: Question, index: number) {
  question.options.splice(index, 1)
  if (question.grading) question.grading.answers = question.grading.answers.filter(code => code !== index).map(code => code > index ? code - 1 : code)
}
const researchFields = [
  ['institution', 'Institution'], ['investigator', 'Principal investigator'],
  ['contact', 'Research and participant contact'], ['eligibility', 'Who may take part'],
  ['procedures', 'What participants will do and expected time'],
  ['risks', 'Foreseeable risks or discomfort'], ['benefits', 'Expected benefits'],
  ['compensation', 'Compensation or incentives'], ['data_use', 'Data collected, access and use'],
  ['retention', 'Storage, retention period and deletion'],
  ['withdrawal', 'Withdrawal process and limits after anonymous submission'],
  ['dissemination', 'Use in publications and data sharing'],
  ['instrument_source', 'Questionnaire sources, adaptations and validation status'],
  ['ethics_details', 'Review body and decision reference, or reason review was not conducted'],
] as const
type Research = Record<(typeof researchFields)[number][0], string> & { ethics_status: string }
function newResearch(): Research {
  return { ...Object.fromEntries(researchFields.map(([key]) => [key, ''])), ethics_status: 'pending' } as Research
}
const ethicsLabels: Record<string, string> = {
  pending: 'Pending', approved: 'Approved', exempt: 'Exempt by documented decision', not_required: 'Not required', rejected: 'Rejected', not_reviewed: 'Legacy: not reviewed',
}
type DeletedInstrument = { id: number | string; title: string | null; instrument_type: InstrumentType; status: 'deleted';
  deleted_at: string; slug?: string; project_id?: number | null; responses?: number; retention_available?: boolean }
type CollectionWindow = { opens_at: string | null; closes_at: string | null }
type Survey = { timed_questions?: boolean; has_published_version?: number; collection_window?: CollectionWindow; recruitment_status?: string; instrument_type?: InstrumentType; recruitment_mode?: 'open' | 'invitation'; responses?: number; parent_slug?: string | null; experience?: Experience | null; project_id: number | null; research: Research | null; consent_version: string | null; slug: string; title: string; description: string; questions: Question[]; status: string }
type Report = { survey: Survey; quiz_scores?: { attempts: number; possible: number; mean: number | null; median: number | null; distribution: { earned: number; count: number }[] }; collection_metrics?: { consented_starts: number; submitted: number; completion_rate: number | null } | null; counts: number[][]; total: number; source_filter?: string | null; items?: { answered: number; missing: number; not_applicable?: number; timed_out?: number; percentages: (number | null)[]; chart?: string; kind: ItemKind; intervals?: ([number, number] | null)[];
  numeric?: { mean: number; median: number; sample_sd: number | null; min: number; max: number };
  rows?: { title: string; counts: number[]; percentages: (number | null)[]; chart: string }[] }[] }
const query = new URLSearchParams(location.search)
const authPortal = ['/login', '/register'].includes(location.pathname.replace(/\/$/, ''))
const admin = isWorkspaceLocation(new URL(location.href))
const quizPath = location.pathname.match(/^\/quiz\/([a-z0-9-]+)\/?$/)?.[1]
const slug = quizPath ?? query.get('survey')
const classroomPreview = !admin && query.get('preview') === 'classroom'
const publicPath = !admin && !slug && !classroomPreview ? location.pathname.replace(/\/$/, '') : ''
const workflowPage = publicPath === '/workflow'
const studiesPage = publicPath === '/studies'
const studyId = publicPath.match(/^\/studies\/(\d+)$/)?.[1]
const aboutPage = publicPath === '/about'
const sportsInfoPage = (['how-it-works', 'community', 'contact'] as const).find(page => publicPath === '/' + page)
const infoPage = (['help', 'guidelines', 'privacy', 'terms'] as const).find(page => publicPath === '/' + page)
const withdrawalPage = publicPath === '/withdraw'

const surveys = ref<Survey[]>([])
const deletedInstruments = ref<DeletedInstrument[]>([])
const publicStudies = ref<PublicStudy[]>([])
const publicStudy = ref<PublicStudyDetail>()
const survey = ref<Survey>()
const report = ref<Report>()
const showIntervals = ref(false)
const answer = ref<(ResponseValue | undefined)[]>([])
const stage = ref(-1)
const done = ref(false)
const quizScore = ref<QuizScore>()
const consent = ref(false)
const identified = ref(false)
const identityDetails = ref<Record<string, string>>({})
const busy = ref(false)
const error = ref('')
const message = ref('')
const projects = ref<WorkspaceData['projects']>([])
const editing = ref(false)
const administrator = ref(false)
const auditRows = ref<{ id: number; event: string; target: string; actor: number | null; created: string }[]>([])
const copyLinks = ref<Record<string, string>>({})
const projectFields = [
  ['title', 'Research title'], ['discipline', 'Discipline (optional)'], ['abstract', 'Abstract'], ['objectives', 'Objectives'],
  ['questions', 'Research questions'], ['hypotheses', 'Hypotheses (optional)'],
  ['co_investigators', 'Co-investigators (optional)'], ['orcid', 'ORCID (optional)'],
  ['methodology', 'Methodology'], ['population', 'Target population'], ['inclusion', 'Inclusion criteria'],
  ['exclusion', 'Exclusion criteria'], ['sampling_strategy', 'Sampling strategy'],
  ['ethics_reference', 'Ethics reference (if assigned)'], ['preregistration', 'Preregistration URL (optional)'],
  ['funding', 'Funding declaration'], ['conflicts', 'Conflict of interest declaration'],
  ['data_management', 'Data management plan'], ['references', 'References (optional)'],
] as const
const optionalProjectKeys = ['discipline', 'hypotheses', 'co_investigators', 'orcid', 'ethics_reference', 'preregistration', 'references']
const projectDraft = ref<Record<string, string | number>>({ sample_size: 1 })
type PublicationIssue = { code: string; message: string; fields: string[] }
const publication = ref<{ item: Survey; issues: PublicationIssue[] }>()
const protocolDraft = ref<Record<string, string | number>>({})
const protocolBaseline = ref('')
const protocolFields = [...projectFields, ['sample_size', 'Target sample size'] as const]

function publicationFieldLabel(field: string) {
  return protocolFields.find(([key]) => key === field)?.[1]
    ?? researchFields.find(([key]) => key === field)?.[1]
    ?? ({ ethics_status: 'Ethics review status', description: 'Introduction' } as Record<string, string>)[field]
    ?? field.replaceAll('_', ' ')
}

function publicationStep(issue: PublicationIssue): BuilderStep {
  if (issue.code === 'details' || issue.code === 'questions') return issue.code
  if (issue.code === 'consent' || issue.code === 'ethics') return 'consent'
  return 'collection'
}

async function openPublicationIssue(issue: PublicationIssue) {
  const step = publicationStep(issue)
  openBuilderStep(step)
  await nextTick()
  const path = step === 'consent' ? 'research.' + issue.fields[0] : issue.fields[0]
  const field = [...(builderForm.value?.querySelectorAll<HTMLElement>('[data-error-field]') ?? [])]
    .find(control => control.dataset.errorField === path)
  const protocol = issue.code === 'protocol' ? document.getElementById('publication-protocol') : null
  const next = field ?? protocol?.querySelector<HTMLElement>('input:invalid, textarea:invalid')
    ?? document.getElementById('builder-step-title')
  next?.focus()
  next?.scrollIntoView({ block: 'center' })
}

async function checkPublication(item: Survey) {
  const state = await request<{ issues: PublicationIssue[] }>('/admin/surveys/' + item.slug + '/publication')
  if (item.project_id && state.issues.some(issue => issue.code === 'protocol')) {
    const project = await request<{ metadata: Record<string, string | number | null> }>('/admin/projects/' + item.project_id)
    protocolDraft.value = Object.fromEntries(protocolFields.map(([key]) => [key, project.metadata[key] ?? '']))
    protocolBaseline.value = JSON.stringify(protocolDraft.value)
  }
  publication.value = { item, issues: state.issues }
  return !state.issues.length
}

async function focusFirstPublicationIssue() {
  const issues = publication.value?.issues ?? []
  const first = issues.find(issue => issue.code !== 'working_copy') ?? issues[0]
  if (first) await openPublicationIssue(first)
}

async function startPublication(item: Survey) {
  if (await preview(item, true) && !await checkPublication(item)) await focusFirstPublicationIssue()
}

async function commitPublicationProtocol(item: Survey) {
  const form = document.getElementById('publication-protocol')
  const invalid = Array.from(form?.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>('input, textarea') ?? [])
    .find(field => !field.validity.valid || !field.value.trim())
  if (invalid) {
    openBuilderStep('collection')
    await nextTick()
    invalid.focus()
    invalid.reportValidity()
    message.value = ''
    error.value = 'Complete the study protocol field: ' + publicationFieldLabel(invalid.name) + '.'
    return false
  }
  const values = Object.fromEntries(Object.entries(protocolDraft.value).filter(([, value]) => value !== ''))
  await request('/admin/projects/' + item.project_id, 'PUT', values)
  protocolBaseline.value = JSON.stringify(protocolDraft.value)
  return true
}

async function savePublicationProtocol() {
  const item = publication.value?.item
  if (!item?.project_id || !await commitPublicationProtocol(item)) return
  if (!await checkPublication(item)) await focusFirstPublicationIssue()
  message.value = 'Study protocol saved. Use Publish at the top when you are ready.'
}

async function completePublication(item: Survey) {
  try {
    await setStatus(item, 'open')
  } catch (failure) {
    if (failure instanceof RequestError && failure.status === 409) await checkPublication(item)
    throw failure
  }
  publication.value = undefined
  navigate(item.instrument_type === 'quiz' ? 'quizzes' : 'instruments', item.instrument_type)
  await nextTick()
  document.getElementById('instrument-' + item.slug)?.focus()
}

const transitions: Record<string, [string,string][]> = {
  draft: [['open', 'Publish'], ['archived', 'Archive']],
  ready: [['open', 'Publish'], ['archived', 'Archive']],
  open: [['paused', 'Pause collection'], ['closed', 'End collection']],
  paused: [['open', 'Resume collection'], ['closed', 'End collection']],
  closed: [['archived', 'Archive']], revoked: [['archived', 'Archive']], archived: [],
}
const signedIn = ref(false)
const publicSession = ref<'checking' | 'signed-in' | 'signed-out'>('checking')
async function refreshPublicSession() {
  try {
    const response = await fetch('/api/auth/me', { cache: 'no-store', signal: AbortSignal.timeout(5000) })
    if (response.ok) publicSession.value = 'signed-in'
    else if (response.status === 401 || publicSession.value === 'checking') publicSession.value = 'signed-out'
  } catch {
    if (publicSession.value === 'checking') publicSession.value = 'signed-out'
  }
}
function refreshPublicAfterReturn() {
  if (document.visibilityState === 'visible') void refreshPublicSession()
}

const checkingSession = ref(admin)
const sessionCheckFailed = ref(false)
let redirectingToLogin = false
const auditLoaded = ref(false)
const personalDraft = ref<PersonalProfile>({ display_name: '', affiliation: '', bio: '' })
async function savePersonalProfile() {
  const saved = await request<PersonalProfile>('/account/profile', 'PUT', personalDraft.value)
  if (workspace.value) workspace.value.profile.personal = saved
  personalDraft.value = { ...saved }
  message.value = 'Personal information saved.'
}
const workspaceView = ref<WorkspaceView>('instruments')
const workspaceType = ref<InstrumentType>('survey')
const workspace = ref<WorkspaceData>()
const activeProject = ref<{ id: number; title: string; metadata: Record<string, unknown>; archived_at?: string | null }>()
const editingProject = ref(false)
const versions = ref<{ slug: string; parent_slug: string | null; title: string; status: string; published: string | null; checksum: string | null }[]>([])
const versionTarget = ref('')
const projectFilter = ref<number>()
const collectionSlug = ref('')
const collectionOffset = ref(0)
const paperSaved = ref(0)
const pilotAnswers = ref<(ResponseValue | undefined)[]>([])
const pilotConsent = ref(false)
const collection = ref<{ records: { participant_id: string | null; anonymous_label?: string | null; created: string; disposition: string; reason: string | null; answers: ResponseValue[]; source?: string | null; paper_reference?: string | null; has_identity?: boolean; timed_out?: number[]; score?: QuizScore }[]; questions: Question[]; consent_version?: string; participation?: ParticipationPolicy; has_more: boolean }>({ records: [], questions: [], has_more: false })
const builderSteps = [
  ['details', 'Questionnaire details'],
  ['questions', 'Questions'],
  ['consent', 'Participant information and consent'],
  ['collection', 'Response schedule'],
] as const
type BuilderStep = typeof builderSteps[number][0]
const builderStep = ref<BuilderStep>('details')
const builderIndex = computed(() => builderSteps.findIndex(([step]) => step === builderStep.value))
const builderForm = ref<HTMLFormElement>()
const questionDesign = ref<HTMLDetailsElement>()
const selectedQuestion = ref(0)
const draggingQuestion = ref<number>()
const ethicsRecord = ref<Survey>()
const importInput = ref<HTMLInputElement>()
const draftBaseline = ref('')
const projectForm = ref<HTMLDetailsElement>()
type FieldIssue = { loc: (string | number)[]; msg: string }
class RequestError extends Error {
  constructor(message: string, readonly status: number, readonly issues: FieldIssue[] = []) { super(message) }
}
const pendingCanvasFiles = reactive(new Map<string, File>())
function draftExperience(experience?: Experience | null): Experience {
  return {
    ...defaults(), ...experience,
    allow_anonymous_withdrawal: false,
    estimated_minutes: 0,
    illustration: 'none',
    animate_progress: false,
    completion_animation: false,
  }
}
const draft = ref({ instrument_type: 'survey' as InstrumentType, slug: '', title: '', description: '', project_id: null as number | null, research: newResearch(), experience: defaults(), questions: [newQuestion()] })
draftBaseline.value = JSON.stringify(draft.value)
const editorExperience = computed(() => draftExperience(draft.value.experience))
type Draft = typeof draft.value
const working = useWorkingDraft({
  draft, baseline: draftBaseline, step: builderStep, question: selectedQuestion, files: pendingCanvasFiles,
  account: () => workspace.value?.profile.account_code,
  referenced: known => [...new Set(draft.value.questions.flatMap(item => {
    const ids = contentBlocks(item).flatMap(block =>
      block.kind === 'file' && !item.materials?.some(file => block.material_id === file.id) ? [block.material_id] : [])
    if (item.background?.kind === 'image' && (pendingCanvasFiles.has(item.background.material_id) || known.has(item.background.material_id))) {
      ids.push(item.background.material_id)
    }
    return ids
  }))],
})
const { status: autosaveStatus, message: autosaveMessage } = working
const { undoStack, redoStack, undo, redo, resetHistory } = useDraftHistory(draft, draftBaseline, working.slot)
const autosaveLabel = computed(() => ({
  ready: 'Auto-save is on', saving: 'Saving…', saved: 'Saved to server', offline: 'Cloud sync paused',
  error: 'Saving delayed', conflict: 'Two working copies',
}[autosaveStatus.value]))
const workspacePosition = computed(() => ({
  view: workspaceView.value, type: workspaceType.value,
  slot: workspaceView.value === 'builder' ? working.slot.value : undefined,
  step: workspaceView.value === 'builder' ? builderStep.value : undefined,
  question: workspaceView.value === 'builder' && builderStep.value === 'questions' ? selectedQuestion.value : undefined,
  project: workspaceView.value === 'projects' ? activeProject.value?.id : undefined,
  instrument: workspaceView.value === 'analysis' ? report.value?.survey.slug : workspaceView.value === 'collection' ? collectionSlug.value || undefined : undefined,
  preview: workspaceView.value === 'analysis' ? previewOnly.value : undefined,
}))
type WorkspacePosition = typeof workspacePosition.value
let workspaceHistoryReady = false
let restoringPosition = false
const savedDraftSlots = new Map<string, string>()
function recordWorkspacePosition(replace = false) {
  const position = workspacePosition.value
  const url = new URL('/workspace', location.origin)
  if (position.view !== 'instruments') url.searchParams.set('view', position.view)
  if (position.slot) url.searchParams.set('draft', position.slot)
  if (position.step) url.searchParams.set('step', position.step)
  if (position.question !== undefined) url.searchParams.set('question', String(position.question + 1))
  if (position.project) url.searchParams.set('project', String(position.project))
  if (position.instrument) url.searchParams.set('instrument', position.instrument)
  if (position.preview) url.searchParams.set('preview', '1')
  if (position.type === 'quiz') url.searchParams.set('type', 'quiz')
  if (replace) history.replaceState({ workspacePosition: position }, '', url)
  else if (url.href !== location.href) history.pushState({ workspacePosition: position }, '', url)
}
watch(workspacePosition, position => {
  if (!workspaceHistoryReady || restoringPosition || redirectingToLogin) return
  if (position.view === 'builder' && !position.slot) return
  const previous = history.state?.workspacePosition as WorkspacePosition | undefined
  const savedDraft = previous?.slot && position.slot && savedDraftSlots.get(previous.slot) === position.slot
  recordWorkspacePosition(Boolean(savedDraft))
})

async function openDraftFromWorkspace(slot: string, type: InstrumentType) {
  const target = savedDraftSlots.get(slot) ?? slot
  const newType = newDraftType(target)
  if (newType) {
    if (target === working.slot.value) workspaceView.value = 'builder'
    else await openNewQuestionnaire(newType, target)
    return true
  }
  const item = surveys.value.find(survey => 'survey-' + survey.slug === target)
  if (!item) {
    navigate(type === 'quiz' ? 'quizzes' : 'instruments', type)
    return false
  }
  if (target === working.slot.value && ['draft', 'ready'].includes(item.status)) {
    workspaceView.value = 'builder'
    return true
  }
  return preview(item, true)
}

async function restoreWorkspacePosition(event: PopStateEvent) {
  const position = event.state?.workspacePosition as WorkspacePosition | undefined
  if (!position || !workspaceHistoryReady || redirectingToLogin) return
  restoringPosition = true
  try {
    if (position.view === 'builder' && position.slot) {
      if (!await openDraftFromWorkspace(position.slot, position.type)) {
        await nextTick()
        recordWorkspacePosition(true)
        return
      }
      if (position.step) openBuilderStep(position.step)
      if (position.question !== undefined) selectQuestion(Math.min(position.question, draft.value.questions.length - 1))
    } else if (position.view === 'analysis' && position.instrument) {
      const saved = surveys.value.find(item => item.slug === position.instrument)
      if (position.preview && saved) await preview(saved, false)
      else await showResults(position.instrument)
    } else if (position.view === 'collection' && position.instrument) {
      navigate('collection', position.type)
      await loadCollection(position.instrument, 0)
    } else if (position.view === 'projects' && position.project) await openProject(position.project)
    else navigate(position.view, position.type)
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'This workspace page could not be restored.'
  } finally {
    await nextTick()
    restoringPosition = false
  }
}
watch([workspaceView, working.slot], () => {
  if (workspaceView.value !== 'builder') {
    const syncing = working.flush()
    if (workspace.value && ['instruments', 'quizzes'].includes(workspaceView.value)) {
      void working.listNew()
      void syncing.then(working.listNew)
    }
  }
})

async function openEditor(key: string, fallback: Draft) {
  publication.value = undefined
  const account = workspace.value?.profile.account_code
  const legacy = key === 'new-survey' ? 'new' : key === 'new-quiz' ? key : key.slice(7)
  await working.open(key, fallback, account && !/^new-(survey|quiz)-/.test(key) ? 'synsport:instrument:' + account + ':' + legacy : undefined)
  editing.value = !!draft.value.slug
  workspaceType.value = draft.value.instrument_type
  workspaceView.value = 'builder'
  await nextTick()
  resetHistory()
}
watch(() => draft.value.questions.length, length => { selectedQuestion.value = Math.min(selectedQuestion.value, length - 1) })
const dirty = computed(() => admin && signedIn.value && JSON.stringify(draft.value) !== draftBaseline.value)
const projectDirty = computed(() => Object.entries(projectDraft.value).some(([key, value]) => key === 'sample_size' ? value !== 1 : value !== ''))
const matchesWorkspace = (item: { instrument_type?: InstrumentType; project_id: number | null }) =>
  (item.instrument_type ?? 'survey') === workspaceType.value && (!projectFilter.value || item.project_id === projectFilter.value)
const scopedInstruments = computed(() => (workspace.value?.instruments ?? []).filter(matchesWorkspace))
const scopedSurveys = computed(() => surveys.value.filter(matchesWorkspace))
const listedDrafts = computed(() => working.newDrafts.value.filter(item => newDraftType(item.slot) === workspaceType.value && !projectFilter.value))
const listedSurveys = computed(() => scopedSurveys.value.filter(item => !listedDrafts.value.some(draft => draft.survey_slug === item.slug)))
const listedDeleted = computed(() => deletedInstruments.value.filter(item =>
  item.instrument_type === workspaceType.value && (!projectFilter.value || item.project_id === projectFilter.value)))
const listedInstrumentCount = computed(() => listedSurveys.value.length + listedDrafts.value.length)
const noun = computed(() => workspaceType.value === 'quiz' ? 'quiz' : 'questionnaire')
const plural = computed(() => workspaceType.value === 'quiz' ? 'quizzes' : 'questionnaires')
const experience = computed(() => survey.value?.experience ?? defaults())
const participantPolicy = computed(() => participationPolicy(experience.value))
const isIdentified = computed(() => participantPolicy.value.mode === 'identified' ||
  (participantPolicy.value.mode === 'choice' && identified.value))
const identityComplete = computed(() => !isIdentified.value ||
  participantPolicy.value.fields.every(field => !!identityDetails.value[field.key]?.trim()))
const question = computed(() => survey.value?.questions[stage.value])
const review = computed(() => stage.value === survey.value?.questions.length)
const finishedTimedQuestions = ref(new Set<number>())
const timedOutQuestions = ref(new Set<number>())
const timeoutNotice = ref('')
const invitationCode = ref('')
const materialAccess = ref('')
const usesServerCollection = computed(() => experience.value.collection_protocol === 'session_v1')
const serverTimed = computed(() => usesServerCollection.value && !!question.value?.time_limit_seconds)
type TimedStatus = { remaining_ms: number; sequence: number; answer: ResponseValue; sealed: boolean; timed_out: boolean }
const timedStatus = ref<TimedStatus>()
const timedError = ref('')
const timedBusy = ref(false)
let sequence = 0
let pendingTimedSave: number | undefined

function collectionPath(suffix: string) {
  return '/surveys/' + encodeURIComponent(slug!) + '/' + suffix
}

function collectionRequest<T>(suffix: string, payload: unknown) {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), 8000)
  return request<T>(collectionPath(suffix), 'POST', payload, controller.signal)
    .finally(() => window.clearTimeout(timer))
}

function collectionCredentials() {
  return { consent: consent.value, consent_version: survey.value?.consent_version, submission }
}

async function beginCollection() {
  if (survey.value) {
    try {
      const started = await collectionRequest<{ questions: Question[]; material_access: string }>('start', {
        ...collectionCredentials(),
        ...(experience.value.recruitment_mode === 'invitation' && invitationCode.value.trim() ? { invitation: invitationCode.value.trim() } : {}),
      })
      survey.value.questions = started.questions
      materialAccess.value = started.material_access
      invitationCode.value = ''
    } catch (reason) {
      if (!(reason instanceof RequestError) || reason.message !== 'This attempt has ended.') throw reason
      submission = crypto.randomUUID().replaceAll('-', '')
      try { sessionStorage.setItem('synsport:attempt:' + slug, submission) } catch { /* Retry without storage. */ }
      invitationCode.value = ''
      throw new Error(experience.value.recruitment_mode === 'invitation'
        ? 'This attempt ended. Ask the researcher for a fresh invitation code.'
        : 'This attempt ended. Select Begin again to open a new attempt.')
    }
  }
  advance(1)
}

async function startTimedQuestion() {
  const index = stage.value
  timedStatus.value = undefined
  timedError.value = ''
  if (!serverTimed.value) return
  timedBusy.value = true
  try {
    const status = await collectionRequest<TimedStatus>('timed/' + index,
      { ...collectionCredentials(), action: 'start' })
    if (stage.value !== index) return
    sequence = status.sequence
    timedStatus.value = status
    answer.value[index] = status.answer
    if (status.sealed) acceptTimedResult(index, status)
    else if (!status.remaining_ms) {
      timedBusy.value = false
      await finishTimedQuestion()
    }
  } catch {
    timedError.value = 'The timer could not be loaded. Retry to retrieve the same deadline.'
  } finally { timedBusy.value = false }
}
watch(stage, () => { void startTimedQuestion() }, { flush: 'post' })

function acceptTimedResult(index: number, status: TimedStatus) {
  answer.value[index] = status.answer
  if (status.timed_out) timedOutQuestions.value.add(index)
  finishedTimedQuestions.value.add(index)
  timeoutNotice.value = status.timed_out ? 'Time expired. No complete answer was received.' :
    !status.remaining_ms ? 'Time expired. Your recorded answer was kept.' : ''
  stage.value = findNextQuestion(1)
}

async function finishTimedQuestion() {
  if (timedBusy.value || !timedStatus.value) return
  clearTimeout(pendingTimedSave)
  const index = stage.value
  timedBusy.value = true
  timedError.value = ''
  try {
    const result = await collectionRequest<TimedStatus>('timed/' + index, {
      ...collectionCredentials(), action: 'finish', sequence: ++sequence, answer: answer.value[index] ?? null,
    })
    if (stage.value === index) acceptTimedResult(index, result)
  } catch {
    timedError.value = 'The timed answer could not be confirmed. Retry to check what the server received.'
  } finally { timedBusy.value = false }
}

function queueTimedSave(index: number, value: ResponseValue | undefined) {
  clearTimeout(pendingTimedSave)
  const order = ++sequence
  pendingTimedSave = window.setTimeout(() => {
    void collectionRequest('timed/' + index, {
      ...collectionCredentials(), action: 'save', sequence: order, answer: value ?? null,
    }).catch(() => { /* The finish request retries with the current answer and reports failure. */ })
  }, 120)
}
const timer = useQuestionTimer(
  () => question.value && !done.value && (!serverTimed.value || timedStatus.value) ? stage.value : null,
  () => serverTimed.value ? (timedStatus.value?.remaining_ms ?? 0) / 1000 : question.value?.time_limit_seconds,
  expireQuestion,
)
const timeRemaining = timer.remaining
const hasTimedQuestions = computed(() => !!(survey.value?.timed_questions || survey.value?.questions.some(item => !!item.time_limit_seconds)))

function findNextQuestion(direction: 1 | -1) {
  const items = survey.value?.questions ?? []
  let index = stage.value + direction
  while (index >= 0 && index < items.length &&
    (!applicable(items[index], items, answer.value) || finishedTimedQuestions.value.has(index))) index += direction
  return index
}

function expireQuestion() {
  if (serverTimed.value) {
    void finishTimedQuestion()
    return
  }
  const item = question.value
  if (!item || finishedTimedQuestions.value.has(stage.value)) return
  const hasAnswer = complete({ ...item, required: true }, answer.value[stage.value])
  if (!hasAnswer) {
    answer.value[stage.value] = null
    timedOutQuestions.value.add(stage.value)
  }
  finishedTimedQuestions.value.add(stage.value)
  timeoutNotice.value = hasAnswer ? 'Time expired. Your answer was kept.' : 'Time expired. This question was marked as unanswered.'
  stage.value = findNextQuestion(1)
}

function advance(direction: 1 | -1) {
  timeoutNotice.value = ''
  if (direction === 1 && question.value?.time_limit_seconds) {
    if (serverTimed.value) {
      void finishTimedQuestion()
      return
    }
    if (timer.expired()) {
      expireQuestion()
      return
    }
    finishedTimedQuestions.value.add(stage.value)
  }
  stage.value = findNextQuestion(direction)
}

function setResponse(value: ResponseValue | undefined) {
  if (serverTimed.value && (!timedStatus.value || timedBusy.value)) return
  if (timer.expired()) {
    expireQuestion()
    return
  }
  answer.value[stage.value] = value
  if (serverTimed.value) queueTimedSave(stage.value, value)
}

function editResponse(index: number) {
  timeoutNotice.value = ''
  stage.value = index
}
function visibleAnswer(items: Question[], answers: (ResponseValue | undefined)[], index: number) {
  return applicable(items[index], items, answers) ? answers[index] ?? null : null
}
function allComplete(items: Question[], answers: (ResponseValue | undefined)[], timeouts?: ReadonlySet<number>) {
  return items.every((item, index) => !applicable(item, items, answers) || timeouts?.has(index) || complete(item, answers[index]))
}
let submission = ''

function clearWorkspace() {
  working.detach()
  signedIn.value = false
  administrator.value = false
  report.value = undefined
  surveys.value = []
  deletedInstruments.value = []
  projects.value = []
  auditRows.value = []
  auditLoaded.value = false
  copyLinks.value = {}
  projectDraft.value = { sample_size: 1 }
  pendingCanvasFiles.clear()
  draft.value = { instrument_type: 'survey', slug: '', title: '', description: '', project_id: null, research: newResearch(), experience: defaults(), questions: [newQuestion()] }
  editing.value = false
  builderStep.value = 'details'
  workspaceView.value = 'instruments'
  workspaceType.value = 'survey'
  workspace.value = undefined
  activeProject.value = undefined
  projectFilter.value = undefined
  collectionSlug.value = ''
  collection.value = { records: [], questions: [], has_more: false }
  draftBaseline.value = JSON.stringify(draft.value)
}

async function request<T>(path: string, method = 'GET', payload?: unknown, signal?: AbortSignal, extraHeaders?: Record<string, string>): Promise<T> {
  const headers: Record<string,string> = { ...extraHeaders }
  if (admin) headers['X-SynSport-Request'] = '1'
  if (payload !== undefined) headers['Content-Type'] = 'application/json'
  const send = admin ? workspaceFetch : fetch
  const response = await send('/api' + path, {
    method, headers, signal, body: payload === undefined ? undefined : JSON.stringify(payload),
  })
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}))
    throw new RequestError(typeof problem.detail === 'string' ? problem.detail : 'Check the fields and try again.', response.status, Array.isArray(problem.detail) ? problem.detail : [])
  }
  return response.json()
}
async function run(action: () => Promise<unknown>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  message.value = ''
  try { await action() }
  catch (e) {
    if (redirectingToLogin) return
    if (e instanceof RequestError && e.status === 403) {
      error.value = 'Permission denied. ' + e.message
    } else {
      error.value = e instanceof Error ? e.message : 'Something went wrong.'
    }
    const target = workspaceView.value === 'builder' && e instanceof RequestError && e.status === 422
      ? locateBuilderIssue(e) : undefined
    busy.value = false
    await nextTick()
    const field = target?.field ?? target?.section
    ;(field ?? document.getElementById('operation-error'))?.focus()
    field?.scrollIntoView({ block: 'center' })
  }
  finally { busy.value = false }
}
async function loadAdmin() {
  const [items, summary, deleted] = await Promise.all([
    request<Survey[]>('/admin/surveys'), request<WorkspaceData>('/admin/workspace'),
    request<DeletedInstrument[]>('/admin/deleted-instruments'),
  ])
  surveys.value = items
  deletedInstruments.value = deleted
  workspace.value = summary
  projects.value = summary.projects
  administrator.value = summary.profile.role === 'admin'
  signedIn.value = true
  void working.listNew()
}
async function create(revisionHeaders?: Record<string, string>) {
  if (draft.value.experience.appearance && !paletteReadable(draft.value.experience.appearance)) {
    builderStep.value = 'questions'
    if (questionDesign.value) questionDesign.value.open = true
    throw new Error('Adjust the questionnaire colours to meet the 4.5:1 contrast requirement.')
  }
  const slug = draft.value.slug || (crypto.randomUUID().replaceAll('-', ''))
  const missingKey = draft.value.questions.findIndex(item => item.grading && !item.grading.answers.length)
  if (missingKey >= 0) {
    builderStep.value = 'questions'
    selectQuestion(missingKey)
    throw new Error('Choose a correct option for graded question ' + (missingKey + 1) + '.')
  }
  for (const item of draft.value.questions) {
    item.id ??= crypto.randomUUID().replaceAll('-', '')
    item.canvas_layout = 'compact'
  }
  const research = researchFields.some(([key]) => draft.value.research[key]?.trim()) ? draft.value.research : null
  const questions = draft.value.questions.map(q => {
    const materials = [...(q.materials ?? [])]
    for (const block of contentBlocks(q)) {
      if (block.kind !== 'file' || materials.some(item => item.id === block.material_id)) continue
      const file = pendingCanvasFiles.get(block.material_id)
      if (!file) throw new Error('A canvas file is unavailable. Re-add it before saving.')
      materials.push({ id: block.material_id, name: file.name, kind: previewFileKind(file.name) })
    }
    return {
      ...q, materials, variable: q.variable || null, source: q.source || null, time_limit_seconds: q.time_limit_seconds ?? null,
      minimum: Number.isFinite(q.minimum) ? q.minimum : null, maximum: Number.isFinite(q.maximum) ? q.maximum : null,
    }
  })
  const wasEditing = editing.value
  const saved = await request<{ slug: string; project_id?: number }>(
    editing.value ? '/admin/surveys/' + slug : '/admin/surveys', editing.value ? 'PUT' : 'POST', {
      ...draft.value, slug, research, questions,
      experience: { ...editorExperience.value, opens_at: draft.value.experience.opens_at || null, closes_at: draft.value.experience.closes_at || null },
    }, undefined, revisionHeaders,
  )
  draft.value.questions.forEach((item, index) => { item.materials = questions[index].materials })
  pendingCanvasFiles.clear()
  draft.value.slug = saved.slug
  if (saved.project_id) draft.value.project_id = saved.project_id
  editing.value = true
  draftBaseline.value = JSON.stringify(draft.value)
  message.value = wasEditing || draft.value.instrument_type !== 'quiz' ? 'Draft saved.' : 'Quiz draft created.'
  await loadAdmin()
}
async function openNewQuestionnaire(type: InstrumentType, slot = 'new-' + type + '-' + crypto.randomUUID().replaceAll('-', '')) {
  projectFilter.value = undefined
  const fresh: Draft = { instrument_type: type, slug: '', title: '', description: '', project_id: null,
    research: newResearch(), experience: defaults(), questions: [newQuestion()] }
  await openEditor(slot, fresh)
  await nextTick()
  document.getElementById(builderStep.value === 'details' ? 'questionnaire-title' : 'builder-step-title')?.focus()
}

function startQuestionnaire(type: InstrumentType = 'survey') {
  if (workspaceView.value !== 'builder') void run(() => openNewQuestionnaire(type))
}

async function signOut() {
  if (workspaceView.value === 'projects' && projectDirty.value && !window.confirm('Sign out and discard unsaved folder changes?')) return
  await working.flush()
  await request('/auth/logout', 'POST')
  try { localStorage.setItem(signOutKey, crypto.randomUUID()) } catch { /* Other tabs also check the server. */ }
  redirectToLogin('/login')
}
async function createProject() {
  const values = Object.fromEntries(Object.entries(projectDraft.value).filter(([, v]) => v !== ''))
  const id = editingProject.value ? activeProject.value?.id : undefined
  if (id) await request('/admin/projects/' + id, 'PUT', values)
  else await request('/admin/projects', 'POST', values)
  await loadAdmin()
  projectDraft.value = { sample_size: 1 }
  editingProject.value = false
  if (id) await openProject(id)
  message.value = id ? 'Research project updated.' : 'Research project created.'
}
async function preview(item: Survey, edit: boolean) {
  const instrument = await request<Survey>('/admin/surveys/' + item.slug)
  workspaceType.value = instrument.instrument_type ?? 'survey'
  if (edit && ['draft', 'ready'].includes(instrument.status)) {
    await openEditor('survey-' + item.slug, { ...instrument, instrument_type: workspaceType.value,
      research: { ...newResearch(), ...instrument.research }, experience: draftExperience(instrument.experience) })
    await nextTick()
    document.getElementById('builder-step-title')?.focus()
    return true
  }
  report.value = { survey: instrument, counts: instrument.questions.map(q => q.options.map(() => 0)), total: 0 }
  pilotAnswers.value = []
  pilotConsent.value = false
  previewOnly.value = true
  workspaceView.value = 'analysis'
  return false
}
async function copy(item: Survey, revision: boolean) {
  await request('/admin/surveys/' + item.slug + '/copy', 'POST', { slug: copyLinks.value[item.slug], revision })
  await loadAdmin()
  message.value = revision ? 'Revision draft created.' : 'Questionnaire copied.'
}
async function prepareNewPublication(item: Survey) {
  const slug = crypto.randomUUID().replaceAll('-', '')
  await request('/admin/surveys/' + item.slug + '/copy', 'POST', { slug, revision: !!item.has_published_version })
  await loadAdmin()
  const created = surveys.value.find(survey => survey.slug === slug)
  if (created && await preview(created, true)) openBuilderStep('collection')
  message.value = 'New draft created. Set collection dates, complete the publication requirements, then publish it.'
}
const deleteTarget = ref('')
const deleteReason = ref('')

function beginDelete(item: Survey) {
  scheduleTarget.value = ''
  revokeTarget.value = ''
  deleteTarget.value = item.slug
  deleteReason.value = ''
  void nextTick(() => document.getElementById('delete-reason-' + item.slug)?.focus())
}

async function moveToDeleted(item: Survey) {
  const reason = deleteReason.value.trim()
  if (!reason) return
  await request('/admin/surveys/' + item.slug + '/trash', 'POST', { reason })
  deleteTarget.value = ''
  if (report.value?.survey.slug === item.slug) report.value = undefined
  await loadAdmin()
  message.value = 'Moved to Deleted ' + plural.value + '.'
  await nextTick()
  document.getElementById('deleted-' + item.slug)?.focus()
}
const previewOnly = ref(false)
const scheduleTarget = ref('')
const schedule = ref<CollectionWindow>({ opens_at: null, closes_at: null })
const invalidSchedule = computed(() => !!(schedule.value.opens_at && schedule.value.closes_at && schedule.value.opens_at >= schedule.value.closes_at))

function editSchedule(item: Survey) {
  deleteTarget.value = ''
  revokeTarget.value = ''
  scheduleTarget.value = item.slug
  schedule.value = { opens_at: item.collection_window?.opens_at ?? null, closes_at: item.collection_window?.closes_at ?? null }
  void nextTick(() => document.getElementById('opens-' + item.slug)?.focus())
}

async function saveSchedule(item: Survey) {
  if (invalidSchedule.value) return
  await request('/admin/surveys/' + item.slug + '/schedule', 'PUT', {
    opens_at: schedule.value.opens_at || null, closes_at: schedule.value.closes_at || null,
  })
  scheduleTarget.value = ''
  await loadAdmin()
  message.value = 'Collection dates updated.'
}

function scheduleLabel(window?: { opens_at?: string | null; closes_at?: string | null }) {
  if (!window?.opens_at && !window?.closes_at) return ''
  return [
    window.opens_at ? 'Opens ' + window.opens_at.replace('T', ' ') + ' UTC' : 'No scheduled opening',
    window.closes_at ? 'Closes ' + window.closes_at.replace('T', ' ') + ' UTC' : 'No scheduled closing',
  ].join(' · ')
}

function listStatus(item: Survey) {
  if (item.recruitment_status === 'scheduled') return 'Published · Scheduled'
  if (item.status === 'open') return item.recruitment_status === 'closed' ? 'Published · Schedule ended' : 'Published · Collecting responses'
  if (item.status === 'paused') return 'Published · Paused'
  return statusLabel[item.status]
}

async function editDraftSchedule(item: Survey) {
  if (await preview(item, true)) openBuilderStep('collection')
}

async function deleteWorkingDraft(slot: string, title: string) {
  if (!window.confirm('Permanently delete the unpublished draft “' + (title.trim() || 'Untitled') + '”?')) return
  await working.discardNew(slot)
  await loadAdmin()
  message.value = 'Draft deleted.'
}

async function openRetention(item: Pick<Survey, 'slug'>) {
  await openEthics(item.slug)
  workspaceView.value = 'ethics'
}
const revokeTarget = ref('')
const revokeReason = ref('')

function beginRevocation(item: Survey) {
  deleteTarget.value = ''
  scheduleTarget.value = ''
  revokeTarget.value = item.slug
  revokeReason.value = ''
  void nextTick(() => document.getElementById('revoke-' + item.slug)?.focus())
}

async function revokePublication(item: Survey) {
  const reason = revokeReason.value.trim()
  if (!reason) return
  await request('/admin/surveys/' + item.slug, 'PATCH', { status: 'revoked', reason })
  revokeTarget.value = ''
  await loadAdmin()
  message.value = 'Publication revoked.'
}

async function setStatus(item: Survey, status: string) {
  const publishing = status === 'open' && ['draft', 'ready'].includes(item.status)
  if (status === 'closed' && !window.confirm('End collection for “' + item.title + '”? The public link will stop accepting responses.')) return
  await request('/admin/surveys/' + item.slug, 'PATCH', { status })
  await loadAdmin()
  message.value = publishing ? 'Published. The share link is available.' : status === 'closed' ? 'Collection ended.' : status === 'paused' ? 'Collection paused.' : status === 'archived' ? 'Archived.' : 'Status updated.'
  return true
}
function loadSampleQuestionnaire() {
  if (dirty.value && !window.confirm('Replace unsaved questionnaire content with this sample?')) return
  selectedQuestion.value = 0
  draft.value = {
    ...draft.value,
    title: 'Weekly Mood Survey',
    description: 'Think about how you felt overall during the past seven days, including today.',
    research: newResearch(),
    questions: [{
      title: 'How would you describe your overall mood over the past seven days?',
      options: ['Very negative', 'Somewhat negative', 'Neither negative nor positive', 'Somewhat positive', 'Very positive'],
      kind: 'single', scale: 'ordinal', variable: 'weekly_mood', required: true,
    }],
  }
}
function loadClassroomPreview() {
  const content = classroom
  survey.value = { ...content, slug: 'smart-classroom-tam', status: 'preview', description: '',
    project_id: null, research: null, consent_version: null }
}
async function submit() {
  if (classroomPreview) {
    done.value = true
    return
  }
  const items = survey.value?.questions ?? []
  const result = await request<{ saved: boolean; score?: QuizScore }>('/surveys/' + encodeURIComponent(slug!) + '/responses', 'POST', {
    ...identityPayload(participantPolicy.value, identified.value, identityDetails.value),
    consent: consent.value, consent_version: survey.value?.consent_version,
    answers: items.map((_, index) => visibleAnswer(items, answer.value, index)),
    timed_out: [...timedOutQuestions.value].filter(index => applicable(items[index], items, answer.value)),
    submission,
  })
  identityDetails.value = {}
  try { sessionStorage.removeItem('synsport:attempt:' + slug) } catch { /* Submission is already confirmed. */ }
  quizScore.value = result.score
  done.value = true
}
async function recordPaper(records: PaperRecord[]) {
  await request('/admin/surveys/' + encodeURIComponent(collectionSlug.value) + '/paper-responses', 'POST',
    { consent_version: collection.value.consent_version, records })
  paperSaved.value++
  await loadCollection(collectionSlug.value, 0)
  await loadAdmin()
  report.value = undefined
  message.value = `${records.length} paper response(s) saved.`
}

async function recordPilot() {
  const item = report.value?.survey
  if (!item || !pilotConsent.value) return
  await request('/admin/surveys/' + encodeURIComponent(item.slug) + '/pilot-responses', 'POST', {
    consent: true, consent_version: item.consent_version,
    answers: item.questions.map((_, i, items) => visibleAnswer(items, pilotAnswers.value, i)), submission: crypto.randomUUID(),
  })
  pilotAnswers.value = []
  pilotConsent.value = false
  message.value = 'Pilot response recorded separately.'
}

async function downloadArtifact(slug: string, artifact: string) {
  const response = await workspaceFetch('/api/admin/surveys/' + encodeURIComponent(slug) + '/' + artifact)
  if (!response.ok) throw new Error('Export failed.')
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = slug + '-' + (artifact === 'pilot-responses' ? 'pilot-responses.json' : artifact)
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
async function download(id: string, source?: string | null) {
  const query = source ? '?' + new URLSearchParams({ source }) : ''
  const response = await workspaceFetch('/api/admin/surveys/' + encodeURIComponent(id) + '/summary.csv' + query)
  if (!response.ok) throw new Error('Export failed.')
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = id + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
async function downloadProtocol(slug: string) {
  const record = await request('/admin/surveys/' + slug + '/protocol')
  const url = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = slug + '-study-record.json'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function moveQuestion(from: number, to: number) {
  if (from === to || to < 0 || to >= draft.value.questions.length) return
  const [item] = draft.value.questions.splice(from, 1)
  draft.value.questions.splice(to, 0, item)
  selectedQuestion.value = to
}

function openBuilderStep(step: BuilderStep) {
  builderStep.value = step
  void nextTick(() => document.getElementById('builder-step-title')?.focus())
}

function selectQuestion(index: number) {
  selectedQuestion.value = index
  void nextTick(() => document.getElementById('editor-question-' + index)?.focus())
}

function addBuilderQuestion() {
  draft.value.questions.push(newQuestion())
  selectQuestion(draft.value.questions.length - 1)
}

async function validateBuilder(wholeDraft: boolean) {
  const invalid = Array.from(builderForm.value?.elements ?? []).find(control =>
    (control instanceof HTMLInputElement || control instanceof HTMLSelectElement || control instanceof HTMLTextAreaElement)
      && !control.closest('#publication-protocol')
      && (wholeDraft || !!control.closest('[data-builder-module]')?.getClientRects().length)
      && !control.validity.valid,
  )
  if (!(invalid instanceof HTMLInputElement || invalid instanceof HTMLSelectElement || invalid instanceof HTMLTextAreaElement)) return true
  const module = invalid.closest<HTMLElement>('[data-builder-module]')
  const step = builderSteps.find(([key]) => key === module?.dataset.builderModule)?.[0]
  if (step) builderStep.value = step
  if (module?.dataset.questionIndex !== undefined) selectedQuestion.value = Number(module.dataset.questionIndex)
  let details = invalid.closest('details')
  while (details) {
    details.open = true
    details = details.parentElement?.closest('details') ?? null
  }
  invalid.dispatchEvent(new Event('reveal-canvas-block', { bubbles: true }))
  await nextTick()
  invalid.reportValidity()
  return false
}

async function nextBuilderStep() {
  if (!await validateBuilder(false)) return
  if (builderStep.value === 'questions' && selectedQuestion.value < draft.value.questions.length - 1) {
    selectQuestion(selectedQuestion.value + 1)
    return
  }
  const next = builderSteps[builderIndex.value + 1]
  if (next) openBuilderStep(next[0])
}

function previousBuilderStep() {
  if (builderStep.value === 'questions' && selectedQuestion.value > 0) {
    selectQuestion(selectedQuestion.value - 1)
    return
  }
  const previous = builderSteps[builderIndex.value - 1]
  if (previous) openBuilderStep(previous[0])
}

function locateBuilderIssue(failure: RequestError) {
  const issue = failure.issues.find(item => item.loc?.[0] === 'body')
  const path = issue?.loc.slice(1) ?? []
  const numbered = /^Question (\d+)/i.exec(failure.message)
  const questionIndex = path[0] === 'questions' && typeof path[1] === 'number' ? path[1]
    : numbered ? Number(numbered[1]) - 1 : undefined
  const step = questionIndex !== undefined || path[0] === 'questions' ? 'questions'
    : path[0] === 'research' ? 'consent'
    : path[0] === 'experience' && ['opens_at', 'closes_at'].includes(String(path[1])) ? 'collection'
    : path.length ? 'details' : undefined
  if (!step) return
  builderStep.value = step
  const question = questionIndex === undefined ? undefined : draft.value.questions[questionIndex]
  if (question && questionIndex !== undefined) selectedQuestion.value = questionIndex
  const label = builderSteps.find(([key]) => key === step)?.[1]
  if (issue) {
    const field = path.slice(question ? 2 : 0).map(part => typeof part === 'number' ? part + 1 : part.replaceAll('_', ' ')).join(' / ')
    error.value = [questionIndex !== undefined ? 'Question ' + (questionIndex + 1) : label, field, issue.msg].filter(Boolean).join(' · ')
  }
  const section = question ? document.getElementById('editor-question-' + questionIndex)
    : builderForm.value?.querySelector<HTMLElement>('[data-builder-module="' + step + '"]')
  const fieldPath = path.slice(question ? 2 : 0).join('.')
  const field = Array.from(section?.querySelectorAll<HTMLElement>('[data-error-field]') ?? [])
    .find(control => control.dataset.errorField === fieldPath)
  return { section, field }
}

async function saveBuilderDraft(publish = false) {
  if (workspaceView.value !== 'builder' || autosaveStatus.value === 'conflict') return
  await run(async () => {
    if (!await validateBuilder(true)) return
    let savedSlot: string | undefined
    let showPublicationIssues = false
    try {
      const revisionHeaders = await working.pause()
      const priorSlot = working.slot.value
      await create(revisionHeaders)
      savedSlot = 'survey-' + draft.value.slug
      if (priorSlot && newDraftType(priorSlot)) savedDraftSlots.set(priorSlot, savedSlot)
      await working.clear()
      if (publish) {
        const saved = surveys.value.find(item => item.slug === draft.value.slug)
        if (!saved) throw new Error('Draft saved. Reopen the questionnaire to continue publishing.')
        const editedProtocol = publication.value?.item.slug === saved.slug &&
          publication.value.issues.some(issue => issue.code === 'protocol') &&
          protocolBaseline.value !== JSON.stringify(protocolDraft.value)
        if (editedProtocol && !await commitPublicationProtocol(saved)) return
        if (await checkPublication(saved)) await completePublication(saved)
        else {
          message.value = 'Draft saved. Complete the publication requirements below.'
          showPublicationIssues = true
        }
      }
    } finally {
      if (savedSlot && workspaceView.value === 'builder') {
        const step = builderStep.value
        const question = selectedQuestion.value
        await working.open(savedSlot, draft.value, undefined, true)
        builderStep.value = step
        selectedQuestion.value = question
      }
      working.resume()
    }
    if (showPublicationIssues) await focusFirstPublicationIssue()
  })
}

async function importInstrument(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || editing.value || draft.value.instrument_type === 'quiz') return
  if (file.size > 1_000_000) throw new Error('Choose an instrument JSON file smaller than 1 MB.')
  const parsed = JSON.parse(await file.text())
  const source = parsed?.instrument ?? parsed
  const supplied = source?.questions
  let omittedFiles = false
  const scales = ['nominal', 'ordinal', 'interval', 'ratio']
  if (!Array.isArray(supplied) || supplied.length < 1 || supplied.length > 50 ||
      !supplied.every(item => item && typeof item.title === 'string' && item.title.trim() &&
        item.title.length <= 500 && Array.isArray(item.options) &&
        (!hasOptions(item) || item.options.length >= 2) && item.options.length <= 12 &&
        item.options.every((option: unknown) => typeof option === 'string' && option.trim() && option.length <= 500))) {
    throw new Error('The file must contain 1–50 supported questions with valid titles and options.')
  }
  if (dirty.value && !window.confirm('Replace the unsaved instrument with the imported questions?')) return
  draft.value.questions = supplied.map(item => ({
    title: item.title, options: item.options, variable: typeof item.variable === 'string' ? item.variable : '',
    source: typeof item.source === 'string' ? item.source : '', scale: scales.includes(item.scale) ? item.scale : 'nominal',
    kind: Object.hasOwn(itemKinds, item.kind ?? 'single') ? item.kind : 'single',
    required: item.required !== false,
    rows: Array.isArray(item.rows) && item.rows.every((row: unknown) => typeof row === 'string') ? item.rows.slice(0, 12) : undefined,
    show_if: typeof item.show_if?.variable === 'string' && Number.isInteger(item.show_if.option) ? item.show_if : null,
    time_limit_seconds: Number.isInteger(item.time_limit_seconds) && item.time_limit_seconds >= 1 && item.time_limit_seconds <= 3600
      ? item.time_limit_seconds : undefined,
    minimum: typeof item.minimum === 'number' ? item.minimum : null,
    maximum: typeof item.maximum === 'number' ? item.maximum : null,
    background: (() => {
      const background = item.background as QuestionBackground | undefined
      if (background?.kind === 'preset' && Object.hasOwn(backgroundPalettes, background.palette)) return background
      if (background?.kind === 'color' && /^#[a-fA-F0-9]{6}$/.test(background.color)) return background
      if (background?.kind === 'image') omittedFiles = true
      return undefined
    })(),
    content_blocks: Array.isArray(item.content_blocks) ? item.content_blocks.slice(0, 20).flatMap((block: ContentBlock) => {
      if (block?.kind === 'file') { omittedFiles = true; return [] }
      if ((block?.kind === 'text' || block?.kind === 'code') && typeof block.text === 'string' && block.text.length > 0) {
        const text = block.text.slice(0, 4000)
        const placement = validPlacement(block.placement)
        return [block.kind === 'text' ? { kind: 'text' as const, text, placement } : {
          kind: 'code' as const, text, placement, language: typeof block.language === 'string' ? block.language.slice(0, 32) : '',
        }]
      }
      if (block?.kind === 'link' && typeof block.url === 'string' && webLink(block.url) && block.url.length <= 2048) {
        return [{ kind: 'link' as const, url: block.url, placement: validPlacement(block.placement), label: typeof block.label === 'string' ? block.label.slice(0, 200) : '' }]
      }
      return []
    }) : undefined,
  }))
  if (typeof source.title === 'string') draft.value.title = source.title.slice(0, 500)
  if (typeof source.description === 'string') draft.value.description = source.description.slice(0, 500)
  selectedQuestion.value = 0
  message.value = omittedFiles || supplied.some(item => item.materials?.length)
    ? 'Questions imported. Re-add any file attachments and background images before publishing.'
    : 'Questions imported into the draft. Review the instrument before saving.'
}

async function openEthics(slug: string) {
  ethicsRecord.value = await request('/admin/surveys/' + encodeURIComponent(slug))
}

async function openAudit() {
  auditRows.value = await request(administrator.value ? '/admin/audit' : '/account/audit')
  auditLoaded.value = true
}

function navigate(view: WorkspaceView, instrumentType?: InstrumentType) {
  if (view === 'quizzes' || ['instruments', 'collection', 'analysis', 'exports', 'ethics', 'projects'].includes(view)) {
    const type = instrumentType ?? (view === 'quizzes' ? 'quiz' : 'survey')
    if (workspaceType.value !== type) {
      collectionSlug.value = ''
      report.value = undefined
    }
    workspaceType.value = type
  }
  projectFilter.value = undefined
  if (view === 'projects') {
    if (editingProject.value && projectDirty.value && !window.confirm('Discard unsaved project changes?')) return
    if (editingProject.value) projectDraft.value = { sample_size: 1 }
    editingProject.value = false
    activeProject.value = undefined
  }
  if (view === 'ethics') ethicsRecord.value = undefined
  if (view === 'audit') void run(openAudit)
  if (view === 'settings' && workspace.value) personalDraft.value = { ...workspace.value.profile.personal }
  workspaceView.value = view
}

async function openProject(id: number) {
  if (editingProject.value && activeProject.value?.id !== id && projectDirty.value &&
      !window.confirm('Discard unsaved project changes?')) return
  editingProject.value = false
  activeProject.value = await request('/admin/projects/' + id)
  projectFilter.value = undefined
  workspaceView.value = 'projects'
}

async function completeStudyProtocol(item: Survey) {
  if (!item.project_id) return
  await openProject(item.project_id)
  await editProject()
}

async function editProject() {
  if (!activeProject.value) return
  editingProject.value = true
  projectDraft.value = Object.fromEntries(Object.entries(activeProject.value.metadata)
    .filter((entry): entry is [string, string | number] => typeof entry[1] === 'string' || typeof entry[1] === 'number'))
  await nextTick()
  if (projectForm.value) projectForm.value.open = true
}

async function setProjectArchive() {
  const project = activeProject.value
  if (!project) return
  await request('/admin/projects/' + project.id + '/archive', 'PATCH', { archived: !project.archived_at })
  await loadAdmin()
  await openProject(project.id)
  message.value = project.archived_at ? 'Project restored.' : 'Project archived.'
}

async function loadVersions(slug: string) {
  versions.value = await request('/admin/surveys/' + encodeURIComponent(slug) + '/versions')
  versionTarget.value = slug
}

function openProjectView(view: WorkspaceView) {
  workspaceType.value = 'survey'
  projectFilter.value = activeProject.value?.id
  if (view === 'collection') collectionSlug.value = ''
  if (view === 'analysis') report.value = undefined
  if (view === 'ethics') ethicsRecord.value = undefined
  workspaceView.value = view
}

async function openInstrument(id: string) {
  const type = surveys.value.find(item => item.slug === id)?.instrument_type
  navigate(type === 'quiz' ? 'quizzes' : 'instruments')
  await nextTick()
  document.getElementById('instrument-' + id)?.focus()
}

async function showAttempts(item: Survey) {
  await loadCollection(item.slug, 0)
  workspaceType.value = 'quiz'
  workspaceView.value = 'collection'
}

async function openQuizExport(item: Survey) {
  navigate('exports', 'quiz')
  await nextTick()
  document.getElementById('exports-' + item.slug)?.focus()
}

async function showResults(slug: string, source = '') {
  const parameters = new URLSearchParams()
  if (source) parameters.set('source', source)
  if (showIntervals.value) parameters.set('intervals', 'true')
  report.value = await request<Report>('/admin/surveys/' + encodeURIComponent(slug) + '/results?' + parameters)
  workspaceType.value = report.value.survey.instrument_type ?? 'survey'
  previewOnly.value = false
  workspaceView.value = 'analysis'
}

async function loadCollection(slug: string, offset: number) {
  if (slug) {
    collection.value = await request('/admin/surveys/' + encodeURIComponent(slug) + '/participants?offset=' + offset)
  }
  collectionSlug.value = slug
  collectionOffset.value = offset
}

async function markDisposition(participant: string, action: 'exclude' | 'include', reason: string) {
  const path = '/admin/surveys/' + encodeURIComponent(collectionSlug.value) + '/participants/' + encodeURIComponent(participant) + '/disposition'
  await request(path, 'POST', { action, reason })
  await loadCollection(collectionSlug.value, collectionOffset.value)
  if (report.value?.survey.slug === collectionSlug.value) report.value = undefined
  message.value = 'Analysis decision recorded.'
}

function preventDiscard(event: BeforeUnloadEvent) {
  if (!redirectingToLogin && workspaceView.value === 'projects' && projectDirty.value) {
    event.preventDefault()
    event.returnValue = ''
  }
}
watch(() => workspaceView.value === 'projects' && projectDirty.value, changed => {
  if (changed) window.addEventListener('beforeunload', preventDiscard)
  else window.removeEventListener('beforeunload', preventDiscard)
})

function redirectToLogin(target = workspaceLogin()) {
  if (redirectingToLogin) return
  redirectingToLogin = true
  checkingSession.value = true
  clearWorkspace()
  location.replace(target)
}

let sessionTimer: number | undefined
let sessionCheck: Promise<void> | undefined
function checkWorkspaceSession(lockUi = false) {
  if (!signedIn.value || redirectingToLogin) return
  if (lockUi) checkingSession.value = true
  if (sessionCheck) return sessionCheck
  sessionCheck = (async () => {
    try {
      const response = await workspaceFetch('/api/auth/me', { cache: 'no-store', signal: AbortSignal.timeout(8000) })
      if (redirectingToLogin) return
      if (!response.ok) throw new Error('The session could not be verified.')
      const profile: { account_code: string; role: string } = await response.json()
      if (profile.account_code !== workspace.value?.profile.account_code || profile.role !== workspace.value?.profile.role) {
        checkingSession.value = true
        clearWorkspace()
        location.reload()
        return
      }
      sessionCheckFailed.value = false
    } catch {
      sessionCheckFailed.value = true
    } finally {
      if (!redirectingToLogin && signedIn.value) checkingSession.value = false
      sessionCheck = undefined
    }
  })()
  return sessionCheck
}
function sessionRequired() { redirectToLogin() }
function recheckVisibleSession() {
  if (document.visibilityState === 'visible') void checkWorkspaceSession()
}
function restoreWorkspace(event: PageTransitionEvent) {
  if (event.persisted) void checkWorkspaceSession(true)
}
function sessionSignedOut(event: StorageEvent) {
  if (event.key === signOutKey && event.newValue) redirectToLogin()
}
function retryWorkspace() {
  if (signedIn.value) void checkWorkspaceSession(true)
  else location.reload()
}

watch(() => {
  if (authPortal) return
  let title = 'Find your people. Play your game.'
  if (admin) {
    const view = workspaceView.value
    const section = workspaceGroups.filter(group => !group.type || group.type === workspaceType.value)
      .flatMap(group => group.items).find(([key]) => key === view)?.[1]
    title = view === 'builder' ? 'Questionnaire editor'
      : view === 'analysis' && report.value ? report.value.survey.title
      : section ?? 'Workspace'
  } else if (survey.value) title = survey.value.title
  else if (slug) title = quizPath ? 'Quiz' : 'Questionnaire'
  else if (studyId || studiesPage) title = publicStudy.value?.title ?? 'Research studies'
  else if (aboutPage) title = 'About us'
  else if (sportsInfoPage) title = ({ 'how-it-works': 'How it works', community: 'Community', contact: 'Contact us' } as const)[sportsInfoPage]
  else if (infoPage) title = ({ help: 'Help centre', guidelines: 'Community guidelines', privacy: 'Privacy policy', terms: 'Terms of service' } as const)[infoPage]
  else if (workflowPage) title = 'Workflow'
  else if (withdrawalPage) title = 'Withdraw a response'
  return title
}, title => { if (title) document.title = title === 'Find your people. Play your game.' ? 'SynSport — Find your people. Play your game.' : 'SynSport — ' + title }, { immediate: true })

onUnmounted(() => {
  if (!admin) {
    window.removeEventListener('pageshow', refreshPublicAfterReturn)
    document.removeEventListener('visibilitychange', refreshPublicAfterReturn)
    return
  }
  window.clearInterval(sessionTimer)
  window.removeEventListener(sessionRequiredEvent, sessionRequired)
  window.removeEventListener('focus', recheckVisibleSession)
  window.removeEventListener('pageshow', restoreWorkspace)
  window.removeEventListener('popstate', restoreWorkspacePosition)
  window.removeEventListener('storage', sessionSignedOut)
  document.removeEventListener('visibilitychange', recheckVisibleSession)
})

onMounted(() => {
  if (authPortal) return
  if (!admin) {
    void refreshPublicSession()
    window.addEventListener('pageshow', refreshPublicAfterReturn)
    document.addEventListener('visibilitychange', refreshPublicAfterReturn)
  }
  if (classroomPreview) { loadClassroomPreview(); return }
  if (admin) {
    window.addEventListener(sessionRequiredEvent, sessionRequired)
    window.addEventListener('focus', recheckVisibleSession)
    window.addEventListener('pageshow', restoreWorkspace)
    window.addEventListener('popstate', restoreWorkspacePosition)
    window.addEventListener('storage', sessionSignedOut)
    document.addEventListener('visibilitychange', recheckVisibleSession)
    sessionTimer = window.setInterval(recheckVisibleSession, 60000)
    void loadAdmin().then(async () => {
      const target = query.get('draft')
      if (target && (newDraftType(target) || target.startsWith('survey-'))) {
        await openDraftFromWorkspace(target, query.get('type') === 'quiz' ? 'quiz' : 'survey')
      } else if (query.get('view') === 'audit') {
        navigate('audit')
      } else if (query.has('instrument')) {
        const item = surveys.value.find(survey => survey.slug === query.get('instrument'))
        if (item && query.get('preview') === '1') await preview(item, false)
        else if (item && query.get('view') === 'collection') { navigate('collection', item.instrument_type); await loadCollection(item.slug, 0) }
        else if (query.get('view') === 'analysis' && (item?.has_published_version ||
          deletedInstruments.value.some(row => row.slug === query.get('instrument')))) await showResults(query.get('instrument')!)
        else if (item) await openInstrument(item.slug)
      } else if (query.has('project')) {
        const id = Number(query.get('project'))
        if (projects.value.some(project => project.id === id)) await openProject(id)
      } else {
        const view = query.get('view')
        if (view && ['instruments', 'quizzes', 'settings', 'collection', 'analysis', 'exports', 'ethics', 'projects'].includes(view)) {
          navigate(view as WorkspaceView, query.get('type') === 'quiz' ? 'quiz' : undefined)
        }
      }
      if (workspaceView.value === 'builder') {
        const step = builderSteps.find(([key]) => key === query.get('step'))?.[0]
        const question = Number(query.get('question'))
        if (step) builderStep.value = step
        if (Number.isInteger(question) && question >= 1 && question <= draft.value.questions.length) selectedQuestion.value = question - 1
      }
      await nextTick()
      workspaceHistoryReady = true
      recordWorkspacePosition(true)
    }).catch(e => {
      if (!redirectingToLogin) error.value = e instanceof Error ? e.message : 'Unable to check your session.'
    }).finally(() => { if (!redirectingToLogin) checkingSession.value = false })
    return
  }
  if (workflowPage || aboutPage || withdrawalPage || infoPage || sportsInfoPage) return
  void run(async () => {
    if (slug) {
      const id = new Uint8Array(16)
      crypto.getRandomValues(id)
      submission = Array.from(id, n => n.toString(16).padStart(2, '0')).join('')
      try {
        const slot = 'synsport:attempt:' + slug
        const previous = sessionStorage.getItem(slot)
        if (previous && /^[a-f0-9]{32}$/.test(previous)) submission = previous
        sessionStorage.setItem(slot, submission)
      } catch { /* A session can still run without browser storage. */ }
      const item = await request<Survey>('/surveys/' + encodeURIComponent(slug))
      if ((item.instrument_type === 'quiz') !== !!quizPath) {
        location.replace(instrumentLink(slug, item.instrument_type))
        return
      }
      survey.value = item
    } else if (studyId) {
      const detail = await request<PublicStudyDetail>('/studies/' + studyId)
      publicStudy.value = detail
    } else publicStudies.value = await request('/studies')
  })
})
watch([stage, done], async () => {
  await nextTick()
  const heading = document.querySelector<HTMLElement>('#participant-stage h1, #participant-stage legend')
  if (question.value?.canvas_layout === 'compact' && stage.value >= 0 && !done.value) {
    const panel = document.querySelector<HTMLElement>('#participant-stage .experience-card')
    panel?.focus()
  } else heading?.focus()
})
</script>

<template>
  <AuthPortal v-if="authPortal" />
  <div v-else :class="admin ? 'contents' : 'flex min-h-dvh flex-col'">
  <a class="skip-content" href="#main-content"> Skip to content </a>
  <SiteHeader v-if="!admin" :session="publicSession" />
  <main id="main-content" tabindex="-1" :class="admin ? 'min-w-0' : slug || classroomPreview ? 'site-container max-w-3xl flex-1 py-8' : 'public-home flex-1'">
    <p v-if="error && (!admin || !signedIn) && (admin || slug || classroomPreview)" id="operation-error" role="alert" tabindex="-1" class="notice notice-error">{{ error }}</p>
    <p v-if="message && !admin" role="status" class="notice notice-success">{{ message }}</p>

    <template v-if="admin">
      <p v-if="checkingSession" class="site-container py-8" role="status">Checking your session…</p>
      <section v-else-if="!workspace || !signedIn || sessionCheckFailed" class="site-container py-8">
        <p role="status">Unable to verify your session. Check your connection and try again.</p>
        <button class="secondary mt-3" type="button" @click="retryWorkspace">Retry</button>
      </section>
      <WorkspaceShell v-else :data="workspace" :view="workspaceView" :type="workspaceType" :busy="busy"
        @navigate="navigate" @find-instrument="openInstrument" @sign-out="run(signOut)">
        <p v-if="error" id="operation-error" role="alert" tabindex="-1" class="notice notice-error">{{ error }}</p>
        <p v-if="message" role="status" class="notice notice-success">{{ message }}</p>
        <p v-if="busy" role="status" class="mb-3 text-sm text-muted">Working…</p>
        <p v-if="projectFilter" class="mb-4 text-sm text-muted">
          Project: {{ activeProject?.title }} <button class="text-link ms-2" @click="projectFilter = undefined">Show all projects</button>
        </p>
        <WorkspaceCollection v-if="workspaceView === 'collection'" :instruments="scopedInstruments" :type="workspaceType"
          :selected="collectionSlug" :records="collection.records" :questions="collection.questions" :participation="collection.participation" :offset="collectionOffset" :more="collection.has_more"
          :busy="busy" :paper-saved="paperSaved" @paper="records => run(() => recordPaper(records))" @select="(slug, offset) => run(() => loadCollection(slug, offset))"
          @disposition="(participant, action, reason) => run(() => markDisposition(participant, action, reason))" />
        <section v-if="workspaceView === 'exports'">
          <h1 class="text-3xl font-semibold">{{ workspaceType === 'quiz' ? 'Quiz exports' : 'Exports' }}</h1>
          <p class="mt-2 text-muted">{{ workspaceType === 'quiz' ? 'Download included scores, question summaries and attempt records.' : 'Download an analysis summary or the research record with its raw data, codebook and checksum.' }}</p>
          <p v-if="!scopedInstruments.length" class="directory-state mt-5">There are no instruments to export.</p>
          <ul v-else class="mt-5 divide-y divide-rule border-y border-rule">
            <li v-for="item in scopedInstruments" :key="item.slug" :id="'exports-' + item.slug" tabindex="-1" class="flex flex-wrap items-center justify-between gap-3 py-4">
              <div><h2 class="font-semibold">{{ item.title }}</h2><p class="text-sm text-muted">{{ item.responses }} collected</p></div>
              <ExportActions :busy="busy" :quiz="workspaceType === 'quiz'" @summary="run(() => download(item.slug))" @protocol="run(() => downloadProtocol(item.slug))" @artifact="file => run(() => downloadArtifact(item.slug, file))" :extended="true" />
            </li>
          </ul>
        </section>
        <section v-if="workspaceView === 'ethics'">
          <h1 class="text-3xl font-semibold">Ethics &amp; consent</h1>
          <p class="mt-2 text-muted">Inspect a version’s participant information, consent digest and ethics record.</p>
          <p v-if="!scopedSurveys.length" class="directory-state mt-5">There are no instrument records to review.</p>
          <ul v-else class="mt-5 divide-y divide-rule border-y border-rule">
            <li v-for="item in scopedSurveys" :key="item.slug" class="flex flex-wrap items-center justify-between gap-3 py-3">
              <span>{{ item.title }} · {{ statusLabel[item.status] }}</span>
              <button class="secondary" :disabled="busy" @click="run(() => openEthics(item.slug))">Review record</button>
            </li>
          </ul>
        </section>
        <section v-if="workspaceView === 'ethics' && ethicsRecord" class="panel mt-5">
          <h2 class="text-xl font-semibold">{{ ethicsRecord.title }}</h2>
          <VersionRecord :slug="ethicsRecord.slug" :status="ethicsRecord.status" :parent="ethicsRecord.parent_slug"
            :digest="ethicsRecord.consent_version" />
          <dl v-if="ethicsRecord.research" class="definition-list">
            <div><dt>Ethics review status</dt><dd>{{ ethicsLabels[ethicsRecord.research.ethics_status] }}</dd></div>
            <div v-for="[key, label] in researchFields" :key="key"><dt>{{ label }}</dt><dd class="whitespace-pre-line">{{ ethicsRecord.research[key] }}</dd></div>
          </dl>
          <p v-else class="text-muted">This instrument has no participant information record.</p>
          <RetentionPanel v-if="ethicsRecord.research" :key="ethicsRecord.slug" :slug="ethicsRecord.slug" :archived="ethicsRecord.status === 'archived'" />
        </section>
        <section v-if="workspaceView === 'settings'">
          <h1 class="text-3xl font-semibold">Account settings</h1>
          <form class="panel my-5 grid max-w-2xl gap-4" @submit.prevent="run(savePersonalProfile)">
            <h2 class="text-xl font-semibold">Personal information</h2>
            <p class="text-sm text-muted">These details stay in your account settings and are separate from public study information.</p>
            <label>Display name <input v-model="personalDraft.display_name" class="field" autocomplete="name" maxlength="120"></label>
            <label>Institution or affiliation <input v-model="personalDraft.affiliation" class="field" autocomplete="organization" maxlength="200"></label>
            <label>Research bio <textarea v-model="personalDraft.bio" class="field" rows="4" maxlength="1000"></textarea></label>
            <button class="primary justify-self-start" :disabled="busy">Save personal information</button>
          </form>
          <h2 class="text-xl font-semibold">Sign-in and permissions</h2>
          <dl class="definition-list my-4 max-w-2xl">
            <div><dt>Account</dt><dd>{{ workspace.profile.email ?? workspace.profile.username }}</dd></div>
            <div><dt>Account ID</dt><dd>{{ workspace.profile.account_code }}</dd></div>
            <div><dt>Role</dt><dd class="capitalize">{{ workspace.profile.role }}</dd></div>
            <div v-if="workspace.profile.deployment_managed"><dt>Sign-in credentials</dt><dd>Managed by deployment configuration</dd></div>
          </dl>
        </section>
        <section v-if="workspaceView === 'audit'" class="panel">
          <h1 class="mb-2 text-3xl font-semibold">Audit records</h1>
          <p class="mb-4 text-muted">{{ administrator ? 'Platform audit log' : 'Actions recorded for your account' }} · Latest 100 events</p>
          <button class="secondary" :disabled="busy" @click="run(openAudit)">Refresh audit records</button>
          <div v-if="auditRows.length" class="mt-3 overflow-x-auto">
            <table class="data-table"><caption class="sr-only">Research audit events</caption>
              <thead><tr><th scope="col">Time (UTC)</th><th scope="col">Event</th><th scope="col">Account</th><th scope="col">Target</th></tr></thead>
              <tbody><tr v-for="row in auditRows" :key="row.id" class="border-b"><td>{{ row.created }}</td><td class="first-letter:uppercase">{{ row.event.replaceAll('_', ' ') }}</td><td>{{ row.actor ?? '—' }}</td><td>{{ row.target }}</td></tr></tbody>
            </table>
          </div>
          <p v-else-if="auditLoaded" class="directory-state mt-4">No audit events are available.</p>
        </section>
        <section v-show="workspaceView === 'projects'" class="panel">
          <h2 class="text-xl font-semibold">Questionnaire folders</h2>
          <template v-if="activeProject">
            <button class="text-link min-h-11" @click="navigate('projects')">All projects</button>
            <h3 class="text-xl font-semibold">{{ activeProject.title }}</h3>
            <p v-if="activeProject.archived_at" class="text-muted">Archived project</p>
            <div class="mt-3 flex flex-wrap gap-2">
              <button v-if="!activeProject.archived_at && !editingProject" class="secondary" :disabled="busy" @click="editProject">Edit project</button>
              <button v-if="!editingProject" class="secondary" :disabled="busy" @click="run(setProjectArchive)">{{ activeProject.archived_at ? 'Restore project' : 'Archive project' }}</button>
            </div>
            <div class="my-4 flex flex-wrap gap-2">
              <button v-for="view in (['instruments', 'collection', 'analysis', 'ethics', 'exports'] as const)" :key="view"
                class="secondary capitalize" @click="openProjectView(view)">{{ view === 'collection' ? 'Data collection' : view === 'ethics' ? 'Ethics & consent' : view }}</button>
            </div>
            <dl class="definition-list">
              <template v-for="[key, label] in projectFields" :key="key">
                <div v-if="key !== 'title' && activeProject.metadata[key]"><dt>{{ label }}</dt><dd class="whitespace-pre-line">{{ activeProject.metadata[key] }}</dd></div>
              </template>
              <div><dt>Target sample size</dt><dd>{{ activeProject.metadata.sample_size ?? 'Unspecified' }}</dd></div>
            </dl>
          </template>
          <ul v-else-if="projects.some(project => !project.standalone)" class="directory-list my-4">
            <li v-for="project in projects.filter(item => !item.standalone)" :key="project.id"><button class="text-link" :disabled="busy" @click="run(() => openProject(project.id))">{{ project.title }}</button></li>
          </ul>
          <p v-else class="directory-state mt-4">Use folders to group related questionnaires.</p>
        <details v-if="!activeProject || editingProject" ref="projectForm" class="mt-4 border-t border-rule pt-4">
          <summary class="font-semibold">{{ editingProject ? "Edit folder" : "Create folder" }}</summary>
          <form class="mt-4 grid gap-3" @submit.prevent="run(createProject)">
            <label v-for="[key, label] in projectFields" :key="key">{{ label }}
              <textarea v-model="projectDraft[key]" class="field" :required="!optionalProjectKeys.includes(key)" :maxlength="key === 'discipline' ? 80 : key === 'title' ? 500 : 4000"></textarea>
            </label>
            <label>Target sample size <input v-model.number="projectDraft.sample_size" class="field" type="number" min="1" required></label>
            <button class="primary" :disabled="busy">{{ editingProject ? "Save project" : "Create project" }}</button>
          </form>
        </details>
        </section>
        <section v-show="workspaceView === 'instruments' || workspaceView === 'quizzes'" aria-labelledby="instrument-list">
          <div class="mb-5 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 id="instrument-list" class="text-3xl font-semibold">My {{ plural }}</h1>
              <p class="mt-2 text-muted">{{ listedInstrumentCount }} {{ listedInstrumentCount === 1 ? noun : plural }}</p>
            </div>
            <button class="primary" type="button" :disabled="busy" @click="startQuestionnaire(workspaceType)">New {{ noun }}</button>
          </div>
          <p v-if="!listedInstrumentCount" class="directory-state mt-6">No {{ plural }} in this view. Use the New {{ noun }} button to start one.</p>
          <article v-for="item in listedDrafts" :key="item.slot" class="mb-3 rounded-control border border-rule bg-white p-4 sm:p-5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h2 class="text-lg font-semibold" dir="auto">{{ item.title?.trim() || (workspaceType === 'quiz' ? 'Untitled quiz' : 'Untitled questionnaire') }}</h2>
              <span class="rounded-control border border-rule bg-surface px-2 py-1 text-sm font-semibold">{{ statusLabel.draft }}</span>
            </div>
            <p v-if="scheduleLabel(item.collection_window)" class="mt-2 text-sm text-muted">{{ scheduleLabel(item.collection_window) }}</p>
            <details class="mt-4">
              <summary class="secondary w-fit">Manage</summary>
              <div class="mt-2 flex flex-wrap gap-2 rounded-control border border-rule bg-surface p-3">
              <button type="button" class="secondary" :disabled="busy" @click="run(() => openNewQuestionnaire(workspaceType, item.slot))">Continue editing</button>
              <button type="button" class="secondary" :disabled="busy" @click="run(async () => { await openNewQuestionnaire(workspaceType, item.slot); openBuilderStep('collection') })">Edit collection dates</button>
              <button type="button" class="secondary text-red-800" :disabled="busy" @click="run(() => deleteWorkingDraft(item.slot, item.title))">Delete draft</button>
              </div>
            </details>
          </article>
        <article v-for="item in listedSurveys" :id="'instrument-' + item.slug" :key="item.slug" tabindex="-1"
          class="mb-3 rounded-control border border-rule bg-white p-4 sm:p-5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-lg font-semibold" dir="auto">{{ item.title }}</h2>
            <span class="rounded-control border px-2 py-1 text-sm font-semibold"
              :class="item.status === 'revoked' ? 'border-red-200 bg-red-50 text-red-900' : item.status === 'open' && item.recruitment_status === 'open' ? 'border-green-200 bg-green-50 text-green-900' : 'border-rule bg-surface'">{{ listStatus(item) }}</span>
          </div>
          <p class="mt-2 text-sm text-muted">{{ item.responses ?? 0 }} {{ item.instrument_type === 'quiz' ? 'attempts' : 'responses' }}</p>
          <p v-if="scheduleLabel(item.collection_window)" class="mt-2 text-sm text-muted">{{ scheduleLabel(item.collection_window) }}</p>
          <div class="mt-4 flex flex-wrap gap-2">
            <details v-if="['draft', 'ready'].includes(item.status)" class="w-full rounded-control border border-rule bg-surface px-3 py-2 text-sm">
              <summary class="font-semibold">Before publishing</summary>
              <p class="my-2 text-muted">Save your draft, complete the study protocol and participant information, and record the ethics basis. Set collection dates only if needed.</p>
              <div class="flex flex-wrap gap-3">
                <button type="button" class="text-link" :disabled="busy" @click="run(async () => { if (await preview(item, true)) openBuilderStep('consent') })">Edit participant information and consent</button>
                <button type="button" class="text-link" :disabled="busy" @click="run(() => preview(item, false))">Preview the questionnaire</button>
              </div>
            </details>
            <details class="w-full">
              <summary class="primary w-fit" :aria-label="'Manage ' + item.title">Manage</summary>
              <div class="mt-2 rounded-control border border-rule bg-surface p-3">
                <p v-if="['archived', 'closed', 'revoked'].includes(item.status)" class="mb-3 text-sm text-muted">
                  This version is offline. Prepare a new publication to collect responses again.
                </p>
                <div class="flex flex-wrap gap-2">
                  <template v-if="['draft', 'ready'].includes(item.status)">
                    <button type="button" class="secondary" :disabled="busy" @click="run(() => preview(item, true))">Edit draft</button>
                    <button v-if="item.project_id" type="button" class="secondary" :disabled="busy" @click="run(() => completeStudyProtocol(item))">Edit study protocol</button>
                    <button type="button" class="secondary" :disabled="busy" @click="run(() => editDraftSchedule(item))">Edit collection dates</button>
                  </template>
                  <template v-if="['open','paused'].includes(item.status)">
                    <button type="button" class="secondary" :disabled="busy" @click="editSchedule(item)">Change opening and closing times</button>
                    <button type="button" class="secondary text-red-800" :disabled="busy" @click="beginRevocation(item)">Unpublish</button>
                  </template>
                  <button v-for="[status, label] in transitions[item.status]" :key="status" type="button"
                    :class="label === 'Publish' ? 'primary' : 'secondary'" :disabled="busy"
                    @click="run(() => label === 'Publish' ? startPublication(item) : setStatus(item, status))">{{ label }}</button>
                  <button v-if="item.project_id && ['archived', 'closed', 'revoked'].includes(item.status)" type="button" class="secondary"
                    :disabled="busy" @click="run(() => prepareNewPublication(item))">Prepare new publication</button>
                  <button v-if="item.status === 'archived' && item.has_published_version" type="button" class="secondary"
                    :disabled="busy" @click="run(() => openRetention(item))">Retention and deletion</button>
                  <button type="button" class="secondary text-red-800" :disabled="busy" @click="beginDelete(item)">Delete {{ noun }}</button>
                </div>
              </div>
            </details>
            <a v-if="item.recruitment_status === 'open'" class="secondary" :href="instrumentLink(item.slug, item.instrument_type)">Public link</a>
            <button v-if="workspaceType === 'quiz'" class="secondary" :disabled="busy" @click="run(() => showAttempts(item))">View attempts</button>
            <button class="secondary" :disabled="busy" @click="run(() => showResults(item.slug))">{{ workspaceType === 'quiz' ? 'Analysis' : 'Results' }}</button>
            <button v-if="workspaceType === 'quiz'" class="secondary" :disabled="busy" @click="openQuizExport(item)">Exports</button>
            <button class="secondary" :disabled="busy" @click="run(() => preview(item, false))">Preview</button>
          </div>
          <form v-if="deleteTarget === item.slug" class="mt-4 grid max-w-xl gap-3 border border-rule p-4"
            @submit.prevent="run(() => moveToDeleted(item))">
            <h3 class="font-semibold">Move to Deleted {{ plural }}</h3>
            <p class="text-sm text-muted">The {{ noun }} will leave your main list. Its public link will stop accepting responses. Saved research data stays available to authorized users.</p>
            <label>Reason for deletion
              <textarea :id="'delete-reason-' + item.slug" v-model="deleteReason" class="field" required maxlength="4000"></textarea>
            </label>
            <div class="flex flex-wrap gap-2">
              <button type="submit" class="secondary text-red-800" :disabled="busy || !deleteReason.trim()">Move to Deleted</button>
              <button type="button" class="secondary" :disabled="busy" @click="deleteTarget = ''">Cancel</button>
            </div>
          </form>
          <form v-if="scheduleTarget === item.slug && ['open','paused'].includes(item.status)"
            class="mt-4 grid max-w-xl gap-3 border border-rule p-4" @submit.prevent="run(() => saveSchedule(item))">
            <h3 class="font-semibold">Collection dates</h3>
            <p class="text-sm text-muted">Enter UTC times. Leave a date empty to remove that limit.</p>
            <div class="grid gap-3 sm:grid-cols-2">
              <label>Opens (UTC)<input :id="'opens-' + item.slug" v-model="schedule.opens_at" type="datetime-local" class="field"></label>
              <label>Closes (UTC)<input v-model="schedule.closes_at" type="datetime-local" class="field"></label>
            </div>
            <p v-if="invalidSchedule" class="text-sm text-red-800" role="alert">The closing time must be after the opening time.</p>
            <div class="flex flex-wrap gap-2">
              <button type="submit" class="primary" :disabled="busy || invalidSchedule">Save collection dates</button>
              <button type="button" class="secondary" :disabled="busy" @click="scheduleTarget = ''">Cancel</button>
            </div>
          </form>
          <form v-if="revokeTarget === item.slug && ['open','paused'].includes(item.status)"
            class="mt-4 grid max-w-xl gap-3 border border-rule p-4" @submit.prevent="run(() => revokePublication(item))">
            <h3 class="font-semibold">Unpublish</h3>
            <p class="text-sm text-muted">This withdraws the public link immediately. Collected responses stay available to authorised researchers. Publish a new revision to recruit again.</p>
            <label>Reason for revocation
              <textarea :id="'revoke-' + item.slug" v-model="revokeReason" class="field" required maxlength="4000"></textarea>
            </label>
            <div class="flex flex-wrap gap-2">
              <button type="submit" class="secondary text-red-800" :disabled="busy || !revokeReason.trim()">Confirm unpublish</button>
              <button type="button" class="secondary" :disabled="busy" @click="revokeTarget = ''">Cancel</button>
            </div>
          </form>
          <RecruitmentPanel v-if="item.recruitment_mode === 'invitation' && !['closed','revoked','archived'].includes(item.status)" :slug="item.slug" />
          <StudyShare v-if="['open','scheduled'].includes(item.recruitment_status ?? '')" :slug="item.slug" :type="item.instrument_type" />
          <button type="button" class="text-link my-2" :disabled="busy" @click="run(() => loadVersions(item.slug))">Version history</button>
          <ul v-if="versionTarget === item.slug" class="mb-4 divide-y divide-rule border border-rule px-4">
            <li v-for="version in versions" :key="version.slug" class="py-2">
              <span class="font-medium">{{ version.slug }}</span> · {{ statusLabel[version.status] }}
              <p v-if="version.published" class="text-sm text-muted">{{ version.published }} UTC · <code class="break-all">{{ version.checksum }}</code></p>
            </li>
          </ul>
          <details v-if="item.project_id" class="mt-2">
            <summary class="cursor-pointer text-sm font-medium text-muted">Version and copy options</summary>
            <RevisionActions v-model="copyLinks[item.slug]" :busy="busy" @copy="revision => run(() => copy(item, revision))" />
          </details>
        </article>
          <section v-if="listedDeleted.length" class="mt-6 rounded-control border border-rule bg-white p-4" aria-labelledby="deleted-instruments">
            <h2 id="deleted-instruments" class="mb-2 text-lg font-semibold">Deleted {{ plural }} ({{ listedDeleted.length }})</h2>
            <ul class="divide-y divide-rule">
              <li v-for="item in listedDeleted" :key="item.id" :id="item.slug ? 'deleted-' + item.slug : undefined" tabindex="-1"
                class="flex flex-wrap items-center justify-between gap-2 py-3">
                <div><p class="font-semibold">{{ item.title?.trim() || (workspaceType === 'quiz' ? 'Untitled quiz' : 'Untitled questionnaire') }}</p>
                  <p class="text-sm text-muted">{{ item.deleted_at }} UTC</p></div>
                <div class="flex flex-wrap gap-2">
                  <button v-if="item.slug" type="button" class="secondary text-sm" :disabled="busy" @click="run(() => showResults(item.slug!))">Results</button>
                  <button v-if="item.slug && item.retention_available" type="button" class="secondary text-sm" :disabled="busy"
                    @click="run(() => openRetention({ slug: item.slug! }))">Retention and deletion</button>
                </div>
              </li>
            </ul>
          </section>
        </section>
        <section v-if="workspaceView === 'analysis'">
          <h1 class="text-3xl font-semibold">{{ workspaceType === 'quiz' ? 'Quiz analysis' : 'Analysis and instrument review' }}</h1>
          <label v-if="scopedInstruments.length" class="my-4 block max-w-lg">Response distribution
            <select :value="previewOnly ? '' : report?.survey.slug ?? ''" :disabled="busy" class="field"
              @change="run(() => showResults(($event.target as HTMLSelectElement).value))">
              <option value="" disabled>Select an instrument</option>
              <option v-for="item in scopedInstruments" :key="item.slug" :value="item.slug">{{ item.title }}</option>
            </select>
          </label>
          <p v-if="!scopedInstruments.length" class="directory-state mt-4">There are no response distributions to review.</p>
        </section>
        <section v-if="report && workspaceView === 'analysis'" class="panel">
          <h2 class="text-2xl font-semibold">{{ report.survey.title }}</h2>
          <p class="muted my-3">{{ previewOnly ? report.survey.description : report.total + (workspaceType === 'quiz' ? ' attempts' : ' responses') }}</p>
          <section v-if="!previewOnly && report.quiz_scores" class="mb-5 border border-rule p-4" aria-labelledby="score-summary">
            <h3 id="score-summary" class="font-semibold">Score distribution</h3>
            <p v-if="!report.quiz_scores.attempts" class="mt-2 text-muted">No included attempts for this selection.</p>
            <template v-else>
              <dl class="my-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div><dt class="text-sm text-muted">Included attempts</dt><dd>{{ report.quiz_scores.attempts }}</dd></div>
                <div><dt class="text-sm text-muted">Possible points</dt><dd>{{ report.quiz_scores.possible }}</dd></div>
                <div><dt class="text-sm text-muted">Mean score</dt><dd>{{ report.quiz_scores.mean?.toFixed(2) }}</dd></div>
                <div><dt class="text-sm text-muted">Median score</dt><dd>{{ report.quiz_scores.median }}</dd></div>
              </dl>
              <table class="w-full text-start text-sm">
                <thead class="border-y border-rule"><tr><th scope="col" class="py-2 text-start">Points earned</th><th scope="col" class="text-end">Attempts</th></tr></thead>
                <tbody><tr v-for="row in report.quiz_scores.distribution" :key="row.earned" class="border-b border-rule">
                  <th scope="row" class="py-2 text-start font-normal">{{ row.earned }}</th><td class="text-end">{{ row.count }}</td>
                </tr></tbody>
              </table>
            </template>
          </section>
          <p v-if="!previewOnly && report.collection_metrics" class="my-2 text-sm text-muted">
            Online collection: {{ report.collection_metrics.consented_starts }} consented starts · {{ report.collection_metrics.submitted }} submitted
            · {{ report.collection_metrics.completion_rate === null ? 'Completion rate unavailable' : report.collection_metrics.completion_rate + '% completion' }}
          </p>
          <label v-if="!previewOnly" class="my-4 block max-w-sm">Response source
            <select class="field" :value="report.source_filter ?? ''" :disabled="busy"
              @change="run(() => showResults(report!.survey.slug, ($event.target as HTMLSelectElement).value))">
              <option value="">All sources</option><option value="online">Online</option><option value="paper">Paper</option><option value="legacy">Legacy</option>
            </select>
          </label>
          <dl v-if="previewOnly && report.survey.research" class="mb-4 space-y-2"><div v-for="[key, label] in researchFields" :key="key"><dt class="font-semibold">{{ label }}</dt><dd>{{ report.survey.research[key] }}</dd></div></dl>
          <VersionRecord :slug="report.survey.slug" :status="report.survey.status"
            :parent="report.survey.parent_slug" :digest="report.survey.consent_version" />
          <label v-if="!previewOnly" class="my-2 flex items-start gap-2">
            <input v-model="showIntervals" type="checkbox" :disabled="busy"
              @change="run(() => showResults(report!.survey.slug, report!.source_filter ?? ''))">
            Show 95% Wilson intervals for option proportions
          </label>
          <p v-if="!previewOnly && showIntervals" class="text-sm text-muted">These intervals assume independent responses. They do not account for clustered samples, weighting or recruitment bias.</p>
          <button v-if="!previewOnly" type="button" class="secondary my-2" :disabled="busy"
            @click="run(() => download(report!.survey.slug, report!.source_filter))">Export this summary CSV</button>
          <ReliabilityPanel v-if="!previewOnly" :key="'reliability-' + report.survey.slug + report.source_filter"
            :slug="report.survey.slug" :questions="report.survey.questions" :source="report.source_filter" />
          <CrossTabulation v-if="!previewOnly" :key="report.survey.slug + report.source_filter"
            :slug="report.survey.slug" :questions="report.survey.questions" :source="report.source_filter" />
          <details v-if="previewOnly && report.survey.consent_version && ['draft', 'ready'].includes(report.survey.status)" class="my-4 border border-rule p-4">
            <summary class="font-semibold">Record a pilot response</summary>
            <p class="my-2 text-muted">Pilot responses stay separate from formal results. Record consent under your pilot protocol before entering a response.</p>
            <p v-if="report.survey.questions.some(item => item.time_limit_seconds)" class="mb-3 text-sm text-muted">This pilot entry form has no countdown. Use the question editor preview to test time limits.</p>
            <form class="questionnaire-style grid gap-3" :style="appearanceStyle(report.survey.experience ?? defaults())"
              @submit.prevent="run(recordPilot)">
              <template v-for="(item, index) in report.survey.questions" :key="index">
                <QuestionView v-if="applicable(item, report.survey.questions, pilotAnswers)" v-model="pilotAnswers[index]"
                  :question="item" :base="'/api/admin/projects/' + report.survey.project_id + '/materials/'" />
              </template>
              <label class="flex gap-2"><input v-model="pilotConsent" type="checkbox"> Pilot consent was documented.</label>
              <button class="primary justify-self-start" :disabled="busy || !pilotConsent || !allComplete(report.survey.questions, pilotAnswers)">Save pilot response</button>
            </form>
          </details>
          <div v-for="(q, i) in report.survey.questions" :key="i" class="mt-6">
            <QuestionMaterials v-if="previewOnly && q.canvas_layout === 'compact'" :question="q" :base="'/api/admin/projects/' + report.survey.project_id + '/materials/'" />
            <h3 class="font-semibold">{{ q.title }}</h3>
            <QuestionMaterials v-if="previewOnly && q.canvas_layout !== 'compact'" :question="q" :base="'/api/admin/projects/' + report.survey.project_id + '/materials/'" />
            <ul v-if="previewOnly" class="directory-list mt-2"><li v-for="(option, j) in q.options" :key="j">{{ option }}</li></ul>
            <template v-else-if="report.items?.[i]">
              <p class="my-2 text-sm text-muted">{{ report.items[i].answered }} answered · {{ report.items[i].missing }} missing<span v-if="report.items[i].timed_out !== undefined"> ({{ report.items[i].timed_out }} timed out)</span><span v-if="report.items[i].not_applicable"> · {{ report.items[i].not_applicable }} not applicable</span>. Percentages use answered responses.</p>
              <ResponseDistribution v-if="report.items[i].chart" :question="q" :counts="report.counts[i]" :percentages="report.items[i].percentages" :intervals="report.items[i].intervals" />
              <p v-if="q.kind === 'ranking'" class="text-muted">Distribution of first preferences.</p>
              <p v-if="q.kind === 'multiple'" class="text-muted">Participants may select more than one option. Shares may sum to over 100%.</p>
              <dl v-if="report.items[i].numeric" class="definition-list">
                <div v-for="(value, label) in report.items[i].numeric" :key="label">
                  <dt>{{ { mean: 'Mean', median: 'Median', sample_sd: 'Sample standard deviation', min: 'Minimum', max: 'Maximum' }[label] }}</dt>
                  <dd>{{ value === null ? 'Unavailable' : Number(value.toPrecision(6)) }}</dd>
                </div>
              </dl>
              <div v-for="row in report.items[i].rows" :key="row.title" class="mt-4">
                <h4 class="font-semibold">{{ row.title }}</h4>
                <ResponseDistribution :question="{ title: row.title, options: q.options }" :counts="row.counts" :percentages="row.percentages" />
                <details><summary class="text-link">View row chart</summary><img :src="row.chart" :alt="row.title" loading="lazy"></details>
              </div>
              <details v-if="report.items[i].chart" class="mt-3">
                <summary class="text-link">View response chart</summary>
                <img :src="report.items[i].chart" :alt="'Response distribution for ' + q.title" class="mt-3 w-full max-w-2xl" loading="lazy">
                <a :href="report.items[i].chart" :download="report.survey.slug + '-question-' + (i + 1) + '.svg'" class="text-link mt-2 inline-block">Download SVG chart</a>
              </details>
            </template>
          </div>
        </section>
        <form v-show="workspaceView === 'builder'" ref="builderForm" class="panel grid gap-5" novalidate @submit.prevent="saveBuilderDraft()">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <h1 class="text-3xl font-semibold">{{ editing ? 'Edit ' + noun : 'New ' + noun }}</h1>
            <div class="flex flex-wrap items-center gap-3">
              <span class="text-sm font-semibold text-brand" role="status">{{ autosaveLabel }}</span>
              <button type="button" class="primary" :disabled="busy || autosaveStatus === 'conflict'"
                @click="saveBuilderDraft(true)">Publish</button>
              <button type="button" class="secondary" :disabled="busy" @click="navigate(draft.instrument_type === 'quiz' ? 'quizzes' : 'instruments')">My {{ plural }}</button>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button class="secondary" type="button" :disabled="busy || !undoStack.length" @click="undo">Undo</button>
            <button class="secondary" type="button" :disabled="busy || !redoStack.length" @click="redo">Redo</button>
          </div>
          <div v-if="autosaveMessage" class="rounded-control border border-rule bg-surface p-3 text-sm" role="status">
            <p>{{ autosaveMessage }}</p>
            <div v-if="autosaveStatus === 'conflict'" class="mt-2 flex flex-wrap gap-2">
              <button type="button" class="secondary" :disabled="busy" @click="run(() => working.resolveConflict(true))">Keep my edits</button>
              <button type="button" class="secondary" :disabled="busy" @click="run(() => working.resolveConflict(false))">Use cloud draft</button>
            </div>
            <button v-else type="button" class="secondary mt-2" :disabled="busy" @click="working.flush()">Retry sync</button>
          </div>
          <div v-if="!editing && draft.instrument_type === 'survey'" class="flex flex-wrap gap-2">
            <button class="secondary" type="button" @click="loadSampleQuestionnaire">Use sample questionnaire</button>
            <button class="secondary" type="button" @click="importInput?.click()">Import questionnaire JSON</button>
            <input ref="importInput" class="hidden" type="file" accept=".json,application/json" @change="run(() => importInstrument($event))">
          </div>
          <section v-if="publication?.issues.length" aria-labelledby="publication-heading" class="grid gap-3 rounded-control border border-rule bg-surface p-4">
            <h3 id="publication-heading" class="font-semibold">Required before publishing</h3>
            <ul class="grid gap-3">
              <li v-for="issue in publication.issues" :key="issue.code" class="border-s-2 border-brand ps-3">
                <p class="font-medium">{{ issue.message }}</p>
                <p v-if="issue.fields.length" class="mt-1 text-sm text-muted">{{ issue.fields.map(publicationFieldLabel).join(', ') }}</p>
                <button v-if="['details','consent','ethics','questions','protocol'].includes(issue.code)" type="button" class="text-link mt-1"
                  @click="openPublicationIssue(issue)">Go to {{ builderSteps.find(([step]) => step === publicationStep(issue))?.[1] }}</button>
              </li>
            </ul>
          </section>
          <nav aria-label="Questionnaire setup steps">
            <ol class="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
              <li v-for="([step, label], index) in builderSteps" :key="step">
                <button type="button" class="flex h-full min-h-11 w-full items-center gap-2 rounded-control border px-3 py-2 text-start text-sm font-semibold"
                  :class="builderStep === step ? 'border-brand bg-surface text-brand' : 'border-rule hover:bg-surface'"
                  :aria-current="builderStep === step ? 'step' : undefined" :disabled="busy" @click="openBuilderStep(step)">
                  <span class="tabular-nums">{{ index + 1 }}</span> {{ label }}
                </button>
              </li>
            </ol>
          </nav>
          <div class="border-t border-rule pt-4">
            <p class="text-sm text-muted">Step {{ builderIndex + 1 }} of {{ builderSteps.length }}</p>
            <h2 id="builder-step-title" tabindex="-1" class="mt-1 text-xl font-semibold">{{ builderSteps[builderIndex]?.[1] }}</h2>
          </div>
          <section v-show="builderStep === 'details'" data-builder-module="details" tabindex="-1" class="grid w-full max-w-[80rem] gap-5">
            <fieldset class="grid min-w-0 gap-4 rounded-control border border-rule p-4 sm:p-5">
              <legend class="px-2 font-semibold">Overview</legend>
              <label>{{ draft.instrument_type === 'quiz' ? 'Quiz title' : 'Questionnaire title' }}
                <input id="questionnaire-title" data-error-field="title" v-model="draft.title" class="field" required maxlength="500">
              </label>
              <label>Introduction <textarea v-model="draft.description" data-error-field="description" class="field" maxlength="500"></textarea></label>
              <p class="text-sm text-muted">An introduction is required to publish.</p>
              <div v-if="editing || projects.some(item => !item.standalone)" class="grid gap-4 sm:grid-cols-2">
                <label v-if="projects.some(item => !item.standalone)">Folder (optional)
                  <select v-model="draft.project_id" class="field" :disabled="editing || draft.questions.some(item => !!item.materials?.length)">
                    <option :value="null">No folder</option>
                    <option v-for="project in projects.filter(item => (!item.archived_at && !item.standalone) || item.id === draft.project_id)"
                      :key="project.id" :value="project.id">{{ project.title }}</option>
                  </select>
                </label>
                <label v-if="editing">Share link name <input v-model="draft.slug" class="field" readonly maxlength="64"></label>
              </div>
            </fieldset>
            <section class="grid min-w-0 gap-4 rounded-control border border-rule p-4 sm:p-5" aria-labelledby="builder-participation-title">
              <h3 id="builder-participation-title" class="font-semibold">Participation and privacy</h3>
              <ParticipationSettings v-model="draft.experience" />
              <label class="block max-w-md">Recruitment
                <select v-model="draft.experience.recruitment_mode" class="field"><option value="open">Open link</option><option value="invitation">One-time invitation codes</option></select>
              </label>
            </section>
            <fieldset class="grid min-w-0 gap-3 rounded-control border border-rule p-4 sm:p-5">
              <legend class="px-2 font-semibold">After submission</legend>
              <label>Thank-you message <textarea v-model="draft.experience.thanks" class="field" maxlength="240"></textarea></label>
              <button type="button" class="secondary justify-self-start" :disabled="!draft.experience.thanks" @click="draft.experience.thanks = ''">Use the default thank-you message</button>
            </fieldset>
          </section>
          <section v-show="builderStep === 'consent'" data-builder-module="consent" tabindex="-1">
            <p class="text-muted">Complete before publishing.</p>
            <label class="mt-4 block">Ethics review status
              <select v-model="draft.research.ethics_status" data-error-field="research.ethics_status" class="field">
                <option v-for="(label, value) in Object.fromEntries(Object.entries(ethicsLabels).filter(([key]) => key !== 'not_reviewed'))" :key="value" :value="value">{{ label }}</option>
              </select>
            </label>
            <label v-for="[key, label] in researchFields" :key="key" class="mt-4 block">
              {{ label }} <textarea v-model="draft.research[key]" :data-error-field="'research.' + key" class="field" maxlength="4000"></textarea>
            </label>
          </section>
          <section v-show="builderStep === 'collection'" data-builder-module="collection" tabindex="-1">
            <p class="mb-4 text-muted">Set optional opening and closing times in UTC. The questionnaire must be published to accept responses.</p>
            <button type="button" class="secondary mb-3" @click="draft.experience.opens_at = null; draft.experience.closes_at = null">
              Use no schedule
            </button>
            <p v-if="!draft.experience.opens_at && !draft.experience.closes_at" class="mb-3 text-sm text-muted" role="status">No automatic opening or closing time is set.</p>
            <div class="grid gap-3 sm:grid-cols-2">
              <label>Open at (UTC) <input v-model="draft.experience.opens_at" data-error-field="experience.opens_at" class="field" type="datetime-local"></label>
              <label>Close at (UTC) <input v-model="draft.experience.closes_at" data-error-field="experience.closes_at" class="field" type="datetime-local"></label>
            </div>
            <fieldset v-if="publication?.issues.some(issue => issue.code === 'protocol')" id="publication-protocol"
              class="mt-5 grid gap-3 border border-rule bg-white p-4">
              <legend class="px-1 font-semibold">Study protocol</legend>
              <label v-for="[key, label] in protocolFields.filter(([key]) => !optionalProjectKeys.includes(key))" :key="key" class="text-sm font-medium">
                {{ label }}
                <input v-if="key === 'sample_size'" v-model.number="protocolDraft[key]" name="sample_size" class="field" type="number" min="1" required>
                <textarea v-else v-model="protocolDraft[key]" :name="key" class="field" rows="2" :maxlength="key === 'title' ? 500 : 4000" required></textarea>
              </label>
              <button type="button" class="secondary justify-self-start" :disabled="busy" @click="run(savePublicationProtocol)">Save study protocol</button>
            </fieldset>
          </section>
          <section v-show="builderStep === 'questions'" class="grid min-w-0 gap-5">
            <details ref="questionDesign" data-builder-module="questions" class="rounded-control border border-rule bg-white p-4">
              <summary class="cursor-pointer font-semibold">Default appearance and answer flow</summary>
              <p class="my-4 text-sm text-muted">These settings apply across the {{ noun }}. Use Preview question on any question to see them with your content.</p>
              <div class="grid gap-4 xl:grid-cols-2">
                <fieldset class="grid min-w-0 content-start gap-3 rounded-control border border-rule p-4">
                  <legend class="px-2 font-semibold">Default appearance</legend>
                  <label>Theme
                    <select v-model="draft.experience.theme" class="field">
                      <option value="academic">Academic</option><option value="forest">Forest</option><option value="slate">Slate</option>
                    </select>
                  </label>
                  <QuestionAppearance v-model="draft.experience" />
                </fieldset>
                <fieldset class="grid min-w-0 content-start gap-3 rounded-control border border-rule p-4">
                  <legend class="px-2 font-semibold">Progress and reminders</legend>
                  <label class="flex items-center gap-2"><input v-model="draft.experience.progress" type="checkbox"> Show progress bar</label>
                  <label>Break reminder interval in questions (0 disables it)
                    <input v-model.number="draft.experience.break_every" class="field" type="number" min="0" max="50" required>
                  </label>
                  <label>Neutral feedback
                    <textarea v-model="draft.experience.feedback" class="field" maxlength="240" placeholder="Leave blank to disable"></textarea>
                  </label>
                  <label>Feedback interval in questions <input v-model.number="draft.experience.feedback_every" class="field" type="number" min="1" max="50" required></label>
                  <label class="flex items-center gap-2"><input v-model="draft.experience.assistant" type="checkbox"> Label reminders as Study guide</label>
                </fieldset>
              </div>
            </details>
            <div class="grid min-w-0 gap-4 lg:grid-cols-[12rem_minmax(0,1fr)]">
              <nav aria-label="Questions" class="min-w-0 border-rule lg:border-e lg:pe-3">
                <p class="mb-2 text-sm font-semibold">{{ draft.questions.length }} {{ draft.questions.length === 1 ? 'question' : 'questions' }}</p>
                <ol class="flex max-h-48 flex-wrap gap-1 overflow-y-auto lg:grid lg:max-h-96">
                  <li v-for="(item, index) in draft.questions" :key="index" draggable="true" class="min-w-0"
                    @dragstart="draggingQuestion = index; $event.dataTransfer?.setData('text/plain', String(index))"
                    @dragend="draggingQuestion = undefined" @dragover.prevent
                    @drop.prevent="draggingQuestion !== undefined && moveQuestion(draggingQuestion, index); draggingQuestion = undefined">
                    <button type="button" class="min-h-10 w-full truncate rounded-control px-2 text-start text-sm hover:bg-surface"
                      :class="{ 'bg-surface font-semibold text-brand': selectedQuestion === index }"
                      :title="item.title" :aria-current="selectedQuestion === index ? 'location' : undefined" @click="selectQuestion(index)">
                      {{ index + 1 }}. {{ item.title || 'Untitled question' }}
                    </button>
                  </li>
                </ol>
                <button v-if="draft.questions.length < 50" type="button" class="secondary mt-3" :disabled="busy" @click="addBuilderQuestion">Add question</button>
              </nav>
              <div class="min-w-0">
                <fieldset v-for="(q, i) in draft.questions" v-show="i === selectedQuestion" :id="'editor-question-' + i"
                  :key="i" tabindex="-1" :inert="busy" data-builder-module="questions" :data-question-index="i"
                  class="mx-auto grid w-full min-w-0 max-w-[80rem] gap-3 rounded-control border border-rule bg-white p-4 sm:p-5">
                  <legend class="px-2 font-semibold">Question {{ i + 1 }}</legend>
                  <QuestionCanvas v-model="draft.questions[i]"
                    :base="'/api/admin/projects/' + draft.project_id + '/materials/'" :pending="pendingCanvasFiles" :busy="busy" :experience="editorExperience"
                    :step="i + 1" :total="draft.questions.length" />
                  <label class="font-medium">Question prompt
                    <textarea data-error-field="title" v-model="q.title" class="field" dir="auto" required maxlength="500" rows="2"></textarea>
                  </label>
                  <h3 class="mt-2 border-t border-rule pt-3 font-semibold">Response settings</h3>
                  <label>Question type <select :value="q.kind ?? 'single'" class="field" @change="changeItemKind(q, ($event.target as HTMLSelectElement).value as ItemKind)">
                    <option v-for="(label, kind) in itemKinds" :key="kind" :value="kind">{{ label }}</option>
                  </select></label>
                  <label><input type="checkbox" :checked="q.required !== false" @change="q.required = ($event.target as HTMLInputElement).checked"> Required response</label>
                  <fieldset class="grid gap-2 rounded-control border border-rule p-3">
                    <legend class="px-1 font-semibold">Answer timing</legend>
                    <label class="flex items-center gap-2">
                      <input type="checkbox" :checked="q.time_limit_seconds != null"
                        @change="q.time_limit_seconds = ($event.target as HTMLInputElement).checked ? 30 : null">
                      Set a time limit for this question
                    </label>
                    <p v-if="q.time_limit_seconds != null" class="text-sm text-muted">Allow enough time to read the question and use its materials. Participants see the countdown in their browser.</p>
                    <button v-if="q.time_limit_seconds != null" type="button" class="secondary justify-self-start" @click="q.time_limit_seconds = null">Remove time limit</button>
                    <label v-if="q.time_limit_seconds != null" class="max-w-52">Time limit in seconds
                      <input v-model.number="q.time_limit_seconds" data-error-field="time_limit_seconds" class="field" type="number" min="1" max="3600" step="1" required>
                    </label>
                  </fieldset>
                  <details v-if="i > 0 || q.show_if" class="border border-rule p-3">
                    <summary class="font-semibold">Conditional display</summary>
                    <p class="mt-2 text-sm text-muted">Give the earlier question a variable name to use it here. Hidden items are recorded as not applicable.</p>
                    <label class="mt-2 block">Show this question when
                      <select class="field" :value="q.show_if?.variable ?? ''" @change="q.show_if = ($event.target as HTMLSelectElement).value ? { variable: ($event.target as HTMLSelectElement).value, option: 0 } : null; if (q.show_if) q.grading = null">
                        <option value="">Always show</option>
                        <option v-for="driver in draft.questions.slice(0, i).filter(item => item.variable && ['single', 'likert', 'semantic'].includes(item.kind ?? 'single'))" :key="driver.variable ?? ''" :value="driver.variable">{{ driver.variable }} · {{ driver.title }}</option>
                      </select>
                    </label>
                    <button v-if="q.show_if" type="button" class="secondary mt-2" @click="q.show_if = null">Remove condition</button>
                    <label v-if="q.show_if">Selected option
                      <select class="field" v-model.number="q.show_if.option">
                        <option v-for="(label, code) in draft.questions.slice(0, i).find(item => item.variable === q.show_if?.variable)?.options" :key="code" :value="code">{{ label }}</option>
                      </select>
                    </label>
                  </details>
                  <div v-if="q.kind === 'number' || q.kind === 'slider'" class="grid gap-2 sm:grid-cols-2">
                    <label>Minimum <input class="field" type="number" v-model.number="q.minimum" :step="q.kind === 'slider' ? 1 : 'any'" :required="q.kind === 'slider'"></label>
                    <label>Maximum <input class="field" type="number" v-model.number="q.maximum" :step="q.kind === 'slider' ? 1 : 'any'" :required="q.kind === 'slider'"></label>
                    <button v-if="q.kind === 'number'" type="button" class="secondary justify-self-start" @click="q.minimum = null; q.maximum = null">Use no numeric limits</button>
                  </div>
                  <div v-if="q.kind === 'matrix' && q.rows" class="grid gap-2">
                    <label v-for="(_, row) in q.rows" :key="row">Matrix row {{ row + 1 }}
                      <input class="field" v-model="q.rows[row]" required maxlength="500">
                      <button v-if="q.rows.length > 1" type="button" class="text-link" @click="q.rows.splice(row, 1)">Remove row</button>
                    </label>
                    <button v-if="q.rows.length < 12" type="button" class="secondary justify-self-start" @click="q.rows.push('')">Add row</button>
                  </div>
                  <div v-for="(_, j) in hasOptions(q) ? q.options : []" :key="j" class="flex gap-2">
                    <input v-model="q.options[j]" :data-error-field="'options.' + j" class="field" :aria-label="'Option ' + (j + 1)" required maxlength="500">
                    <button v-if="q.options.length > 2" type="button" class="secondary" @click="removeOption(q, j)">Remove</button>
                  </div>
                  <div class="flex flex-wrap gap-2">
                    <button type="button" class="secondary" :disabled="i === 0" @click="moveQuestion(i, i - 1)">Move up</button>
                    <button type="button" class="secondary" :disabled="i === draft.questions.length - 1" @click="moveQuestion(i, i + 1)">Move down</button>
                    <button v-if="hasOptions(q) && q.options.length < 12" type="button" class="secondary" @click="q.options.push('')">Add option</button>
                    <button v-if="draft.questions.length > 1" type="button" class="secondary" @click="draft.questions.splice(i, 1); selectedQuestion = Math.min(i, draft.questions.length - 1)">Remove question</button>
                  </div>
                  <QuizGrading v-if="draft.instrument_type === 'quiz'" v-model="draft.questions[i]" />
                  <details class="border-t border-rule pt-3">
                    <summary class="font-semibold">Research properties</summary>
                    <div class="mt-3 grid gap-3">
                      <InstrumentMetadata v-model="draft.questions[i]" />
                      <p class="text-sm text-muted">Choice codes start at zero. Numeric and text items store their entered values.</p>
                      <ol v-if="hasOptions(q)" class="grid gap-1 text-sm">
                        <li v-for="(option, index) in q.options" :key="index">{{ index }} · {{ option || 'Untitled option' }}</li>
                      </ol>
                    </div>
                  </details>
                </fieldset>
              </div>
            </div>
          </section>
          <div class="flex flex-wrap items-center justify-between gap-3 border-t border-rule pt-4">
            <button v-if="builderIndex > 0" class="secondary" type="button" :disabled="busy" @click="previousBuilderStep">
              {{ builderStep === 'questions' && selectedQuestion > 0 ? 'Previous question' : 'Back' }}
            </button>
            <div class="ms-auto flex flex-wrap gap-2">
              <button  class="secondary" :disabled="busy || autosaveStatus === 'conflict'">Save draft</button>
              <button v-if="builderIndex < builderSteps.length - 1" class="primary" type="button" :disabled="busy" @click="nextBuilderStep">
                {{ builderStep === 'questions' && selectedQuestion < draft.questions.length - 1 ? 'Next question' : 'Next step' }}
              </button>
            </div>
          </div>
        </form>
      </WorkspaceShell>
    </template>

    <div v-else-if="survey" id="participant-stage" class="questionnaire-style" :style="appearanceStyle(experience)">
      <div v-if="classroomPreview" class="mb-5 flex flex-wrap items-center justify-between gap-3">
        <p class="font-semibold">Questionnaire preview</p>
      </div>
      <section v-if="done" class="panel text-center" :class="{ 'completion-motion': experience.completion_animation }">
        <h1 tabindex="-1" class="text-3xl font-semibold sm:text-4xl">{{ classroomPreview ? 'Preview complete' : 'Thank you for taking part.' }}</h1>
        <p class="muted mt-3" role="status">{{ classroomPreview ? 'Preview the questions. Your selections will not be saved.' : (experience.thanks || 'Your response has been recorded.') }}</p>
        <p v-if="quizScore" class="my-5 text-xl font-semibold" role="status">Score: {{ quizScore.earned }} / {{ quizScore.possible }}</p>
        <div v-if="!classroomPreview && experience.allow_anonymous_withdrawal && !isIdentified" class="mt-4 border border-rule p-4 text-start">
          <p class="font-semibold">Save your withdrawal code</p>
          <p class="mt-2 text-muted">You can use it to remove this response from subsequent analysis.</p>
          <code dir="ltr" class="mt-2 block break-all">{{ submission }}</code>
          <a class="text-link mt-2 inline-block" :href="'/withdraw?study=' + encodeURIComponent(survey.slug)">Open withdrawal page</a>
        </div>
      </section>
      <section v-else-if="stage === -1" class="panel">
        <h1 tabindex="-1" class="text-3xl font-semibold sm:text-4xl" dir="auto">{{ survey.title }}</h1>
        <p class="muted my-5 whitespace-pre-line" dir="auto">{{ survey.description }}</p>
        <template v-if="classroomPreview">
          <p class="muted my-5">Preview the questions. Your selections will not be saved.</p>
          <button class="primary" @click="advance(1)">Start preview</button>
        </template>
        <template v-else>
        <figure v-if="experience.illustration === 'classroom'" class="room-figure my-5 max-w-md">
          <figcaption class="font-semibold">Classroom concept illustration</figcaption>
          <div class="room-plan" aria-hidden="true"><div class="room-screen">Presentation area</div><div class="room-desks"><span v-for="i in 12" :key="i"></span></div></div>
        </figure>
        <h2 class="mt-6 text-xl font-semibold"> Participant information </h2>
        <dl v-if="survey.research" class="mt-4 space-y-4">
          <div><dt class="font-semibold">Ethics review status</dt><dd>{{ ethicsLabels[survey.research.ethics_status] }}</dd></div>
          <div v-for="[key, label] in researchFields.filter(([key]) => key !== 'instrument_source')" :key="key">
            <dt class="font-semibold">{{ label }}</dt><dd class="muted whitespace-pre-line" dir="auto">{{ survey.research[key] }}</dd>
          </div>
        </dl>
        <p v-if="experience.allow_anonymous_withdrawal && participantPolicy.mode !== 'identified'" class="mt-4">Anonymous online responses receive a withdrawal code after submission. Withdrawn responses are excluded from subsequent analysis. Original records may be retained for audit.</p>
        <p class="mt-5">Taking part is voluntary. You can leave at any time before submitting.</p>
        <p v-if="participantPolicy.mode !== 'identified'" class="mt-3 text-muted">Anonymous responses are saved without identity fields. To stay anonymous, leave identifying details out of your answers.</p>
        <p v-else class="mt-3 text-muted">This questionnaire requires identity details as described above.</p>
        <p v-if="hasTimedQuestions" class="mt-4 text-muted">Some questions are timed, including the time spent on materials. You cannot return to a timed question after leaving it.</p>
        <p v-if="usesServerCollection" class="mt-3 text-sm text-muted">After consent we record a start under a random attempt identifier for completion statistics.<span v-if="hasTimedQuestions"> For timed questions, only answers the server receives before the deadline can count. If you submit, we retain timing details for each timer started, including questions skipped after you change an earlier answer. Unsubmitted timed answers expire after 24 hours. Scheduled cleanup removes them.</span></p>
        <label class="my-5 flex gap-3"><input v-model="consent" type="checkbox" @change="!consent && (identityDetails = {})">I have read the participant information and voluntarily agree to take part and to the described use of my responses.</label>
        <ParticipationFields v-if="consent" v-model="identityDetails" v-model:identified="identified" :policy="participantPolicy" />
        <label v-if="experience.recruitment_mode === 'invitation'" class="mb-4 block max-w-md">Invitation code
          <input v-model.trim="invitationCode" class="field" autocomplete="off" maxlength="32">
        </label>
        <a class="secondary me-3 inline-block" href="/"> Decline and leave </a>
        <button class="primary" :disabled="busy || !consent || !identityComplete" @click="run(beginCollection)">{{ quizPath ? 'Begin quiz' : 'Begin questionnaire' }}</button>
        </template>
      </section>
      <section v-else-if="question && serverTimed && !timedStatus" class="panel">
        <p v-if="timedError" role="alert">{{ timedError }}</p>
        <p v-else role="status">Starting timed question…</p>
        <button v-if="timedError" type="button" class="primary mt-3" :disabled="timedBusy" @click="startTimedQuestion">Retry</button>
      </section>
      <QuestionView v-else-if="question" :key="stage" :model-value="answer[stage]" :question="question" @update:model-value="setResponse" :answer-locked="serverTimed && (timedBusy || !!timedError || timeRemaining === 0)" :aria-label="'Question ' + (stage + 1)"
        :base="'/api/surveys/' + encodeURIComponent(survey.slug) + '/materials/session/' + materialAccess + '/'">
        <template #progress>
          <ParticipantProgress :config="experience" :step="stage + 1" :total="survey.questions.length" label="Question" />
          <p v-if="timeoutNotice" class="mb-3" role="status">{{ timeoutNotice }}</p>
          <QuestionCountdown v-if="timeRemaining !== undefined" :remaining="timeRemaining" />
          <p v-if="timedError" role="alert" class="mb-3">{{ timedError }}</p>
        </template>
        <div class="mt-6 flex justify-between gap-3">
          <button class="secondary" :disabled="!!question.time_limit_seconds" @click="advance(-1)">Back</button>
          <button v-if="timedError" class="primary" :disabled="timedBusy" @click="finishTimedQuestion">Retry</button>
          <button v-else class="primary" :disabled="timedBusy || !complete(question, answer[stage])" @click="advance(1)">Continue</button>
        </div>
      </QuestionView>
      <section v-else-if="review" class="panel">
        <h1 tabindex="-1" class="text-3xl font-semibold">Review your answers</h1>
        <p v-if="timeoutNotice" class="mt-3" role="status">{{ timeoutNotice }}</p>
        <template v-for="(q, i) in survey.questions" :key="i">
        <div v-if="applicable(q, survey.questions, answer)" class="my-4 flex justify-between gap-3 border-b border-rule pb-3">
          <div><p class="font-semibold" dir="auto">{{ q.title }}</p><p class="muted" dir="auto">{{ timedOutQuestions.has(i) ? 'Time expired · No answer recorded' : present(q, answer[i]) }}</p></div>
          <button v-if="!finishedTimedQuestions.has(i)" class="secondary self-start" @click="editResponse(i)">Edit</button>
        </div>
        </template>
        <button class="primary" :disabled="busy || !allComplete(survey.questions, answer, timedOutQuestions)" @click="run(submit)">{{ classroomPreview ? 'Finish preview' : busy ? 'Submitting…' : quizPath ? 'Submit quiz' : 'Submit response' }}</button>
      </section>
    </div>

    <WithdrawalForm v-else-if="withdrawalPage" />
    <AboutResearch v-else-if="aboutPage" />
    <SportsInfoPage v-else-if="sportsInfoPage" :page="sportsInfoPage" />
    <PublicInfoPage v-else-if="infoPage" :page="infoPage" />
    <StudyWorkflow v-else-if="workflowPage" />
    <ResearchStudyDetail v-else-if="studyId" :study="publicStudy" :loading="busy" :error="error" />
    <ResearchStudies v-else-if="studiesPage" :studies="publicStudies" :loading="busy" :unavailable="!!error" />
    <ResearchHome v-else-if="!slug && !classroomPreview" :studies="publicStudies" :loading="busy" :unavailable="!!error" />
    <p v-else-if="busy" role="status">Loading questionnaire…</p>
  </main>
  <SiteFooter v-if="!admin" :show-cookie-settings="true" />
  </div>
</template>
