<script setup>
import { computed } from 'vue'
import { CheckCircle, AlertTriangle, XCircle, HelpCircle, Activity } from 'lucide-vue-next'

const props = defineProps({
  status: {
    type: String,
    default: 'unknown', // healthy, warning, critical, unknown
    validator: (value) => ['healthy', 'warning', 'critical', 'unknown'].includes(value)
  },
  details: {
    type: String,
    default: ''
  },
  showLabel: {
    type: Boolean,
    default: true
  },
  size: {
    type: String,
    default: 'md', // sm, md, lg
    validator: (value) => ['sm', 'md', 'lg'].includes(value)
  }
})

const statusConfig = computed(() => {
  const configs = {
    healthy: {
      icon: CheckCircle,
      color: '#10B981',
      bgColor: 'rgba(16, 185, 129, 0.1)',
      borderColor: 'rgba(16, 185, 129, 0.3)',
      label: 'Healthy',
      pulse: false
    },
    warning: {
      icon: AlertTriangle,
      color: '#F59E0B',
      bgColor: 'rgba(245, 158, 11, 0.1)',
      borderColor: 'rgba(245, 158, 11, 0.3)',
      label: 'Warning',
      pulse: true
    },
    critical: {
      icon: XCircle,
      color: '#EF4444',
      bgColor: 'rgba(239, 68, 68, 0.1)',
      borderColor: 'rgba(239, 68, 68, 0.3)',
      label: 'Critical',
      pulse: true
    },
    unknown: {
      icon: HelpCircle,
      color: '#6B7280',
      bgColor: 'rgba(107, 114, 128, 0.1)',
      borderColor: 'rgba(107, 114, 128, 0.3)',
      label: 'Unknown',
      pulse: false
    }
  }
  return configs[props.status] || configs.unknown
})

const sizeConfig = computed(() => {
  const sizes = {
    sm: { icon: 14, padding: '4px 8px', fontSize: '11px' },
    md: { icon: 16, padding: '6px 12px', fontSize: '12px' },
    lg: { icon: 18, padding: '8px 16px', fontSize: '14px' }
  }
  return sizes[props.size]
})
</script>

<template>
  <div 
    class="device-health-badge"
    :class="{ 
      pulse: statusConfig.pulse,
      'label-visible': showLabel
    }"
    :style="{
      background: statusConfig.bgColor,
      borderColor: statusConfig.borderColor,
      padding: sizeConfig.padding
    }"
    :title="details || statusConfig.label"
  >
    <component 
      :is="statusConfig.icon" 
      :size="sizeConfig.icon"
      :style="{ color: statusConfig.color }"
      class="badge-icon"
    />
    <span 
      v-if="showLabel" 
      class="badge-label"
      :style="{ 
        color: statusConfig.color,
        fontSize: sizeConfig.fontSize
      }"
    >
      {{ statusConfig.label }}
    </span>
  </div>
</template>

<style scoped>
.device-health-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid;
  border-radius: 12px;
  transition: all 0.3s ease;
  cursor: help;
}

.device-health-badge:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
}

.badge-icon {
  flex-shrink: 0;
}

.badge-label {
  font-weight: 600;
  white-space: nowrap;
}

.device-health-badge.pulse .badge-icon {
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.6;
  }
}
</style>
