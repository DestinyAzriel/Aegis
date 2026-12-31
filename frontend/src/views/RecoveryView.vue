<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRecovery } from '../composables/useRecovery'
import { HardDrive, RefreshCw, AlertCircle, CheckCircle, File } from 'lucide-vue-next'
import ScanModeSelector from '../components/ScanModeSelector.vue'
import RecoveryProgress from '../components/RecoveryProgress.vue'
import DeviceHealthBadge from '../components/DeviceHealthBadge.vue'
import PartitionVisualizer from '../components/PartitionVisualizer.vue'

const { 
  fetchDevices, 
  fetchPartitionMap, 
  fetchImages,
  startScan, 
  getJobStatus,
  cancelJob,
  loading, 
  error 
} = useRecovery()

const devices = ref([])
const images = ref([])
const selectedDevice = ref(null)
const selectedImage = ref(null)
const selectedPartition = ref(null)
const isScanning = ref(false)
const scanProgress = ref(0)
const filesFound = ref(0)
const estimatedTime = ref(null)
const scannedSectors = ref(0)
const currentJob = ref(null)
const recentArtifacts = ref([])
const selectedPreset = ref('deep')
const sourceMode = ref('device') // 'device' or 'image'
const customImagePath = ref('./images')

// Scan presets (will be loaded from backend in production)
const scanPresets = ref([
  {
    id: 'quick',
    name: 'Quick Scan',
    description: 'Fast scan for common file types',
    icon: '⚡',
    file_types: ['jpeg', 'png', 'pdf', 'docx'],
    ai_enabled: false,
    deep_scan: false
  },
  {
    id: 'deep',
    name: 'Deep Scan',
    description: 'Thorough analysis of all sectors',
    icon: '🔬',
    file_types: 'all',
    ai_enabled: true,
    deep_scan: true
  },
  {
    id: 'photo',
    name: 'Photo Recovery',
    description: 'Images and graphics only',
    icon: '📷',
    file_types: ['jpeg', 'png', 'raw', 'cr2'],
    ai_enabled: true,
    deep_scan: true
  },
  {
    id: 'document',
    name: 'Document Recovery',
    description: 'Office files and PDFs',
    icon: '📄',
    file_types: ['pdf', 'docx', 'xlsx'],
    ai_enabled: false,
    deep_scan: true
  }
])

const loadDevices = async () => {
  try {
    const deviceData = await fetchDevices()
    
    // Enrich with partition data
    devices.value = await Promise.all(deviceData.map(async (device) => {
      let partitions = []
      let healthStatus = 'unknown'
      
      try {
        const partMap = await fetchPartitionMap(device.device_id)
        partitions = partMap.partitions || []
        
        // Determine health based on partition data
        if (partitions.length > 0) {
          const hasRecovery = partitions.some(p => p.type?.includes('Recovery'))
          healthStatus = hasRecovery ? 'warning' : 'healthy'
        }
      } catch (err) {
        console.log('Could not fetch partitions for', device.device_id)
      }
      
      return {
        ...device,
        partitions,
        healthStatus
      }
    }))
    
    if (devices.value.length > 0 && !selectedDevice.value) {
      selectedDevice.value = devices.value[0]
    }
  } catch (err) {
    console.error('Failed to load devices:', err)
  }
}

const loadImages = async () => {
  try {
    images.value = await fetchImages(customImagePath.value)
    if (images.value.length > 0 && !selectedImage.value) {
      selectedImage.value = images.value[0]
    }
  } catch (err) {
    console.error('Failed to load images:', err)
  }
}

const formatSize = (bytes) => {
  if (!bytes) return '0 B'
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(1024))
  return `${(bytes / Math.pow(1024, i)).toFixed(2)} ${sizes[i]}`
}

