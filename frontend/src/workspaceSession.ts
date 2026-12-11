export const workspacePath = '/workspace'
export const managementPath = '/admin2223'
export const sessionRequiredEvent = 'synsport:session-required'
export const signOutKey = 'synsport:workspace-signout'

export function isWorkspaceLocation(url: URL) {
  return /^\/workspace\/?$/.test(url.pathname) || (url.pathname === '/' && url.searchParams.has('admin'))
}

export function isManagementLocation(url: URL) {
  return url.pathname.replace(/\/$/, '') === managementPath
}

export function workspaceReturn(value: string | null) {
  if (!value?.startsWith('/') || value.startsWith('//')) return undefined
  try {
    const target = new URL(value, location.origin)
    if (target.origin === location.origin && isWorkspaceLocation(target)) {
      return workspacePath + target.search + target.hash
    }
    if (target.origin === location.origin && ['/dashboard', '/notifications', '/partners', '/facilities', '/calendar', '/tournaments', '/clubs', '/messages', '/connections', '/history', '/statistics', '/achievements', '/settings'].includes(target.pathname)) return target.pathname + target.search
    if (target.origin === location.origin && target.pathname === '/ticket') return '/ticket' + target.search
    if (target.origin === location.origin && target.pathname === '/sports') return '/sports' + target.search
    if (target.origin === location.origin && isManagementLocation(target)) return managementPath + target.search + target.hash
  } catch { /* Ignore an invalid return address. */ }
}

export function workspaceLogin() {
  const next = workspaceReturn(location.pathname + location.search + location.hash) ?? workspacePath
  return '/login?' + new URLSearchParams({ next }).toString()
}

export async function workspaceFetch(path: string, options?: RequestInit) {
  const response = await fetch(path, options)
  if (response.status === 401) window.dispatchEvent(new Event(sessionRequiredEvent))
  return response
}
