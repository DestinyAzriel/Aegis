<script setup>
import { ref, computed } from 'vue'
import { Zap, Microscope, Camera, FileText, Film, Music, HardDrive, Sparkles } from 'lucide-vue-next'

const props = defineProps({
  presets: {
    type: Array,
    default: () => []
  },
  modelValue: {
    type: String,
    default: 'deep'
  },
  disabled: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:modelValue'])

const iconMap = {
  '⚡': Zap,
  '🔬': Microscope,
  '📷': Camera,
  '📄': FileText,
  '🎬': Film,
  '🎵': Music,
  '💾': HardDrive
}

const getIcon = (iconEmoji) => {
  return iconMap[iconEmoji] || Sparkles
}

const selectPreset = (presetId) => {
  if (!props.disabled) {
    emit('update:modelValue', presetId)
  }
}

const getEstimatedTime = (preset) => {
  if (preset.id === 'quick') return '~5 min'
  if (preset.id === 'deep') return '~30 min'
  if (preset.id === 'all') return '~45 min'
  return '~15 min'
}

const getFileTypeCount = (preset) => {
  if (preset.file_types === 'all') return 'All file types'
  if (Array.isArray(preset.file_types)) {
    return `${preset.file_types.length} file types`
  }
  return 'Multiple types'
}
</script>

<template>
  <div class="scan-mode-selector">
    <h3 class="selector-title">Select Recovery Mode</h3>
    <div class="presets-grid">
      <div
        v-for="preset in presets"
        :key="preset.id"
        class="preset-card"
        :class="{ 
          active: modelValue === preset.id,
          disabled: disabled
        }"
        @click="selectPreset(preset.id)"
      >
        <!-- Icon -->
        <div class="preset-icon-container">
          <component 
            :is="getIcon(preset.icon)" 
            class="preset-icon"
            :class="{ active: modelValue === preset.id }"
          />
        </div>

        <!-- Content -->
        <div class="preset-content">
          <h4 class="preset-name">{{ preset.name }}</h4>
          <p class="preset-description">{{ preset.description }}</p>
          
          <!-- Features -->
          <div class="preset-features">
            <div class="feature-badge">
              <span class="feature-icon">📁</span>
              {{ getFileTypeCount(preset) }}
            </div>
            <div v-if="preset.ai_enabled" class="feature-badge ai-badge">
              <span class="feature-icon">🤖</span>
              AI Enhanced
            </div>
            <div v-if="preset.deep_scan" class="feature-badge deep-badge">
              <span class="feature-icon">🔍</span>
              Deep Scan
            </div>
          </div>

          <!-- Estimated Time -->
          <div class="preset-time">
            <span class="time-icon">⏱️</span>
            {{ getEstimatedTime(preset) }}
          </div>
        </div>

        <!-- Selection Indicator -->
        <div v-if="modelValue === preset.id" class="selection-indicator">
          <div class="check-icon">✓</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.scan-mode-selector {
  width: 100%;
}

.selector-title {
  font-size: 18px;
  font-weight: 600;
  color: white;
  margin: 0 0 16px 0;
}

.presets-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.preset-card {
  position: relative;
  background: linear-gradient(135deg, rgba(26, 35, 50, 0.6), rgba(35, 45, 63, 0.6));
  border: 2px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.3s ease;
  overflow: hidden;
}

.preset-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.05), rgba(16, 185, 129, 0.05));
  opacity: 0;
  transition: opacity 0.3s ease;
}

.preset-card:hover::before {
  opacity: 1;
}

.preset-card:hover {
  border-color: rgba(59, 130, 246, 0.3);
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
}

.preset-card.active {
  border-color: #3B82F6;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.1), rgba(16, 185, 129, 0.05));
}

.preset-card.active::before {
  opacity: 1;
}

.preset-card.disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.preset-card.disabled:hover {
  transform: none;
  border-color: rgba(255, 255, 255, 0.1);
}

.preset-icon-container {
  width: 56px;
  height: 56px;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
  transition: all 0.3s ease;
}

.preset-card:hover .preset-icon-container {
  background: rgba(59, 130, 246, 0.1);
  transform: scale(1.1);
}

.preset-card.active .preset-icon-container {
  background: rgba(59, 130, 246, 0.2);
}

.preset-icon {
  width: 28px;
  height: 28px;
  color: #9CA3AF;
  transition: color 0.3s ease;
}

.preset-card:hover .preset-icon,
.preset-icon.active {
  color: #3B82F6;
}

.preset-content {
  position: relative;
  z-index: 1;
}

.preset-name {
  font-size: 18px;
  font-weight: 600;
  color: white;
  margin: 0 0 8px 0;
}

.preset-description {
  font-size: 14px;
  color: #9CA3AF;
  margin: 0 0 16px 0;
  line-height: 1.5;
}

.preset-features {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.feature-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  font-size: 11px;
  color: #9CA3AF;
  font-weight: 500;
}

.ai-badge {
  background: rgba(139, 92, 246, 0.1);
  border-color: rgba(139, 92, 246, 0.3);
  color: #A78BFA;
}

.deep-badge {
  background: rgba(59, 130, 246, 0.1);
  border-color: rgba(59, 130, 246, 0.3);
  color: #60A5FA;
}

.feature-icon {
  font-size: 12px;
}

.preset-time {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #6B7280;
  font-weight: 500;
}

.time-icon {
  font-size: 14px;
}

.selection-indicator {
  position: absolute;
  top: 12px;
  right: 12px;
  width: 28px;
  height: 28px;
  background: linear-gradient(135deg, #3B82F6, #2563EB);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  animation: scaleIn 0.3s ease;
}

.check-icon {
  color: white;
  font-size: 16px;
  font-weight: bold;
}

@keyframes scaleIn {
  from {
    transform: scale(0);
  }
  to {
    transform: scale(1);
  }
}

/* Responsive */
@media (max-width: 768px) {
  .presets-grid {
    grid-template-columns: 1fr;
  }
}
</style>
