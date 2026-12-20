import { createApp } from 'vue'
import App from './App.vue'
import AdminApp from './features/admin/AdminApp.vue'
import SportsApp from './features/sports/SportsApp.vue'
import { isManagementLocation } from './features/research/workspace/workspaceSession'
import './style.css'

const locationUrl = new URL(location.href)
const entry = ['/sports', '/dashboard', '/ticket', '/notifications', '/partners', '/facilities', '/calendar', '/tournaments', '/clubs', '/messages', '/history', '/statistics', '/achievements', '/settings'].includes(locationUrl.pathname) ? SportsApp : isManagementLocation(locationUrl) ? AdminApp : App
createApp(entry).mount('#app')
