<script setup>
import { ref } from 'vue'
import { Settings, Save, Moon, Sun, HardDrive, Shield } from 'lucide-vue-next'
import { useSettings } from '../composables/useSettings'

const { settings, saveSettings: persistSettings } = useSettings()
const isSaving = ref(false)

const saveSettings = () => {
  isSaving.value = true
  persistSettings()
  setTimeout(() => {
    isSaving.value = false
  }, 500)
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex justify-between items-center">
      <div>
        <h1 class="text-3xl font-bold text-white">Settings</h1>
        <p class="text-muted mt-1">Configure application preferences and behavior</p>
      </div>
      <button 
        @click="saveSettings"
        class="btn btn-primary flex items-center gap-2"
        :disabled="isSaving"
      >
        <Save class="w-4 h-4" />
        {{ isSaving ? 'Saving...' : 'Save Changes' }}
      </button>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <!-- General Settings -->
      <div class="card p-6 space-y-6">
        <div class="flex items-center gap-3 mb-4">
          <div class="p-2 bg-blue-500/10 rounded-lg">
            <Settings class="w-5 h-5 text-blue-500" />
          </div>
          <h3 class="font-semibold text-white">General</h3>
        </div>
        
        <div class="space-y-4">
          <div class="flex items-center justify-between">
            <label class="text-sm text-gray-300">Theme</label>
            <div class="flex bg-dark-lighter p-1 rounded-lg">
              <button 
                @click="settings.theme = 'dark'"
                class="p-1.5 rounded-md transition-colors"
                :class="settings.theme === 'dark' ? 'bg-blue-600 text-white' : 'text-muted hover:text-white'"
              >
                <Moon class="w-4 h-4" />
              </button>
              <button 
                @click="settings.theme = 'light'"
                class="p-1.5 rounded-md transition-colors"
                :class="settings.theme === 'light' ? 'bg-blue-600 text-white' : 'text-muted hover:text-white'"
              >
                <Sun class="w-4 h-4" />
              </button>
            </div>
          </div>

          <div class="flex items-center justify-between">
            <label class="text-sm text-gray-300">Notifications</label>
            <label class="relative inline-flex items-center cursor-pointer">
              <input type="checkbox" v-model="settings.notifications" class="sr-only peer">
              <div class="w-11 h-6 bg-dark-lighter peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
            </label>
          </div>

          <div class="flex items-center justify-between">
            <label class="text-sm text-gray-300">Auto-Update</label>
            <label class="relative inline-flex items-center cursor-pointer">
              <input type="checkbox" v-model="settings.autoUpdate" class="sr-only peer">
              <div class="w-11 h-6 bg-dark-lighter peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
            </label>
          </div>
        </div>
      </div>

      <!-- Scanning Preferences -->
      <div class="card p-6 space-y-6">
        <div class="flex items-center gap-3 mb-4">
          <div class="p-2 bg-purple-500/10 rounded-lg">
            <HardDrive class="w-5 h-5 text-purple-500" />
          </div>
          <h3 class="font-semibold text-white">Scanning</h3>
        </div>
        
        <div class="space-y-4">
          <div>
            <label class="block text-sm text-gray-300 mb-2">Default Scan Mode</label>
            <select v-model="settings.scanMode" class="w-full bg-dark-lighter border border-gray-700 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-blue-500">
              <option value="quick">Quick Scan</option>
              <option value="smart">Smart Scan (Recommended)</option>
              <option value="deep">Deep Scan</option>
            </select>
          </div>

          <div>
            <label class="block text-sm text-gray-300 mb-2">Deep Scan Depth</label>
            <select v-model="settings.deepScanDepth" class="w-full bg-dark-lighter border border-gray-700 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-blue-500">
              <option value="standard">Standard</option>
              <option value="thorough">Thorough (Slower)</option>
              <option value="forensic">Forensic (Slowest)</option>
            </select>
          </div>
        </div>
      </div>

      <!-- Recovery Options -->
      <div class="card p-6 space-y-6">
        <div class="flex items-center gap-3 mb-4">
          <div class="p-2 bg-green-500/10 rounded-lg">
            <Shield class="w-5 h-5 text-green-500" />
          </div>
          <h3 class="font-semibold text-white">Recovery</h3>
        </div>
        
        <div class="space-y-4">
          <div>
            <label class="block text-sm text-gray-300 mb-2">Default Save Location</label>
            <input type="text" v-model="settings.savePath" class="w-full bg-dark-lighter border border-gray-700 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-blue-500">
          </div>
          
          <div class="p-3 bg-blue-500/10 rounded-lg border border-blue-500/20">
            <p class="text-xs text-blue-200">
              <strong>Note:</strong> Always recover files to a different drive than the one you are scanning to prevent data overwriting.
            </p>
          </div>
        </div>
      </div>
    </div>

    <!-- Advanced Section (NEW - using /cluster/status and /metrics) -->
    <div class="card p-6 space-y-6 mt-6">
      <div class="flex items-center gap-3 mb-4">
        <div class="p-2 bg-purple-500/10 rounded-lg">
          <Server class="w-5 h-5 text-purple-500" />
        </div>
        <h3 class="font-semibold text-white">Advanced</h3>
      </div>
      
      <div class="space-y-4">
        <div class="p-4 bg-dark-lighter rounded-lg border border-gray-700">
          <div class="flex items-center justify-between mb-2">
            <span class="text-sm font-medium text-white">Cluster Status</span>
            <a 
              href="http://localhost:8002/cluster/status" 
              target="_blank"
              class="text-xs text-blue-400 hover:text-blue-300"
            >
              View Endpoint →
            </a>
          </div>
          <p class="text-xs text-gray-400">
            Monitor multi-node clustering status (enterprise feature)
          </p>
        </div>

        <div class="p-4 bg-dark-lighter rounded-lg border border-gray-700">
          <div class="flex items-center justify-between mb-2">
            <span class="text-sm font-medium text-white">Prometheus Metrics</span>
            <a 
              href="http://localhost:8002/metrics" 
              target="_blank"
              class="text-xs text-blue-400 hover:text-blue-300"
            >
              View Endpoint →
            </a>
          </div>
          <p class="text-xs text-gray-400">
            Export metrics for Prometheus/Grafana monitoring
          </p>
        </div>

        <div class="p-3 bg-yellow-500/10 rounded-lg border border-yellow-500/20">
          <p class="text-xs text-yellow-200">
            <strong>Note:</strong> These are advanced enterprise features. Cluster status requires multi-node setup. Metrics are for external monitoring tools.
          </p>
        </div>
      </div>
    </div>
  </div>
</template>