const handleStartScan = async () => {
  if (isScanning.value) return
  
  const source = sourceMode.value === 'device' ? selectedDevice.value?.path : selectedImage.value?.path
  if (!source) return
  
  isScanning.value = true
  scanProgress.value = 0
  filesFound.value = 0
  recentArtifacts.value = []
  
  try {
    const job = await startScan({
      source: source,
      mode: selectedPreset.value,
      aiEnabled: true
    })
    
    currentJob.value = job
    
    // Store session ID for FilesView
    if (job.session_id) {
      localStorage.setItem('lastSessionId', job.session_id)
    }
    
    // Poll job status
    pollJobProgress(job.job_id)
  } catch (err) {
    console.error('Failed to start scan:', err)
    isScanning.value = false
  }
}

const pollJobProgress = async (jobId) => {
  const poll = async () => {
    if (!isScanning.value) return
    
    try {
      const status = await getJobStatus(jobId)
      
      scanProgress.value = status.progress || 0
      filesFound.value = status.artifacts_found || 0
      scannedSectors.value = status.scanned_sectors || 0
      
      // Calculate ETA (rough estimate)
      if (status.progress > 0 && status.progress < 100) {
        const elapsed = Date.now() - (currentJob.value?.startTime || Date.now())
        const totalEstimated = (elapsed / status.progress) * 100
        estimatedTime.value = Math.max(0, (totalEstimated - elapsed) / 1000)
      }
      
      if (status.state === 'completed') {
        isScanning.value = false
        console.log('Scan completed!')
        // Redirect to files view
        import('../router').then(router => {
          router.default.push('/files')
        }).catch(err => {
            // Fallback if dynamic import fails or router not available directly
             window.location.href = '/files'
        })
      } else if (status.state === 'failed' || status.state === 'cancelled') {
        isScanning.value = false
        const errorMsg = status.errors && status.errors.length > 0 ? status.errors[0] : 'Scan failed'
        alert(`Scan Failed: ${errorMsg}\n\nIf scanning a physical drive, please ensure you are running the server as Administrator.`)
        console.error('Scan failed or cancelled', status.errors)
      } else {
        setTimeout(poll, 2000)
      }
    } catch (err) {
      console.error('Failed to poll job status:', err)
      setTimeout(poll, 2000)
    }
  }
  
  currentJob.value = { ...currentJob.value, startTime: Date.now() }
  poll()
}

const handleCancelScan = async () => {
  if (currentJob.value?.job_id) {
    try {
      await cancelJob(currentJob.value.job_id)
      isScanning.value = false
    } catch (err) {
      console.error('Failed to cancel job:', err)
    }
  }
}

import axios from 'axios'

const isAdmin = ref(true)

const checkAdminStatus = async () => {
  try {
    const response = await axios.get('http://localhost:8002/system/stats')
    if (response.data && typeof response.data.is_admin !== 'undefined') {
      isAdmin.value = response.data.is_admin
    }
  } catch (err) {
    console.error('Failed to check admin status:', err)
  }
}

onMounted(() => {
  loadDevices()
  loadImages()
  checkAdminStatus()
})
</script>

