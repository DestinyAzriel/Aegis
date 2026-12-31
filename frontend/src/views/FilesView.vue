<script setup>
import { ref, onMounted } from 'vue'
import { useRecovery } from '../composables/useRecovery'
import FilePreviewModal from '../components/FilePreviewModal.vue'
import RecoveryExecutor from '../components/RecoveryExecutor.vue'
import { FileText, Download } from 'lucide-vue-next'

const { getSessionManifest, recoverArtifacts, loading, error } = useRecovery()

const artifacts = ref([])
const selectedArtifact = ref(null)
const showPreviewModal = ref(false)
const sessionId = ref(null)

// Pagination state
const currentPage = ref(1)
const pageSize = ref(50)
const totalItems = ref(0)
const hasMore = ref(false)
const loadingMore = ref(false)

// Try to load from localStorage or URL params
onMounted(async () => {
  // Check for session ID in localStorage (set by RecoveryView after scan)
  const storedSessionId = localStorage.getItem('lastSessionId')
  if (storedSessionId) {
    sessionId.value = storedSessionId
    await loadArtifacts(storedSessionId, true)
  }
})

const loadArtifacts = async (sid, reset = false) => {
  if (reset) {
    currentPage.value = 1
    artifacts.value = []
  }

  try {
    if (currentPage.value === 1) {
      loading.value = true
    } else {
      loadingMore.value = true
    }

    const manifest = await getSessionManifest(sid, currentPage.value, pageSize.value)
    
    if (manifest.pagination) {
      totalItems.value = manifest.pagination.total_items
      const newArtifacts = manifest.artifacts || []
      
      if (reset) {
        artifacts.value = newArtifacts
      } else {
        artifacts.value = [...artifacts.value, ...newArtifacts]
      }
      
      hasMore.value = artifacts.value.length < totalItems.value
    } else {
      // Fallback for non-paginated response
      artifacts.value = manifest.artifacts || []
      hasMore.value = false
    }
  } catch (err) {
    console.error('Failed to load artifacts:', err)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

const handleLoadMore = async () => {
  if (!hasMore.value || loadingMore.value) return
  currentPage.value++
  await loadArtifacts(sessionId.value)
}

const openPreview = (artifact) => {
  selectedArtifact.value = artifact
  showPreviewModal.value = true
}

const closePreview = () => {
  showPreviewModal.value = false
  selectedArtifact.value = null
}

const handleRecover = async (config) => {
  if (!sessionId.value) return
  
  try {
    const result = await recoverArtifacts(
      sessionId.value, 
      Array.from(config.artifacts), 
      config.outputDirectory
    )
    
    alert(`Recovery Complete!\nSuccessfully recovered ${result.recovered_count} files to:\n${result.output_dir}`)
    
    if (result.errors && result.errors.length > 0) {
      console.warn('Recovery errors:', result.errors)
      alert(`Warning: ${result.errors.length} files failed to recover. Check console for details.`)
    }
  } catch (err) {
    console.error('Recovery failed:', err)
    alert('Recovery failed: ' + (err.response?.data?.detail || err.message))
  }
}

const handleRecoverSingle = async (artifact) => {
  // For single file recovery from modal, we can either download it or save it
  // Since we don't have an output dir picker in the modal, we'll use the download endpoint
  // which triggers a browser download
  try {
    const link = document.createElement('a')
    link.href = `http://localhost:8002/artifact/${sessionId.value}/${artifact.artifact_id}/content`
    link.download = artifact.file_name
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    closePreview()
  } catch (err) {
    console.error('Download failed:', err)
    alert('Download failed')
  }
}
</script>

<template>
  <div class="files-view">
    <!-- Header -->
    <div class="header">
      <div>
        <h1 class="title">Recovered Files</h1>
        <p class="subtitle">Browse and manage recovered data</p>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="loading && currentPage === 1" class="loading-state">
      <div class="spinner"></div>
      <p>Loading artifacts...</p>
    </div>

    <!-- Error State -->
    <div v-else-if="error" class="error-state">
      <p>{{ error }}</p>
    </div>

    <!-- Empty State -->
    <div v-else-if="artifacts.length === 0" class="empty-state">
      <FileText class="empty-icon" />
      <p class="empty-text">No recovered files yet</p>
      <p class="empty-hint">Start a recovery scan to find deleted files</p>
      <router-link to="/recovery" class="start-scan-btn">
        Start Recovery Scan
      </router-link>
    </div>

    <!-- Recovery Executor -->
    <RecoveryExecutor
      v-else
      :artifacts="artifacts"
      :session-id="sessionId"
      :has-more="hasMore"
      :loading-more="loadingMore"
      @recover="handleRecover"
      @load-more="handleLoadMore"
    />

    <!-- File Preview Modal -->
    <FilePreviewModal
      :show="showPreviewModal"
      :artifact="selectedArtifact"
      @close="closePreview"
      @recover="handleRecoverSingle"
    />
  </div>
</template>

<style scoped>
.files-view {
  padding: 24px;
  min-height: 100vh;
}

.header {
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

.loading-state,
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
  text-align: center;
  color: #9CA3AF;
}

.spinner {
  width: 48px;
  height: 48px;
  border: 4px solid rgba(59, 130, 246, 0.2);
  border-top-color: #3B82F6;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 16px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-state {
  color: #EF4444;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
  text-align: center;
  background: rgba(26, 35, 50, 0.3);
  border: 1px dashed rgba(255, 255, 255, 0.1);
  border-radius: 12px;
}

.empty-icon {
  width: 64px;
  height: 64px;
  color: rgba(156, 163, 175, 0.3);
  margin-bottom: 16px;
}

.empty-text {
  font-size: 18px;
  color: #9CA3AF;
  margin: 0 0 8px 0;
}

.empty-hint {
  font-size: 14px;
  color: #6B7280;
  margin: 0 0 24px 0;
}

.start-scan-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 12px 24px;
  background: linear-gradient(135deg, #3B82F6, #2563EB);
  color: white;
  text-decoration: none;
  border-radius: 8px;
  font-weight: 600;
  transition: all 0.2s;
}

.start-scan-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(59, 130, 246, 0.3);
}
</style>
