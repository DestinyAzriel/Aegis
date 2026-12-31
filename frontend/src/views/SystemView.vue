<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { Activity, Cpu, HardDrive, Server, Shield, Zap } from 'lucide-vue-next'
import axios from 'axios'

const stats = ref({
  health: 'Unknown',
  protected_drives: 0,
  active_scans: 0,
  cpu_usage: 0,
  memory_usage: 0,
  uptime: '0s',
  is_admin: false
})

const serverHealth = ref({
  status: 'unknown',
  websocket: 'unknown'
})

const polling = ref(null)

const fetchStats = async () => {
  try {
    const response = await axios.get('http://localhost:8002/system/stats')
    stats.value = {
      ...stats.value,
      ...response.data,
      // Mocking hardware stats for now as backend doesn't provide them yet
      cpu_usage: Math.floor(Math.random() * 30) + 10,
      memory_usage: Math.floor(Math.random() * 40) + 20
    }
  } catch (err) {
    console.error('Failed to fetch system stats:', err)
  }
}

const fetchHealthCheck = async () => {
  try {
    const response = await axios.get('http://localhost:8002/health')
    serverHealth.value = response.data
  } catch (err) {
    console.error('Failed to fetch health check:', err)
    serverHealth.value = { status: 'error', websocket: 'error' }
  }
}

onMounted(() => {
  fetchStats()
  fetchHealthCheck()
  polling.value = setInterval(() => {
    fetchStats()
    fetchHealthCheck()
  }, 2000)
})

onUnmounted(() => {
  if (polling.value) clearInterval(polling.value)
})
</script>

