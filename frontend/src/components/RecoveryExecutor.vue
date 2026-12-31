<script setup>
import { ref, computed } from 'vue'
import { Download, FolderOpen, CheckSquare, Square, Filter, Grid, List, Search } from 'lucide-vue-next'

const props = defineProps({
  artifacts: {
    type: Array,
    default: () => []
  },
  sessionId: {
    type: String,
    default: null
  },
  hasMore: {
    type: Boolean,
    default: false
  },
  loadingMore: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['recover'])

const selectedArtifacts = ref(new Set())
const outputDirectory = ref('')
const viewMode = ref('grid') // grid or list
const searchQuery = ref('')
const filterType = ref('all')
const sortBy = ref('name') // name, size, confidence, type

const filteredArtifacts = computed(() => {
  let filtered = [...props.artifacts]
  
  // Search filter
  if (searchQuery.value) {
    const query = searchQuery.value.toLowerCase()
    filtered = filtered.filter(a => 
      a.file_name?.toLowerCase().includes(query) ||
      a.mime?.toLowerCase().includes(query)
    )
  }
  
  // Type filter
  if (filterType.value !== 'all') {
    filtered = filtered.filter(a => {
      const type = (a.mime || a.file_type || '').toLowerCase()
      return type.includes(filterType.value)
    })
  }
  
  // Sort
  filtered.sort((a, b) => {
    switch (sortBy.value) {
      case 'name':
        return (a.file_name || '').localeCompare(b.file_name || '')
      case 'size':
        return (b.size_bytes || 0) - (a.size_bytes || 0)
      case 'confidence':
        return (b.ml_confidence || 0) - (a.ml_confidence || 0)
      case 'type':
        return (a.mime || '').localeCompare(b.mime || '')
      default:
        return 0
    }
  })
  
  return filtered
})

const allSelected = computed(() => {
  return filteredArtifacts.value.length > 0 && 
         filteredArtifacts.value.every(a => selectedArtifacts.value.has(a.artifact_id))
})

const toggleSelectAll = () => {
  if (allSelected.value) {
    selectedArtifacts.value.clear()
  } else {
    filteredArtifacts.value.forEach(a => selectedArtifacts.value.add(a.artifact_id))
  }
}

const toggleArtifact = (artifactId) => {
  if (selectedArtifacts.value.has(artifactId)) {
    selectedArtifacts.value.delete(artifactId)
  } else {
    selectedArtifacts.value.add(artifactId)
  }
}

const selectOutputDirectory = () => {
  // In a real implementation, this would open a directory picker dialog
  // For now, we'll use a simple prompt
  const dir = prompt('Enter output directory path:', outputDirectory.value || './recovered')
  if (dir) {
    outputDirectory.value = dir
  }
}

const startRecovery = () => {
  if (selectedArtifacts.value.size === 0) {
    alert('Please select at least one file to recover')
    return
  }
  
  if (!outputDirectory.value) {
    alert('Please select an output directory')
    return
  }
  
  const selected = props.artifacts.filter(a => selectedArtifacts.value.has(a.artifact_id))
  emit('recover', {
    artifacts: selected,
    outputDirectory: outputDirectory.value,
    sessionId: props.sessionId
  })
}

const formatSize = (bytes) => {
  if (!bytes) return '0 B'
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(1024))
  return `${(bytes / Math.pow(1024, i)).toFixed(2)} ${sizes[i]}`
}

const getFileIcon = (type) => {
  const typeStr = type?.toLowerCase() || ''
  if (typeStr.includes('image')) return '🖼️'
  if (typeStr.includes('video')) return '🎬'
  if (typeStr.includes('audio')) return '🎵'
  if (typeStr.includes('pdf')) return '📕'
  if (typeStr.includes('doc')) return '📄'
  if (typeStr.includes('zip') || typeStr.includes('archive')) return '📦'
  return '📄'
}
</script>

