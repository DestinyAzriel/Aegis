<script setup>
import { Home, HardDrive, FileText, Activity, Settings, Shield } from 'lucide-vue-next'
import { useRoute } from 'vue-router'

const route = useRoute()

const navItems = [
  { name: 'Dashboard', path: '/', icon: Home },
  { name: 'Recovery', path: '/recovery', icon: HardDrive },
  { name: 'Files', path: '/files', icon: FileText },
  { name: 'System', path: '/system', icon: Activity },
  { name: 'Settings', path: '/settings', icon: Settings },
]
</script>

<template>
  <aside class="w-64 bg-surface border-r border-white/5 flex flex-col h-screen fixed left-0 top-0 z-20 shadow-glow-blue">
    <!-- Logo -->
    <div class="p-6 flex items-center gap-3 border-b border-white/5">
      <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-primary to-accent flex items-center justify-center shadow-glow-blue">
        <Shield class="w-6 h-6 text-white" />
      </div>
      <div>
        <h1 class="text-xl font-bold text-gradient">Aegis AI</h1>
        <p class="text-xs text-muted">Data Recovery</p>
      </div>
    </div>
    
    <!-- Navigation -->
    <nav class="flex-1 px-4 py-6 space-y-2">
      <router-link
        v-for="item in navItems"
        :key="item.path"
        :to="item.path"
        class="flex items-center gap-3 px-4 py-3 rounded-lg text-muted hover:text-white hover:bg-white/5 transition-all group"
        :class="{ 'bg-primary/10 text-primary hover:bg-primary/20': route.path === item.path }"
      >
        <component :is="item.icon" class="w-5 h-5 group-hover:scale-110 transition-transform" />
        <span class="font-medium">{{ item.name }}</span>
      </router-link>
    </nav>
    
    <!-- System Status -->
    <div class="p-4 border-t border-white/5">
      <div class="bg-surface-light rounded-lg p-4">
        <div class="flex items-center justify-between mb-2">
          <span class="text-xs font-medium text-muted">System Status</span>
          <span class="w-2 h-2 rounded-full bg-accent shadow-glow-green"></span>
        </div>
        <div class="text-sm font-medium text-white">All Systems Operational</div>
      </div>
    </div>
  </aside>
</template>
