import { createApp } from 'vue'
import App from './App.vue'
import SportsApp from './SportsApp.vue'
import AdminApp from './AdminApp.vue'
import { isManagementLocation } from './workspaceSession'
import './style.css'

const locationUrl = new URL(location.href)
const entry = isManagementLocation(locationUrl) ? AdminApp
  : locationUrl.pathname === '/sports' ? SportsApp : App
createApp(entry).mount('#app')