<template>
  <div class="recovery-executor">
    <!-- Toolbar -->
    <div class="toolbar">
      <div class="toolbar-left">
        <button 
          @click="toggleSelectAll" 
          class="toolbar-btn"
          :title="allSelected ? 'Deselect All' : 'Select All'"
        >
          <component :is="allSelected ? CheckSquare : Square" :size="18" />
          {{ allSelected ? 'Deselect All' : 'Select All' }}
        </button>
        
        <div class="selected-count">
          {{ selectedArtifacts.size }} of {{ artifacts.length }} selected
        </div>
      </div>
      
      <div class="toolbar-right">
        <!-- Search -->
        <div class="search-box">
          <Search :size="16" class="search-icon" />
          <input 
            v-model="searchQuery"
            type="text"
            placeholder="Search files..."
            class="search-input"
          />
        </div>
        
        <!-- Filter -->
        <select v-model="filterType" class="filter-select">
          <option value="all">All Types</option>
          <option value="image">Images</option>
          <option value="video">Videos</option>
          <option value="audio">Audio</option>
          <option value="document">Documents</option>
        </select>
        
        <!-- Sort -->
        <select v-model="sortBy" class="filter-select">
          <option value="name">Sort by Name</option>
          <option value="size">Sort by Size</option>
          <option value="confidence">Sort by Confidence</option>
          <option value="type">Sort by Type</option>
        </select>
        
        <!-- View Mode -->
        <div class="view-toggle">
          <button 
            @click="viewMode = 'grid'" 
            class="view-btn"
            :class="{ active: viewMode === 'grid' }"
          >
            <Grid :size="18" />
          </button>
          <button 
            @click="viewMode = 'list'" 
            class="view-btn"
            :class="{ active: viewMode === 'list' }"
          >
            <List :size="18" />
          </button>
        </div>
      </div>
    </div>

    <!-- Files Grid/List -->
    <div class="files-container">
      <div v-if="filteredArtifacts.length === 0" class="empty-state">
        <p>No files found</p>
      </div>
      
      <div :class="viewMode === 'grid' ? 'files-grid' : 'files-list'">
        <div
          v-for="artifact in filteredArtifacts"
          :key="artifact.artifact_id"
          class="file-item"
          :class="{ selected: selectedArtifacts.has(artifact.artifact_id) }"
          @click="toggleArtifact(artifact.artifact_id)"
        >
          <div class="file-checkbox">
            <component 
              :is="selectedArtifacts.has(artifact.artifact_id) ? CheckSquare : Square" 
              :size="20"
              :class="{ checked: selectedArtifacts.has(artifact.artifact_id) }"
            />
          </div>
          
          <div class="file-icon">{{ getFileIcon(artifact.mime) }}</div>
          
          <div class="file-info">
            <div class="file-name">{{ artifact.file_name }}</div>
            <div class="file-meta">
              <span class="file-type">{{ artifact.mime || 'Unknown' }}</span>
              <span class="file-size">{{ formatSize(artifact.size_bytes) }}</span>
              <span 
                class="file-confidence"
                :style="{ 
                  color: artifact.ml_confidence >= 0.8 ? '#10B981' : 
                         artifact.ml_confidence >= 0.6 ? '#3B82F6' : '#F59E0B'
                }"
              >
                {{ Math.round((artifact.ml_confidence || 0) * 100) }}%
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- Load More -->
      <div v-if="hasMore" class="load-more-container">
        <button 
          @click="$emit('load-more')" 
          class="load-more-btn"
          :disabled="loadingMore"
        >
          {{ loadingMore ? 'Loading...' : 'Load More Files' }}
        </button>
      </div>
    </div>

    <!-- Recovery Panel -->
    <div class="recovery-panel">
      <div class="panel-content">
        <div class="output-selector">
          <label class="panel-label">Output Directory</label>
          <div class="directory-input">
            <input 
              v-model="outputDirectory"
              type="text"
              placeholder="Select output directory..."
              class="directory-field"
              readonly
            />
            <button @click="selectOutputDirectory" class="browse-btn">
              <FolderOpen :size="18" />
              Browse
            </button>
          </div>
        </div>
        
        <button 
          @click="startRecovery"
          class="recover-btn"
          :disabled="selectedArtifacts.size === 0 || !outputDirectory"
        >
          <Download :size="18" />
          Recover {{ selectedArtifacts.size }} File{{ selectedArtifacts.size !== 1 ? 's' : '' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.recovery-executor {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 16px;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: rgba(26, 35, 50, 0.6);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  gap: 16px;
  flex-wrap: wrap;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.toolbar-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
}

.toolbar-btn:hover {
  background: rgba(255, 255, 255, 0.1);
}

.selected-count {
  font-size: 14px;
  color: #9CA3AF;
  font-weight: 500;
}

.search-box {
  position: relative;
  display: flex;
  align-items: center;
}

.search-icon {
  position: absolute;
  left: 12px;
  color: #9CA3AF;
}

.search-input {
  padding: 8px 12px 8px 36px;
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  font-size: 14px;
  width: 200px;
}

.search-input::placeholder {
  color: #6B7280;
}

.filter-select {
  padding: 8px 12px;
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  font-size: 14px;
  cursor: pointer;
}

.view-toggle {
  display: flex;
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  overflow: hidden;
}

.view-btn {
  padding: 8px 12px;
  background: transparent;
  border: none;
  color: #9CA3AF;
  cursor: pointer;
}

.panel-content {
  display: flex;
  gap: 16px;
  align-items: flex-end;
}

.output-selector {
  flex: 1;
}

.panel-label {
  display: block;
  font-size: 14px;
  color: #9CA3AF;
  margin-bottom: 8px;
  font-weight: 500;
}

.directory-input {
  display: flex;
  gap: 8px;
}

.directory-field {
  flex: 1;
  padding: 10px 12px;
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  font-size: 14px;
}

.browse-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  color: white;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.browse-btn:hover {
  background: rgba(255, 255, 255, 0.1);
}

.recover-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 24px;
  background: linear-gradient(135deg, #3B82F6, #2563EB);
  border: none;
  border-radius: 8px;
  color: white;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.recover-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(59, 130, 246, 0.3);
}

.recover-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
