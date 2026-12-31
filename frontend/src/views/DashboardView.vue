<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { Activity, HardDrive, Shield, AlertTriangle } from 'lucide-vue-next'
import axios from 'axios'
import { formatDistanceToNow } from 'date-fns'

const stats = ref([
  { label: 'System Health', value: '...', icon: Activity, color: 'text-accent' },
  { label: 'Protected Drives', value: '...', icon: HardDrive, color: 'text-primary' },
  { label: 'Active Scans', value: '...', icon: Shield, color: 'text-primary' },
  { label: 'Threats Blocked', value: '0', icon: AlertTriangle, color: 'text-warning' },
])

const recentActivity = ref([])
const pollInterval = ref(null)

const fetchStats = async () => {
  try {
    const response = await axios.get('/system/stats')
    const data = response.data
    
    stats.value = [
      { label: 'System Health', value: data.health, icon: Activity, color: 'text-accent' },
      { label: 'Protected Drives', value: data.protected_drives, icon: HardDrive, color: 'text-primary' },
      { label: 'Active Scans', value: data.active_scans, icon: Shield, color: 'text-primary' },
    ]
    
    recentActivity.value = data.recent_activity
  } catch (err) {
    console.error('Failed to fetch stats:', err)
  }
}

const formatTime = (isoString) => {
  try {
    return formatDistanceToNow(new Date(isoString), { addSuffix: true })
  } catch (e) {
    return isoString
  }
}

onMounted(() => {
  fetchStats()
  pollInterval.value = setInterval(fetchStats, 30000) // Poll every 30s
})

onUnmounted(() => {
  if (pollInterval.value) clearInterval(pollInterval.value)
})
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-3xl font-bold text-white">Dashboard</h1>
      <p class="text-muted mt-1">System overview and quick stats</p>
    </div>

    <!-- Stats Grid -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
      <div v-for="stat in stats" :key="stat.label" class="card">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-muted">{{ stat.label }}</p>
            <p class="text-2xl font-bold text-white mt-1">{{ stat.value }}</p>
          </div>
          <component :is="stat.icon" class="w-8 h-8 opacity-80" :class="stat.color" />
        </div>
      </div>
    </div>

    <!-- Recent Activity -->
    <div class="card">
      <h2 class="text-lg font-semibold text-white mb-4">Recent Activity</h2>
      
      <div v-if="recentActivity.length === 0" class="text-center py-8 text-muted">
        No recent activity
      </div>
      
      <div v-else class="space-y-3">
        <div v-for="(activity, index) in recentActivity" :key="index" class="flex items-center gap-4 p-3 rounded-lg hover:bg-white/5 transition-colors">
          <div class="w-10 h-10 rounded-full bg-primary/20 flex items-center justify-center text-primary">
            <Activity class="w-5 h-5" />
          </div>
          <div class="flex-1">
            <p class="text-sm font-medium text-white">{{ activity.details }}</p>
            <p class="text-xs text-muted">{{ formatTime(activity.time) }}</p>
          </div>
          <span 
            class="text-xs font-medium px-2 py-1 rounded"
            :class="{
              'text-accent bg-accent/10': activity.status === 'completed',
              'text-warning bg-warning/10': activity.status === 'active',
              'text-red-400 bg-red-400/10': activity.status === 'failed'
            }"
          >
            {{ activity.status }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>
