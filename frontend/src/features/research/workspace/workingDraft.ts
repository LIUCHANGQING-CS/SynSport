import { ref, watch, type Ref } from 'vue'
import { workspaceFetch } from './workspaceSession'
import { readVault, readVaultEntries, removeVault, removeVaultPrefix, saveVault } from './draftVault'

export function newDraftType(slot: string) {
  return /^new-(survey|quiz)(?:-[a-f0-9]{32})?$/.exec(slot)?.[1] as 'survey' | 'quiz' | undefined
}

type WindowDates = { opens_at?: string | null; closes_at?: string | null }
type NewDraft = { collection_window?: WindowDates; slot: string; title: string; survey_slug?: string; revision: number; discarded?: boolean }
type Snapshot<T, Step> = { draft: T; step: Step; question: number; file_ids: string[] }
type Remote<T, Step> = Snapshot<T, Step> & { revision: number; files: string[] }
type Local = { content: string; revision: number; updated: number; synced?: boolean }
type Document = {
  slot: string; storage: string; revision: number; content: string; sent: string; files: Set<string>; identifiedFiles: Set<string>;
  conflict: boolean; protectedLocally: boolean; inFlight?: Promise<void>; timer?: number; paused: boolean
}

function localTab() {
  const key = 'synsport:working-tab'
  try {
    const existing = sessionStorage.getItem(key)
    if (existing) return existing
    const id = crypto.randomUUID()
    sessionStorage.setItem(key, id)
    return id
  } catch {
    return Math.random().toString(36).slice(2)
  }
}

async function cloud(slot: string | undefined, method = 'GET', options: { path?: string; body?: BodyInit; contentType?: string } = {}) {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), options.contentType === 'application/octet-stream' ? 45000 : 8000)
  try {
    const response = await workspaceFetch('/api/admin/working-drafts' + (slot ? '/' + encodeURIComponent(slot) : '') + (options.path ?? ''), {
      method, body: options.body, signal: controller.signal, cache: 'no-store',
      headers: { 'X-SynSport-Request': '1', ...(options.contentType ? { 'Content-Type': options.contentType } : {}) },
    })
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}))
      throw Object.assign(new Error(detail.detail ?? 'Cloud saving is unavailable.'), { status: response.status })
    }
    return response
  } finally { window.clearTimeout(timer) }
}

function encode(value: unknown) { return JSON.stringify(value) }

