import { createApp } from 'vue'
import { isManagementLocation } from './features/research/workspace/workspaceSession'
import { isWorkspacePath } from './shared/routes'
import './style.css'

const locationUrl = new URL(location.href)
const entry = isWorkspacePath(locationUrl.pathname)
  ? import('./features/sports/SportsApp.vue')
  : isManagementLocation(locationUrl)
    ? import('./features/research/workspace/ManagementApp.vue')
    : import('./App.vue')
entry.then(({ default: component }) => createApp(component).mount('#app'))
