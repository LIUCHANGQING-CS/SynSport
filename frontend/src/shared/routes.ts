export const WORKSPACE_ROUTES = [
  '/sports',
  '/dashboard',
  '/ticket',
  '/notifications',
  '/partners',
  '/facilities',
  '/calendar',
  '/tournaments',
  '/clubs',
  '/messages',
  '/history',
  '/statistics',
  '/achievements',
  '/settings',
  '/admin',
] as const

export function isWorkspacePath(pathname: string): boolean {
  return (WORKSPACE_ROUTES as readonly string[]).includes(pathname)
}
