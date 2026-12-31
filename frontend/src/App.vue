<script setup>
import Layout from './components/Layout.vue'
import { useSettings } from './composables/useSettings'

// Initialize settings (applies theme)
useSettings()
</script>

<template>
  <Layout>
    <router-view />
  </Layout>
</template>