export function useWorkingDraft<T extends { title: string; slug: string; questions: unknown[]; experience: WindowDates }, Step extends string>(options: {
  draft: Ref<T>; baseline: Ref<string>; step: Ref<Step>; question: Ref<number>;
  account: () => string | undefined; files: Map<string, File>;
  referenced: (knownFiles: Set<string>) => string[];
}) {
  const tab = localTab()
  const slot = ref<string>()
  const status = ref<'ready' | 'saving' | 'saved' | 'offline' | 'error' | 'conflict'>('ready')
  const message = ref('')
  const newDrafts = ref<NewDraft[]>([])
  let current: Document | undefined
  let applying = false
  let listing = 0

  function setStatus(document: Document, value: typeof status.value, detail = '') {
    if (current !== document) return
    status.value = value
    message.value = detail
  }

  function localKey(document: Document) { return document.storage + '@' + tab }
  function fileKey(document: Document, id: string) { return document.storage + '/file/' + id }

  async function listNew() {
    const account = options.account()
    if (!account) return
    const owner = 'synsport:working:' + account + ':'
    const prefix = owner + 'new-'
    const request = ++listing
    const [remote, vault] = await Promise.all([
      cloud(undefined).then(async response => await response.json() as NewDraft[]).catch(() => undefined),
      readVaultEntries<string>(prefix).catch(() => new Map<string, string>()),
    ])
    if (request !== listing || options.account() !== account) return
    const items = remote ?? newDrafts.value
    const discarded = new Set(items.filter(item => item.discarded).map(item => item.slot))
    const rows = new Map(items.filter(item => !item.discarded).map(item => [item.slot, item]))
    try {
      for (const key of Object.keys(localStorage).filter(key => key.startsWith(prefix))) {
        const value = localStorage.getItem(key)
        if (value) vault.set(key, value)
      }
    } catch { /* IndexedDB can still supply a copy. */ }
    const local = new Map<string, Local>()
    for (const [key, value] of vault) {
      const slot = key.slice(owner.length).split(/[@/]/)[0]
      if (!newDraftType(slot) || discarded.has(slot) || key.includes('/file/')) continue
      try {
        const item = JSON.parse(value) as Local
        if ((!item.synced || !remote) && (local.get(slot)?.updated ?? 0) <= item.updated) local.set(slot, item)
      } catch { /* Ignore an unreadable cache entry. */ }
    }
    for (const [slot, item] of local) {
      try {
        const { draft } = JSON.parse(item.content) as Snapshot<T, Step>
        rows.set(slot, { slot, title: draft.title, survey_slug: draft.slug, collection_window: draft.experience, revision: item.updated * 1000 })
      } catch { /* Ignore an unreadable snapshot. */ }
    }
    newDrafts.value = [...rows.values()].sort((a, b) => b.revision - a.revision)
  }

  async function readLocal(document: Document) {
    const lookup = localKey(document)
    const parse = (raw: string | null | undefined) => {
      try { return raw ? JSON.parse(raw) as Local : undefined } catch { return undefined }
    }
    let ours: Local | undefined
    let sibling: Local | undefined
    try {
      ours = parse(localStorage.getItem(lookup))
      for (const key of Object.keys(localStorage)) {
        if (key === lookup || !key.startsWith(document.storage + '@')) continue
        const copy = parse(localStorage.getItem(key))
        if (copy && (!sibling || copy.updated > sibling.updated)) sibling = copy
      }
    } catch { /* IndexedDB may still be available. */ }
    const backup = await readVault<string>(lookup).then(parse).catch(() => undefined)
    if (backup && (!ours || backup.updated >= ours.updated)) return backup
    if (ours) return ours
    const legacy = await readVault<string>(document.storage + '/snapshot').then(parse).catch(() => undefined)
    return legacy && (!sibling || legacy.updated > sibling.updated) ? legacy : sibling
  }

  function saveLocal(document: Document) {
    const locallySaved = document.content
    const snapshot = JSON.parse(locallySaved) as Snapshot<T, Step>
    const synced = document.sent === locallySaved && snapshot.file_ids.every(id => document.files.has(id))
    const data = encode({ content: locallySaved, revision: document.revision, updated: Date.now(), synced })
    try {
      localStorage.setItem(localKey(document), data)
      document.protectedLocally = true
      void removeVault(localKey(document)).catch(() => {})
    } catch {
      document.protectedLocally = false
      void saveVault(localKey(document), data).then(() => {
        if (locallySaved === document.content) document.protectedLocally = true
      }).catch(() => {})
    }
  }

  async function flush(document = current) {
    if (!document || !document.content || document.paused || document.conflict) return
    if (document.inFlight) return document.inFlight
    window.clearTimeout(document.timer)
    const task = (async () => {
      const content = document.content
      const snapshot = JSON.parse(content) as Snapshot<T, Step>
      setStatus(document, 'saving')
      try {
        if (content !== document.sent) {
          const response = await cloud(document.slot, 'PUT', {
            contentType: 'application/json', body: encode({ ...snapshot, base_revision: document.revision }),
          })
          const server: { revision: number; files: string[] } = await response.json()
          document.revision = server.revision
          document.files = new Set(server.files)
          document.sent = content
          saveLocal(document)
        }
        for (const id of snapshot.file_ids) {
          if (document.files.has(id)) continue
          const file = options.files.get(id) ?? await readVault<File>(fileKey(document, id))
          if (!file) throw new Error('A pending attachment is unavailable. Re-add it before saving.')
          await cloud(document.slot, 'PUT', {
            path: '/files/' + id + '?filename=' + encodeURIComponent(file.name), body: file, contentType: 'application/octet-stream',
          })
          document.files.add(id)
        }
        saveLocal(document)
        setStatus(document, document.content === content ? 'saved' : 'saving')
      } catch (reason) {
        const code = (reason as { status?: number }).status
        if (code === 410) {
          document.paused = true
          setStatus(document, 'error', 'This draft was deleted in another tab or device.')
        } else if (code === 409) {
          // A request may have committed even when its response did not reach this browser.
          const remote = await readRemote(document).catch(() => undefined)
          if (remote && remoteContent(remote) === content) {
            document.revision = remote.revision
            document.sent = content
            document.files = new Set(remote.files)
            saveLocal(document)
            const complete = snapshot.file_ids.every(id => document.files.has(id))
            if (complete) setStatus(document, document.content === content ? 'saved' : 'saving')
            else setStatus(document, 'offline', 'Attachment sync will retry while this page is open.')
          } else if (remote !== undefined) {
            document.conflict = true
            setStatus(document, 'conflict', 'Another tab or device changed the cloud draft. Choose which copy to keep.')
          } else {
            setStatus(document, 'offline', 'Cloud sync will retry when this page is open.')
          }
        } else {
          setStatus(document, document.protectedLocally ? 'offline' : 'error',
            (reason instanceof Error && Object.hasOwn(reason, 'status') ? reason.message : 'Cloud sync will retry when this page is open.') +
            (document.protectedLocally ? ' The text is saved on this device.' : ' Browser storage could not be confirmed.'))
        }
      }
    })()
    document.inFlight = task
    await task
    document.inFlight = undefined
    if (current === document && document.content !== document.sent && !document.conflict && !document.paused) schedule(document, status.value === 'offline' || status.value === 'error' ? 10000 : 350)
    else if (current === document && (status.value === 'offline' || status.value === 'error') && !document.paused) schedule(document, 10000)
  }

  function schedule(document: Document, delay = 400) {
    window.clearTimeout(document.timer)
    document.timer = window.setTimeout(() => { void flush(document) }, delay)
  }

  function capture() {
    const document = current
    if (!document || applying) return
    if (!document.content && encode(options.draft.value) === options.baseline.value) return
    const files = options.referenced(document.identifiedFiles)
    for (const id of files) {
      if (document.identifiedFiles.has(id)) continue
      document.identifiedFiles.add(id)
      const file = options.files.get(id)
      if (file) void saveVault(fileKey(document, id), file).catch(() => {})
    }
    const content = encode({ draft: options.draft.value, step: options.step.value, question: options.question.value, file_ids: files })
    if (content === document.content) return
    document.content = content
    saveLocal(document)
    if (newDraftType(document.slot)) {
      const { title, slug, experience } = options.draft.value
      newDrafts.value = [{ slot: document.slot, title, survey_slug: slug, collection_window: experience, revision: Date.now() * 1000 },
        ...newDrafts.value.filter(item => item.slot !== document.slot)]
    }
    if (!document.conflict && !document.paused) {
      setStatus(document, 'saving')
      schedule(document)
    }
  }
  watch([options.draft, options.step, options.question], capture, { deep: true, flush: 'post' })
  window.addEventListener('online', () => { void flush() })
  window.addEventListener('pagehide', capture)

  async function readRemote(document: Document) {
    const response = await cloud(document.slot)
    return await response.json() as Remote<T, Step> | null
  }

  function remoteContent(remote: Remote<T, Step>) {
    return encode({ draft: remote.draft, step: remote.step, question: remote.question, file_ids: remote.file_ids })
  }

  async function apply(document: Document, content: string) {
    const snapshot = JSON.parse(content) as Snapshot<T, Step>
    options.files.clear()
    document.identifiedFiles = new Set(snapshot.file_ids)
    await Promise.allSettled(snapshot.file_ids.map(async id => {
      let file: File | undefined
      try { file = await readVault<File>(fileKey(document, id)) } catch { /* Use the server copy. */ }
      if (!file && document.files.has(id)) {
        const response = await cloud(document.slot, 'GET', { path: '/files/' + id })
        file = new File([await response.blob()], decodeURIComponent(response.headers.get('X-Draft-Filename') ?? id),
          { type: response.headers.get('X-Draft-Content-Type') ?? '' })
        void saveVault(fileKey(document, id), file).catch(() => {})
      }
      if (file) options.files.set(id, file)
    }))
    options.draft.value = snapshot.draft
    options.step.value = snapshot.step
    options.question.value = Math.min(snapshot.question, Math.max(0, snapshot.draft.questions.length - 1))
  }

  async function open(key: string, fallback: T, legacyKey?: string, keepFallback = false) {
    await flush()
    if (current && status.value === 'saving' && current.content !== current.sent) await flush()
    if (current) window.clearTimeout(current.timer)
    const document: Document = {
      slot: key, storage: 'synsport:working:' + options.account() + ':' + key,
      revision: 0, content: '', sent: '', files: new Set(), identifiedFiles: new Set(), conflict: false, protectedLocally: false, paused: false,
    }
    applying = true
    current = document
    slot.value = key
    setStatus(document, 'ready')
    options.baseline.value = encode(fallback)
    options.step.value = 'details' as Step
    options.question.value = 0
    try {
      if (keepFallback) {
        options.draft.value = fallback
        return
      }
      const [local, remote] = await Promise.all([readLocal(document), readRemote(document).catch(reason => {
        if ((reason as { status?: number }).status === 410) throw reason
        return undefined
      })])
      if (remote) {
        document.revision = remote.revision
        document.sent = remoteContent(remote)
        document.files = new Set(remote.files)
      }
      if (local && local.content !== document.sent && !(local.synced && remote !== undefined)) {
        document.content = local.content
        document.revision = local.revision
        document.conflict = remote !== undefined && local.revision !== (remote?.revision ?? 0)
      } else document.content = document.sent
      if (!document.content && legacyKey) {
        try {
          const old = JSON.parse(sessionStorage.getItem(legacyKey) ?? 'null')
          if (old?.draft) document.content = encode({ draft: JSON.parse(old.draft), step: 'details', question: 0, file_ids: [] })
        } catch { /* A legacy copy is optional. */ }
      }
      if (document.content) {
        await apply(document, document.content)
        saveLocal(document)
        if (document.conflict) setStatus(document, 'conflict', 'Choose which working copy to keep.')
        else schedule(document, 0)
      } else {
        options.files.clear()
        options.draft.value = fallback
      }
    } finally {
      await Promise.resolve()
      applying = false
    }
  }

  async function resolveConflict(keep: boolean) {
    const document = current
    if (!document) return
    try {
      const remote = await readRemote(document)
      if (!remote && !keep) throw new Error('The cloud working copy is no longer available. Reopen the questionnaire to view its saved draft.')
      document.revision = remote?.revision ?? 0
      document.files = new Set(remote?.files ?? [])
      document.sent = remote ? remoteContent(remote) : ''
      document.conflict = false
      if (!keep) {
        applying = true
        document.content = document.sent
        await apply(document, document.content)
        await Promise.resolve()
      }
      saveLocal(document)
      await flush(document)
    } catch (reason) {
      setStatus(document, 'conflict', reason instanceof Error ? reason.message : 'Cloud saving is unavailable.')
    } finally { applying = false }
  }

  async function pause() {
    const document = current
    if (!document) return
    capture()
    await flush(document)
    if (document.content !== document.sent && !document.conflict) await flush(document)
    if (document.content && status.value !== 'saved') throw new Error('Sync the working copy before saving the questionnaire.')
    const remote = await readRemote(document)
    if (document.revision !== (remote?.revision ?? 0)) {
      document.conflict = true
      setStatus(document, 'conflict', 'Another tab or device changed the cloud draft. Choose which copy to keep.')
      throw new Error('Resolve the working copy conflict before saving.')
    }
    document.paused = true
    window.clearTimeout(document.timer)
    return { 'X-SynPoll-Working-Slot': document.slot, 'X-SynPoll-Working-Revision': String(document.revision) }
  }

  function resume() {
    if (!current) return
    current.paused = false
    capture()
  }

  async function clear() {
    const document = current
    if (!document) return
    window.clearTimeout(document.timer)
    if (!document.conflict && document.revision) {
      try { await cloud(document.slot, 'DELETE', { path: '?revision=' + document.revision }) } catch { /* Latest cloud copy remains recoverable. */ }
    }
    try {
      for (const key of Object.keys(localStorage).filter(key => key.startsWith(document.storage + '@'))) {
        const value = JSON.parse(localStorage.getItem(key) ?? 'null') as Local | null
        if (key === localKey(document) || value?.content === document.content) localStorage.removeItem(key)
      }
    } catch { /* Cloud copy remains available. */ }
    void removeVault(localKey(document)).catch(() => {})
    void removeVault(document.storage + '/snapshot').catch(() => {})
    for (const id of document.identifiedFiles) void removeVault(fileKey(document, id)).catch(() => {})
    newDrafts.value = newDrafts.value.filter(item => item.slot !== document.slot)
    current = undefined
    slot.value = undefined
    status.value = 'ready'
  }

  async function discardNew(key: string) {
    const document = current?.slot === key ? current : undefined
    if (document) {
      document.paused = true
      window.clearTimeout(document.timer)
    }
    try {
      await document?.inFlight
      const remote = await cloud(key).then(response => response.json() as Promise<{ revision: number } | null>)
      await cloud(key, 'DELETE', { path: '?discard=1&revision=' + (remote?.revision ?? 0) })
    } catch (reason) {
      if ((reason as { status?: number }).status !== 410) {
        if (document) {
          document.paused = false
          schedule(document)
        }
        throw reason
      }
    }
    if (current === document && document) {
      current = undefined
      slot.value = undefined
      status.value = 'ready'
    }
    listing++
    newDrafts.value = newDrafts.value.filter(item => item.slot !== key)
    const scope = 'synsport:working:' + options.account() + ':' + key
    try {
      for (const name of Object.keys(localStorage).filter(name => name.startsWith(scope + '@'))) localStorage.removeItem(name)
      if (key === 'new-survey' || key === 'new-quiz') {
        sessionStorage.removeItem('synsport:instrument:' + options.account() + ':' + (key === 'new-survey' ? 'new' : key))
      }
    } catch { /* The deleted slot remains unavailable on the server. */ }
    await Promise.all([removeVaultPrefix(scope + '@'), removeVaultPrefix(scope + '/')]).catch(() => {})
  }

  function detach() {
    capture()
    newDrafts.value = []
    if (current) window.clearTimeout(current.timer)
    current = undefined
    slot.value = undefined
  }

  return {
    slot, status, message, open, flush, resolveConflict, pause, resume, clear, discardNew, detach, newDrafts, listNew,
    isStaged: (id: string) => current?.identifiedFiles.has(id) ?? false,
  }
}
