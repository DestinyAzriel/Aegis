<script setup>
import { ref, computed, watch } from 'vue'
import { 
  X, FileText, Image, Video, Music, File, 
  Download, AlertCircle, CheckCircle, Loader 
} from 'lucide-vue-next'
import { useRecovery } from '../composables/useRecovery'

const props = defineProps({
  show: {
    type: Boolean,
    default: false
  },
  artifact: {
    type: Object,
    default: null
  },
  sessionId: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['close', 'recover'])

const { getArtifactPreview } = useRecovery()
const previewData = ref(null)
const loadingPreview = ref(false)

// Reset preview when artifact changes
watch(() => props.artifact, async (newArtifact) => {
  if (newArtifact && props.show) {
    await loadPreview()
  } else {
    previewData.value = null
  }
})

// Load preview when modal opens
watch(() => props.show, async (isOpen) => {
  if (isOpen && props.artifact) {
    await loadPreview()
  }
})

const loadPreview = async () => {
  if (!props.artifact || !props.sessionId) return
  
  loadingPreview.value = true
  try {
    previewData.value = await getArtifactPreview(props.sessionId, props.artifact.artifact_id)
  } catch (err) {
    console.error('Preview load failed:', err)
    previewData.value = { type: 'error', content: 'Failed to load preview' }
  } finally {
    loadingPreview.value = false
  }
}

const fileIcon = computed(() => {
  if (!props.artifact) return File
  const type = (props.artifact.mime || props.artifact.file_type || '').toLowerCase()
  
  if (type.includes('image')) return Image
  if (type.includes('video')) return Video
  if (type.includes('audio')) return Music
  if (type.includes('text') || type.includes('document')) return FileText
  return File
})

const formatSize = (bytes) => {
  if (!bytes) return '0 B'
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(1024))
  return `${(bytes / Math.pow(1024, i)).toFixed(2)} ${sizes[i]}`
}

const confidenceColor = computed(() => {
  const score = props.artifact?.ml_confidence || 0
  if (score >= 0.8) return '#10B981' // Green
  if (score >= 0.5) return '#F59E0B' // Amber
  return '#EF4444' // Red
})

const confidenceLabel = computed(() => {
  const score = props.artifact?.ml_confidence || 0
  if (score >= 0.8) return 'High Confidence'
  if (score >= 0.5) return 'Medium Confidence'
  return 'Low Confidence'
})
</script>

