<script setup>
import { computed } from 'vue'

const props = defineProps({
  partitions: {
    type: Array,
    default: () => []
  },
  selectedPartition: {
    type: Number,
    default: null
  },
  interactive: {
    type: Boolean,
    default: true
  }
})

const emit = defineEmits(['select'])

const getPartitionColor = (type) => {
  const typeStr = type?.toLowerCase() || ''
  
  if (typeStr.includes('efi') || typeStr.includes('system')) return '#3B82F6'
  if (typeStr.includes('recovery')) return '#F59E0B'
  if (typeStr.includes('ntfs') || typeStr.includes('basic')) return '#10B981'
  if (typeStr.includes('fat')) return '#8B5CF6'
  if (typeStr.includes('linux') || typeStr.includes('ext')) return '#EC4899'
  if (typeStr.includes('swap')) return '#6B7280'
  
  return '#9CA3AF'
}

const getPartitionLabel = (partition) => {
  if (partition.name) return partition.name
  if (partition.label) return partition.label
  return partition.type || 'Unknown'
}

const totalSize = computed(() => {
  return props.partitions.reduce((sum, p) => sum + (p.size_sectors || 0), 0)
})

const getPartitionWidth = (partition) => {
  if (totalSize.value === 0) return 0
  return ((partition.size_sectors || 0) / totalSize.value) * 100
}

const selectPartition = (index) => {
  if (props.interactive) {
    emit('select', index)
  }
}
</script>

<template>
  <div class="partition-visualizer">
    <div v-if="partitions.length === 0" class="empty-state">
      <p>No partition information available</p>
    </div>
    
    <div v-else class="partition-container">
      <!-- Partition Map -->
      <div class="partition-map">
        <div
          v-for="(partition, index) in partitions"
          :key="index"
          class="partition-segment"
          :class="{ 
            selected: selectedPartition === index,
            interactive: interactive
          }"
          :style="{
            width: `${getPartitionWidth(partition)}%`,
            background: getPartitionColor(partition.type),
            minWidth: '20px'
          }"
          @click="selectPartition(index)"
          :title="`${getPartitionLabel(partition)} - ${partition.size_human || 'Unknown size'}`"
        >
          <div class="partition-overlay"></div>
        </div>
      </div>

      <!-- Partition Legend -->
      <div class="partition-legend">
        <div
          v-for="(partition, index) in partitions"
          :key="index"
          class="legend-item"
          :class="{ selected: selectedPartition === index }"
          @click="selectPartition(index)"
        >
          <div 
            class="legend-color"
            :style="{ background: getPartitionColor(partition.type) }"
          ></div>
          <div class="legend-info">
            <div class="legend-label">
              <span class="legend-index">{{ index + 1 }}</span>
              {{ getPartitionLabel(partition) }}
            </div>
            <div class="legend-details">
              <span class="legend-size">{{ partition.size_human || 'Unknown' }}</span>
              <span v-if="partition.bootable" class="bootable-badge">Bootable</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.partition-visualizer {
  width: 100%;
}

.empty-state {
  padding: 40px;
  text-align: center;
  color: #6B7280;
  background: rgba(0, 0, 0, 0.2);
  border-radius: 8px;
  border: 1px dashed rgba(255, 255, 255, 0.1);
}

.partition-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.partition-map {
  display: flex;
  height: 48px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
}

.partition-segment {
  position: relative;
  transition: all 0.3s ease;
  cursor: default;
}

.partition-segment.interactive {
  cursor: pointer;
}

.partition-segment.interactive:hover {
  filter: brightness(1.2);
  transform: scaleY(1.1);
  z-index: 1;
}

.partition-segment.selected {
  filter: brightness(1.3);
  transform: scaleY(1.15);
  z-index: 2;
  box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.5);
}

.partition-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.1), transparent);
  pointer-events: none;
}

.partition-legend {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 8px;
  transition: all 0.2s ease;
  cursor: pointer;
}

.legend-item:hover {
  background: rgba(255, 255, 255, 0.05);
  border-color: rgba(255, 255, 255, 0.1);
}

.legend-item.selected {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.2);
}

.legend-color {
  width: 12px;
  height: 12px;
  border-radius: 3px;
  flex-shrink: 0;
  box-shadow: 0 0 8px currentColor;
}

.legend-info {
  flex: 1;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.legend-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: white;
  font-weight: 500;
}

.legend-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  color: #9CA3AF;
}

.legend-details {
  display: flex;
  align-items: center;
  gap: 8px;
}

.legend-size {
  font-size: 12px;
  color: #9CA3AF;
  font-family: 'Courier New', monospace;
}

.bootable-badge {
  font-size: 10px;
  padding: 2px 6px;
  background: rgba(59, 130, 246, 0.2);
  color: #60A5FA;
  border-radius: 4px;
  font-weight: 600;
}

/* Responsive */
@media (max-width: 640px) {
  .partition-map {
    height: 36px;
  }
  
  .legend-info {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
}
</style>
