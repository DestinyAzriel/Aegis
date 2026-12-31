<script setup>
import { Search, Bell, User } from 'lucide-vue-next'
</script>

<template>
  <header class="h-16 bg-surface border-b border-white/5 fixed top-0 left-64 right-0 z-10 flex items-center justify-between px-6">
    <!-- Search Bar -->
    <div class="flex-1 max-w-xl">
      <div class="relative">
        <Search class="w-5 h-5 absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          type="text"
          placeholder="Search files, devices, or commands..."
          class="w-full pl-10 pr-4 py-2 bg-surface-light border border-white/10 rounded-lg text-sm text-white placeholder-muted focus:outline-none focus:border-primary transition-colors"
        />
      </div>
    </div>
    
    <!-- Actions -->
    <div class="flex items-center gap-4">
      <button class="relative p-2 hover:bg-white/5 rounded-lg transition-colors">
        <Bell class="w-5 h-5 text-muted" />
        <span class="absolute top-1 right-1 w-2 h-2 bg-danger rounded-full"></span>
      </button>
      <button class="flex items-center gap-2 p-2 hover:bg-white/5 rounded-lg transition-colors">
        <div class="w-8 h-8 rounded-full bg-gradient-to-br from-primary to-accent flex items-center justify-center">
          <User class="w-4 h-4 text-white" />
        </div>
      </button>
    </div>
  </header>
</template>