<template>
  <div class="recovery-view">
    <!-- Header -->
    <div class="header">
      <div>
        <h1 class="title">Data Recovery</h1>
        <p class="subtitle">Scan and recover lost files from your devices</p>
      </div>
      <button 
        @click="loadDevices" 
        :disabled="loading"
        class="refresh-btn"
      >
        <RefreshCw :class="{ 'animate-spin': loading }" :size="16" />
        Refresh Drives
      </button>
    </div>

    <!-- Connection Status -->
    <div v-if="error" class="alert error">
      <AlertCircle :size="16" />
      {{ error }}
    </div>

    <!-- Main Content -->
    <div class="content-grid">
      <!-- Device List -->
      <div class="devices-section">
        <div class="section-header">
          <h2 class="section-title">Select Source</h2>
          <div class="source-toggle">
            <button 
              class="toggle-btn" 
              :class="{ active: sourceMode === 'device' }"
              @click="sourceMode = 'device'"
            >
              Physical Drive
            </button>
            <button 
              class="toggle-btn" 
              :class="{ active: sourceMode === 'image' }"
              @click="sourceMode = 'image'"
            >
              Disk Image
            </button>
          </div>
        </div>
        
        <!-- Physical Devices Mode -->
        <div v-if="sourceMode === 'device'">
          <div v-if="loading && devices.length === 0" class="loading-state">
            <RefreshCw class="spinner" :size="32" />
            <p>Loading devices...</p>
          </div>
          
          <div v-else-if="devices.length === 0" class="empty-state">
            <HardDrive :size="48" />
            <p>No devices detected</p>
          </div>
          
          <div v-else class="devices-list">
            <div
              v-for="device in devices"
              :key="device.device_id"
              class="device-card"
              :class="{ selected: selectedDevice?.device_id === device.device_id }"
              @click="selectedDevice = device"
            >
              <div class="device-header">
                <div class="device-icon">
                  <HardDrive :size="24" />
                </div>
                <div class="device-info">
                  <div class="device-name">{{ device.model || device.device_id }}</div>
                  <div class="device-size">{{ formatSize(device.size_bytes) }}</div>
                </div>
                <DeviceHealthBadge 
                  :status="device.healthStatus" 
                  :show-label="false"
                  size="sm"
                />
              </div>
              
              <!-- Partition Visualizer -->
              <PartitionVisualizer
                v-if="device.partitions && device.partitions.length > 0"
                :partitions="device.partitions"
                :selected-partition="selectedPartition"
                :interactive="false"
                @select="selectedPartition = $event"
              />
            </div>
          </div>
        </div>

        <!-- Disk Images Mode -->
        <div v-else>
          <div class="image-path-input">
            <input 
              v-model="customImagePath" 
              @change="loadImages"
              placeholder="Enter folder path (e.g., ./images)"
              class="path-input"
            />
            <button @click="loadImages" class="btn-secondary">
              Load
            </button>
          </div>

          <div v-if="images.length === 0" class="empty-state">
            <File :size="48" />
            <p>No disk images found in this folder</p>
          </div>

          <div v-else class="devices-list">
            <div
              v-for="img in images"
              :key="img.path"
              class="device-card"
              :class="{ selected: selectedImage?.path === img.path }"
              @click="selectedImage = img"
            >
              <div class="device-header">
                <div class="device-icon">
                  <File :size="24" />
                </div>
                <div class="device-info">
                  <div class="device-name">{{ img.name }}</div>
                  <div class="device-size">{{ formatSize(img.size_bytes) }}</div>
                </div>
                <div class="file-ext">{{ img.extension }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Scan Control -->
      <div class="scan-section">
        <div v-if="!selectedDevice" class="placeholder">
          <HardDrive :size="48" class="placeholder-icon" />
          <p>Select a drive to begin recovery</p>
        </div>
        
        <div v-else-if="isScanning" class="scan-active">
          <RecoveryProgress
            :progress="scanProgress"
            :files-found="filesFound"
            :estimated-time="estimatedTime"
            :scanned-sectors="scannedSectors"
            :is-scanning="isScanning"
            :recent-artifacts="recentArtifacts"
            @cancel="handleCancelScan"
          />
        </div>
        
        <div v-else class="scan-setup">
          <h2 class="section-title">Scan Configuration</h2>
          
          <!-- Device Info -->
          <div class="device-details">
            <div class="detail-row">
              <span class="detail-label">Device</span>
              <span class="detail-value">{{ selectedDevice.device_id }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Path</span>
              <span class="detail-value mono">{{ selectedDevice.path }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Size</span>
              <span class="detail-value">{{ formatSize(selectedDevice.size_bytes) }}</span>
            </div>
            <div v-if="selectedDevice.partitions" class="detail-row">
              <span class="detail-label">Partitions</span>
              <span class="detail-value">{{ selectedDevice.partitions.length }}</span>
            </div>
          </div>
          
          <!-- Scan Mode Selector -->
          <ScanModeSelector
            v-model="selectedPreset"
            :presets="scanPresets"
            :disabled="isScanning"
          />
          
          <!-- Admin Warning -->
          <div v-if="sourceMode === 'device' && !isAdmin" class="bg-yellow-500/10 border border-yellow-500/50 rounded-lg p-4 flex items-center gap-3">
            <AlertCircle class="w-5 h-5 text-yellow-500 flex-shrink-0" />
            <p class="text-sm text-yellow-200/80 m-0">
              <strong>Admin Rights Needed:</strong> Scanning physical drives requires Administrator privileges. Please restart the app as Admin.
            </p>
          </div>
          
          <!-- Start Button -->
          <button 
            @click="handleStartScan"
            class="start-btn"
            :disabled="isScanning"
          >
            Start Recovery Scan
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.recovery-view {
  padding: 24px;
  min-height: 100vh;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.title {
  font-size: 28px;
  font-weight: bold;
  color: white;
  margin: 0;
}

.subtitle {
  color: #9CA3AF;
  margin: 4px 0 0 0;
}

.refresh-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  cursor: pointer;
  transition: all 0.2s;
}

.refresh-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.1);
}

.refresh-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.animate-spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.alert {
  padding: 12px 16px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
  font-size: 14px;
}

.alert.error {
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.2);
  color: #EF4444;
}

