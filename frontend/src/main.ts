import { createApp } from 'vue'
import App from './App.vue'
import SportsApp from './features/sports/SportsApp.vue'
import AdminApp from './features/admin/AdminApp.vue'
import { isManagementLocation } from './features/research/workspace/workspaceSession'
import './style.css'

const locationUrl = new URL(location.href)
const sportsRoutes = ['/sports', '/dashboard', '/ticket', '/notifications', '/partners', '/facilities', '/calendar', '/tournaments', '/clubs', '/messages', '/connections', '/history', '/statistics', '/achievements', '/settings']
const entry = isManagementLocation(locationUrl) ? AdminApp
  : sportsRoutes.includes(locationUrl.pathname) ? SportsApp : App
createApp(entry).mount('#app')
