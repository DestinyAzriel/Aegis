<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { format } from 'date-fns'

const currentTime = ref(new Date())
const timer = ref(null)

onMounted(() => {
  timer.value = setInterval(() => {
    currentTime.value = new Date()
  }, 1000)
})

onUnmounted(() => {
  if (timer.value) clearInterval(timer.value)
})
</script>

<template>
  <footer class="footer">
    <div class="footer-content">
      <div class="copyright">
        &copy; {{ new Date().getFullYear() }} Aegis AI Data Recovery. All rights reserved.
      </div>
      <div class="clock">
        {{ format(currentTime, 'PPpp') }}
      </div>
    </div>
  </footer>
</template>

<style scoped>
.footer {
  margin-top: auto;
  padding: 1rem 1.5rem;
  background: rgba(0, 0, 0, 0.2);
  border-top: 1px solid rgba(255, 255, 255, 0.05);
  backdrop-filter: blur(10px);
}

.footer-content {
  max-width: 80rem; /* 7xl */
  margin: 0 auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #9CA3AF; /* text-muted */
  font-size: 0.875rem; /* text-sm */
}

.clock {
  font-family: monospace;
  color: #3B82F6; /* primary */
}
</style>