.content-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}

.section-title {
  font-size: 18px;
  font-weight: 600;
  color: white;
  margin: 0 0 16px 0;
}

.devices-section {
  display: flex;
  flex-direction: column;
}

.loading-state,
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 48px;
  background: rgba(26, 35, 50, 0.3);
  border: 1px dashed rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  color: #9CA3AF;
  text-align: center;
}

.spinner {
  animation: spin 1s linear infinite;
  margin-bottom: 16px;
  color: #3B82F6;
}

.devices-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.device-card {
  padding: 20px;
  background: rgba(26, 35, 50, 0.6);
  border: 2px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s;
}

.device-card:hover {
  border-color: rgba(59, 130, 246, 0.3);
  transform: translateY(-2px);
}

.device-card.selected {
  border-color: #3B82F6;
  background: rgba(59, 130, 246, 0.05);
}

.device-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.device-icon {
  width: 48px;
  height: 48px;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9CA3AF;
}

.device-card.selected .device-icon {
  background: rgba(59, 130, 246, 0.1);
  color: #3B82F6;
}

.device-info {
  flex: 1;
}

.device-name {
  font-size: 16px;
  font-weight: 600;
  color: white;
}

.device-size {
  font-size: 14px;
  color: #3B82F6;
  margin-top: 2px;
}

.scan-section {
  display: flex;
  flex-direction: column;
}

.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
  background: rgba(26, 35, 50, 0.3);
  border: 1px dashed rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  text-align: center;
}

.placeholder-icon {
  color: rgba(156, 163, 175, 0.2);
  margin-bottom: 16px;
}

.placeholder p {
  color: #9CA3AF;
  margin: 0;
}

.scan-active,
.scan-setup {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.device-details {
  padding: 16px;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 8px;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
}

.detail-row:last-child {
  border-bottom: none;
}

.detail-label {
  font-size: 14px;
  color: #9CA3AF;
}

.detail-value {
  font-size: 14px;
  color: white;
  font-weight: 500;
}

.mono {
  font-family: 'Courier New', monospace;
  font-size: 12px;
}

.start-btn {
  padding: 14px 24px;
  background: linear-gradient(135deg, #3B82F6, #2563EB);
  border: none;
  border-radius: 8px;
  color: white;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.start-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(59, 130, 246, 0.3);
}

.start-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Responsive */
@media (max-width: 1024px) {
  .content-grid {
    grid-template-columns: 1fr;
  }
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.source-toggle {
  display: flex;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 8px;
  padding: 4px;
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.toggle-btn {
  padding: 6px 12px;
  background: transparent;
  border: none;
  border-radius: 6px;
  color: #9CA3AF;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
}

.toggle-btn.active {
  background: rgba(59, 130, 246, 0.2);
  color: #3B82F6;
}

.image-path-input {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.path-input {
  flex: 1;
  padding: 10px 12px;
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  font-size: 14px;
}

.btn-secondary {
  padding: 8px 16px;
  background: rgba(255, 255, 255, 0.1);
  border: none;
  border-radius: 8px;
  color: white;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-secondary:hover {
  background: rgba(255, 255, 255, 0.15);
}

.file-ext {
  padding: 4px 8px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 4px;
  font-size: 12px;
  color: #9CA3AF;
  font-family: monospace;
}
</style>