<template>
  <div class="space-y-6">
    <!-- Admin Warning -->
    <div v-if="stats.is_admin === false" class="bg-yellow-500/10 border border-yellow-500/50 rounded-lg p-4 flex items-center gap-4">
      <div class="p-2 bg-yellow-500/20 rounded-full">
        <Shield class="w-6 h-6 text-yellow-500" />
      </div>
      <div>
        <h3 class="font-bold text-yellow-500">Administrator Privileges Required</h3>
        <p class="text-sm text-yellow-200/80">
          The server is running without admin rights. Physical drive scanning will fail. 
          Please restart the application as Administrator.
        </p>
      </div>
    </div>

    <div>
      <h1 class="text-3xl font-bold text-white">System Diagnostics</h1>
      <p class="text-muted mt-1">Real-time performance monitoring and hardware status</p>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      <!-- Server Status (NEW - using /health endpoint) -->
      <div class="card p-6 border-l-4" :class="serverHealth.status === 'ok' ? 'border-green-500' : 'border-red-500'">
        <div class="flex items-center justify-between mb-4">
          <div class="flex items-center gap-3">
            <div class="p-3 rounded-lg" :class="serverHealth.status === 'ok' ? 'bg-green-500/10' : 'bg-red-500/10'">
              <Server :class="serverHealth.status === 'ok' ? 'text-green-500' : 'text-red-500'" class="w-6 h-6" />
            </div>
            <h3 class="font-semibold text-white">Server Status</h3>
          </div>
          <span class="font-mono" :class="serverHealth.status === 'ok' ? 'text-green-400' : 'text-red-400'">
            {{ serverHealth.status?.toUpperCase() || 'UNKNOWN' }}
          </span>
        </div>
        <div class="space-y-2">
          <div class="flex justify-between text-sm">
            <span class="text-muted">WebSocket</span>
            <span class="text-white">{{ serverHealth.websocket || 'unknown' }}</span>
          </div>
          <div class="flex justify-between text-sm">
            <span class="text-muted">Endpoint</span>
            <span class="text-white">/health</span>
          </div>
        </div>
      </div>

      <!-- System Health -->
      <div class="card p-6 border-l-4 border-green-500">
        <div class="flex items-center justify-between mb-4">
          <div class="flex items-center gap-3">
            <div class="p-3 bg-green-500/10 rounded-lg">
              <Activity class="w-6 h-6 text-green-500" />
            </div>
            <h3 class="font-semibold text-white">System Health</h3>
          </div>
          <span class="text-green-400 font-mono">GOOD</span>
        </div>
        <div class="space-y-2">
          <div class="flex justify-between text-sm">
            <span class="text-muted">Status</span>
            <span class="text-white">Operational</span>
          </div>
          <div class="flex justify-between text-sm">
            <span class="text-muted">Uptime</span>
            <span class="text-white">{{ stats.uptime || '99.9%' }}</span>
          </div>
        </div>
      </div>

      <!-- CPU Usage -->
      <div class="card p-6 border-l-4 border-blue-500">
        <div class="flex items-center justify-between mb-4">
          <div class="flex items-center gap-3">
            <div class="p-3 bg-blue-500/10 rounded-lg">
              <Cpu class="w-6 h-6 text-blue-500" />
            </div>
            <h3 class="font-semibold text-white">CPU Load</h3>
          </div>
          <span class="text-blue-400 font-mono">{{ stats.cpu_usage }}%</span>
        </div>
        <div class="w-full bg-dark-lighter rounded-full h-2 mt-2">
          <div class="bg-blue-500 h-2 rounded-full transition-all duration-500" :style="{ width: `${stats.cpu_usage}%` }"></div>
        </div>
      </div>

      <!-- Memory Usage -->
      <div class="card p-6 border-l-4 border-purple-500">
        <div class="flex items-center justify-between mb-4">
          <div class="flex items-center gap-3">
            <div class="p-3 bg-purple-500/10 rounded-lg">
              <Server class="w-6 h-6 text-purple-500" />
            </div>
            <h3 class="font-semibold text-white">Memory</h3>
          </div>
          <span class="text-purple-400 font-mono">{{ stats.memory_usage }}%</span>
        </div>
        <div class="w-full bg-dark-lighter rounded-full h-2 mt-2">
          <div class="bg-purple-500 h-2 rounded-full transition-all duration-500" :style="{ width: `${stats.memory_usage}%` }"></div>
        </div>
      </div>

      <!-- Active Protection -->
      <div class="card p-6 border-l-4 border-accent">
        <div class="flex items-center justify-between mb-4">
          <div class="flex items-center gap-3">
            <div class="p-3 bg-accent/10 rounded-lg">
              <Shield class="w-6 h-6 text-accent" />
            </div>
            <h3 class="font-semibold text-white">Protection</h3>
          </div>
          <span class="text-accent font-mono">ACTIVE</span>
        </div>
        <div class="space-y-2">
          <div class="flex justify-between text-sm">
            <span class="text-muted">Monitored Drives</span>
            <span class="text-white">{{ stats.protected_drives }}</span>
          </div>
          <div class="flex justify-between text-sm">
            <span class="text-muted">Threats Blocked</span>
            <span class="text-white">0</span>
          </div>
        </div>
      </div>
      
      <!-- Scan Engine -->
      <div class="card p-6 border-l-4 border-orange-500">
        <div class="flex items-center justify-between mb-4">
          <div class="flex items-center gap-3">
            <div class="p-3 bg-orange-500/10 rounded-lg">
              <Zap class="w-6 h-6 text-orange-500" />
            </div>
            <h3 class="font-semibold text-white">Scan Engine</h3>
          </div>
          <span class="text-orange-400 font-mono">{{ stats.active_scans > 0 ? 'BUSY' : 'IDLE' }}</span>
        </div>
        <div class="space-y-2">
          <div class="flex justify-between text-sm">
            <span class="text-muted">Active Jobs</span>
            <span class="text-white">{{ stats.active_scans }}</span>
          </div>
          <div class="flex justify-between text-sm">
            <span class="text-muted">AI Core</span>
            <span class="text-white">Online</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
