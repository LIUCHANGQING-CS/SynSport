import { createApp } from 'vue'
import App from './App.vue'
import ManagementApp from './ManagementApp.vue'
import SportsApp from './SportsApp.vue'
import { isManagementLocation } from './workspaceSession'
import './style.css'

const locationUrl = new URL(location.href)
const entry = locationUrl.pathname === '/sports' ? SportsApp : isManagementLocation(locationUrl) ? ManagementApp : App
createApp(entry).mount('#app')