<template>
  <Transition name="modal">
    <div v-if="show" class="modal-overlay" @click.self="$emit('close')">
      <div class="modal-content">
        <!-- Header -->
        <div class="modal-header">
          <div class="file-info">
            <component :is="fileIcon" class="header-icon" />
            <div class="header-text">
              <h3 class="file-name">{{ artifact?.file_name }}</h3>
              <div class="file-meta">
                <span class="file-type">{{ artifact?.mime || 'Unknown Type' }}</span>
                <span class="separator">•</span>
                <span class="file-size">{{ formatSize(artifact?.size_bytes) }}</span>
              </div>
            </div>
          </div>
          <button class="close-btn" @click="$emit('close')">
            <X :size="20" />
          </button>
        </div>

        <!-- Preview Area -->
        <div class="preview-area">
          <div v-if="loadingPreview" class="preview-loading">
            <Loader class="animate-spin" :size="32" />
            <p>Generating preview...</p>
          </div>
          
          <div v-else-if="previewData?.type === 'image'" class="image-preview">
            <img :src="previewData.content" alt="File Preview" />
          </div>
          
          <div v-else-if="previewData?.type === 'text'" class="text-preview">
            <pre>{{ previewData.content }}</pre>
          </div>
          
          <div v-else-if="previewData?.type === 'hex'" class="hex-preview">
            <pre>{{ previewData.content }}</pre>
          </div>
          
          <div v-else class="no-preview">
            <div class="no-preview-icon">
              <component :is="fileIcon" :size="48" />
            </div>
            <p>{{ previewData?.content || 'Preview not available for this file type' }}</p>
          </div>
        </div>

        <!-- Details -->
        <div class="details-section">
          <h3 class="section-title">File Details</h3>
          
          <!-- Confidence Score -->
          <div class="detail-card confidence-card">
            <div class="confidence-header">
              <span class="detail-label">Recovery Confidence</span>
              <span 
                class="confidence-badge"
                :style="{ color: confidenceColor }"
              >
                {{ confidenceLabel }}
              </span>
            </div>
            <div class="confidence-bar-container">
              <div 
                class="confidence-bar"
                :style="{ 
                  width: `${(artifact?.ml_confidence || 0) * 100}%`,
                  background: confidenceColor
                }"
              ></div>
            </div>
            <div class="confidence-value">
              {{ Math.round((artifact?.ml_confidence || 0) * 100) }}%
            </div>
          </div>

          <!-- File Info -->
          <div class="detail-card">
            <div class="detail-row">
              <span class="detail-label">Size</span>
              <span class="detail-value">{{ formatSize(artifact?.size_bytes) }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Type</span>
              <span class="detail-value">{{ artifact?.mime || 'Unknown' }}</span>
            </div>
            <div v-if="artifact?.artifact_id" class="detail-row">
              <span class="detail-label">Artifact ID</span>
              <span class="detail-value mono">{{ artifact.artifact_id }}</span>
            </div>
            <div v-if="artifact?.recovery_score" class="detail-row">
              <span class="detail-label">Recovery Score</span>
              <span class="detail-value">{{ artifact.recovery_score }}/100</span>
            </div>
          </div>
        </div>

        <!-- Footer Actions -->
        <div class="modal-footer">
          <button @click="$emit('close')" class="btn btn-secondary">
            Close
          </button>
          <a 
            v-if="artifact"
            :href="`http://localhost:8002/artifact/${sessionId}/${artifact.artifact_id}/content`" 
            :download="artifact.file_name"
            class="btn btn-primary"
            style="text-decoration: none;"
          >
            <Download :size="16" />
            Recover File
          </a>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.8);
  backdrop-filter: blur(8px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal-content {
  background: linear-gradient(135deg, rgba(26, 35, 50, 0.95), rgba(35, 45, 63, 0.95));
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 16px;
  max-width: 900px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
}

.modal-header {
  padding: 24px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.file-info {
  display: flex;
  gap: 16px;
  align-items: center;
}

.header-icon {
  width: 48px;
  height: 48px;
  color: #3B82F6;
  padding: 12px;
  background: rgba(59, 130, 246, 0.1);
  border-radius: 12px;
}

.header-text {
  display: flex;
  flex-direction: column;
}

.file-name {
  font-size: 20px;
  font-weight: 600;
  color: white;
  margin: 0;
}

.file-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
}

.file-type {
  font-size: 14px;
  color: #9CA3AF;
}

.separator {
  color: #4B5563;
}

.file-size {
  font-size: 14px;
  color: #9CA3AF;
  font-family: 'JetBrains Mono', monospace;
}

.close-btn {
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  padding: 8px;
  color: white;
  cursor: pointer;
  transition: all 0.2s;
}

.close-btn:hover {
  background: rgba(255, 255, 255, 0.1);
}

.preview-area {
  background: rgba(0, 0, 0, 0.2);
  min-height: 300px;
  max-height: 400px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
  overflow: auto;
  position: relative;
}

.preview-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  color: #9CA3AF;
}

.image-preview img {
  max-width: 100%;
  max-height: 400px;
  object-fit: contain;
}

.text-preview, .hex-preview {
  width: 100%;
  height: 100%;
  padding: 24px;
  overflow: auto;
}

.text-preview pre, .hex-preview pre {
  color: #D1D5DB;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  white-space: pre-wrap;
  margin: 0;
}

.no-preview {
  text-align: center;
  color: #6B7280;
}

.no-preview-icon {
  color: rgba(255, 255, 255, 0.1);
  margin-bottom: 16px;
}

.details-section {
  padding: 24px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  overflow-y: auto;
}

.section-title {
  grid-column: 1 / -1;
  font-size: 16px;
  font-weight: 600;
  color: white;
  margin: 0;
}

.detail-card {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 12px;
  padding: 16px;
}

.confidence-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.detail-label {
  font-size: 13px;
  color: #9CA3AF;
}

.confidence-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 4px 8px;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 100px;
}

.confidence-bar-container {
  height: 6px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 3px;
  overflow: hidden;
  margin-bottom: 8px;
}

.confidence-bar {
  height: 100%;
  border-radius: 3px;
  transition: width 0.5s ease;
}

.confidence-value {
  text-align: right;
  font-size: 14px;
  font-weight: 600;
  color: white;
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

.detail-value {
  color: white;
  font-size: 14px;
}

.detail-value.mono {
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
}

.modal-footer {
  padding: 24px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

.btn {
  padding: 10px 20px;
  border-radius: 8px;
  font-weight: 500;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  gap: 8px;
}

.btn-secondary {
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  color: white;
}

.btn-secondary:hover {
  background: rgba(255, 255, 255, 0.1);
}

.btn-primary {
  background: #3B82F6;
  border: none;
  color: white;
}

.btn-primary:hover {
  background: #2563EB;
}

.animate-spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* Scrollbar styling */
::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
}

::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.1);
  border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.2);
}
</style>
