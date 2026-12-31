<script setup>
import Sidebar from './Sidebar.vue'
import Header from './Header.vue'
import Footer from './Footer.vue'
</script>

<template>
  <div class="min-h-screen bg-background flex flex-col">
    <Sidebar />
    <Header />
    
    <main class="ml-64 mt-16 p-6 flex-1">
      <div class="max-w-7xl mx-auto animate-fade-in h-full">
        <slot />
      </div>
    </main>
    
    <div class="ml-64">
      <Footer />
    </div>
  </div>
</template>
