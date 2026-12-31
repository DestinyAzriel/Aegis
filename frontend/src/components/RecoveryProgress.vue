<script setup>
import { ref, computed, watch } from 'vue'
import { Pause, Play, X, Activity, HardDrive, Clock, Sparkles } from 'lucide-vue-next'

const props = defineProps({
  progress: {
    type: Number,
    default: 0
  },
  filesFound: {
    type: Number,
    default: 0
  },
  estimatedTime: {
    type: Number,
    default: null
  },
  scannedSectors: {
    type: Number,
    default: 0
  },
  isScanning: {
    type: Boolean,
    default: false
  },
  recentArtifacts: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['pause', 'resume', 'cancel'])

const isPaused = ref(false)
const displayedFilesCount = ref(0)

// Animate file counter
watch(() => props.filesFound, (newVal, oldVal) => {
  const diff = newVal - oldVal
  if (diff > 0) {
    animateCounter(oldVal, newVal)
  } else {
    displayedFilesCount.value = newVal
  }
})

const animateCounter = (start, end) => {
  const duration = 500
  const steps = 20
  const increment = (end - start) / steps
  let current = start
  
  const interval = setInterval(() => {
    current += increment
    if (current >= end) {
      displayedFilesCount.value = end
      clearInterval(interval)
    } else {
      displayedFilesCount.value = Math.floor(current)
    }
  }, duration / steps)
}

const formatTime = (seconds) => {
  if (!seconds || seconds < 0) return '--:--'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins}:${secs.toString().padStart(2, '0')}`
}

const formatSectors = (sectors) => {
  if (sectors >= 1000000) return `${(sectors / 1000000).toFixed(1)}M`
  if (sectors >= 1000) return `${(sectors / 1000).toFixed(1)}K`
  return sectors.toString()
}

const scanSpeed = computed(() => {
  if (!props.scannedSectors || !props.progress || props.progress === 0) return 0
  // Rough estimate: sectors per second
  return Math.floor(props.scannedSectors / (props.progress / 100))
})

const togglePause = () => {
  isPaused.value = !isPaused.value
  if (isPaused.value) {
    emit('pause')
  } else {
    emit('resume')
  }
}
</script>

<template>
  <div class="recovery-progress">
    <!-- Progress Header -->
    <div class="progress-header">
      <div class="header-left">
        <Activity class="pulse-icon" :class="{ paused: isPaused }" />
        <div>
          <h3 class="progress-title">
            {{ isPaused ? 'Scan Paused' : 'Scanning in Progress' }}
          </h3>
          <p class="progress-subtitle">
            {{ Math.round(progress) }}% Complete
          </p>
        </div>
      </div>
      <div class="header-actions">
        <button @click="togglePause" class="action-btn" :title="isPaused ? 'Resume' : 'Pause'">
          <Pause v-if="!isPaused" :size="18" />
          <Play v-else :size="18" />
        </button>
        <button @click="emit('cancel')" class="action-btn danger" title="Cancel">
          <X :size="18" />
        </button>
      </div>
    </div>

    <!-- Progress Bar -->
    <div class="progress-bar-container">
      <div 
        class="progress-bar"
        :class="{ paused: isPaused }"
        :style="{ width: `${progress}%` }"
      >
        <div class="progress-shine"></div>
      </div>
    </div>

    <!-- Stats Grid -->
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon files">
          <Sparkles :size="20" />
        </div>
        <div class="stat-content">
          <div class="stat-value">{{ displayedFilesCount }}</div>
          <div class="stat-label">Files Found</div>
        </div>
      </div>

      <div class="stat-card">
        <div class="stat-icon time">
          <Clock :size="20" />
        </div>
        <div class="stat-content">
          <div class="stat-value">{{ formatTime(estimatedTime) }}</div>
          <div class="stat-label">Remaining</div>
        </div>
      </div>

      <div class="stat-card">
        <div class="stat-icon sectors">
          <HardDrive :size="20" />
        </div>
        <div class="stat-content">
          <div class="stat-value">{{ formatSectors(scannedSectors) }}</div>
          <div class="stat-label">Sectors Scanned</div>
        </div>
      </div>

      <div class="stat-card">
        <div class="stat-icon speed">
          <Activity :size="20" />
        </div>
        <div class="stat-content">
          <div class="stat-value">{{ formatSectors(scanSpeed) }}/s</div>
          <div class="stat-label">Scan Speed</div>
        </div>
      </div>
    </div>

    <!-- Recent Discoveries -->
    <div v-if="recentArtifacts.length > 0" class="recent-discoveries">
      <h4 class="discoveries-title">Recent Discoveries</h4>
      <div class="discoveries-list">
        <div 
          v-for="artifact in recentArtifacts.slice(0, 5)" 
          :key="artifact.id || artifact.artifact_id"
          class="discovery-item"
        >
          <div class="discovery-icon">📄</div>
          <div class="discovery-info">
            <div class="discovery-name">{{ artifact.file_name }}</div>
            <div class="discovery-type">{{ artifact.file_type || artifact.mime }}</div>
          </div>
          <div class="discovery-confidence">
            {{ Math.round((artifact.confidence || artifact.ml_confidence || 0) * 100) }}%
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.recovery-progress {
  background: linear-gradient(135deg, rgba(26, 35, 50, 0.6), rgba(35, 45, 63, 0.6));
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 24px;
}

.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.pulse-icon {
  width: 40px;
  height: 40px;
  color: #10B981;
  animation: pulse 2s ease-in-out infinite;
}

.pulse-icon.paused {
  color: #F59E0B;
  animation: none;
}

@keyframes pulse {
  0%, 100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.7;
    transform: scale(1.1);
  }
}

.progress-title {
  font-size: 18px;
  font-weight: 600;
  color: white;
  margin: 0;
}

.progress-subtitle {
  font-size: 14px;
  color: #9CA3AF;
  margin: 4px 0 0 0;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.action-btn {
  width: 36px;
  height: 36px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.action-btn:hover {
  background: rgba(255, 255, 255, 0.1);
}

.action-btn.danger:hover {
  background: rgba(239, 68, 68, 0.2);
  border-color: rgba(239, 68, 68, 0.3);
  color: #EF4444;
}

.progress-bar-container {
  height: 12px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 6px;
  overflow: hidden;
  margin-bottom: 24px;
  position: relative;
}

.progress-bar {
  height: 100%;
  background: linear-gradient(90deg, #3B82F6, #10B981);
  border-radius: 6px;
  transition: width 0.5s ease;
  position: relative;
  overflow: hidden;
}

.progress-bar.paused {
  background: linear-gradient(90deg, #F59E0B, #EF4444);
}

.progress-shine {
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.3), transparent);
  animation: shine 2s infinite;
}

@keyframes shine {
  to {
    left: 100%;
  }
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: 24px;
}

.stat-card {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 10px;
  padding: 16px;
  display: flex;
  gap: 12px;
  align-items: center;
}

.stat-icon {
  width: 40px;
  height: 40px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stat-icon.files {
  background: rgba(16, 185, 129, 0.1);
  color: #10B981;
}

.stat-icon.time {
  background: rgba(59, 130, 246, 0.1);
  color: #3B82F6;
}

.stat-icon.sectors {
  background: rgba(139, 92, 246, 0.1);
  color: #A78BFA;
}

.stat-icon.speed {
  background: rgba(245, 158, 11, 0.1);
  color: #F59E0B;
}

.stat-content {
  flex: 1;
}

.stat-value {
  font-size: 20px;
  font-weight: 700;
  color: white;
  line-height: 1;
}

.stat-label {
  font-size: 11px;
  color: #9CA3AF;
  margin-top: 4px;
}

.recent-discoveries {
  border-top: 1px solid rgba(255, 255, 255, 0.05);
  padding-top: 20px;
}

.discoveries-title {
  font-size: 14px;
  font-weight: 600;
  color: white;
  margin: 0 0 12px 0;
}

.discoveries-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.discovery-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 8px;
  animation: slideIn 0.3s ease;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateX(-10px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

.discovery-icon {
  font-size: 20px;
}

.discovery-info {
  flex: 1;
}

.discovery-name {
  font-size: 13px;
  color: white;
  font-weight: 500;
}

.discovery-type {
  font-size: 11px;
  color: #9CA3AF;
  margin-top: 2px;
}

.discovery-confidence {
  font-size: 12px;
  font-weight: 600;
  color: #10B981;
  padding: 4px 8px;
  background: rgba(16, 185, 129, 0.1);
  border-radius: 4px;
}
</style>
