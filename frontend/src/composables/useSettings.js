import { ref, watch } from 'vue'

const settings = ref({
    theme: 'dark',
    autoUpdate: true,
    scanMode: 'smart',
    deepScanDepth: 'standard',
    savePath: 'C:\\RecoveredData',
    notifications: true
})

// Load settings from localStorage
const loadSettings = () => {
    const stored = localStorage.getItem('aegis_settings')
    if (stored) {
        try {
            const parsed = JSON.parse(stored)
            settings.value = { ...settings.value, ...parsed }
        } catch (e) {
            console.error('Failed to parse settings', e)
        }
    }
    applyTheme()
}

// Save settings to localStorage
const saveSettings = () => {
    localStorage.setItem('aegis_settings', JSON.stringify(settings.value))
    applyTheme()
    // Show success feedback (could be a toast in a real app)
    console.log('Settings saved')
}

// Apply theme to document
const applyTheme = () => {
    if (settings.value.theme === 'dark') {
        document.documentElement.classList.add('dark')
        document.documentElement.style.colorScheme = 'dark'
    } else {
        document.documentElement.classList.remove('dark')
        document.documentElement.style.colorScheme = 'light'
    }
}

// Initialize
loadSettings()

export function useSettings() {
    return {
        settings,
        saveSettings,
        loadSettings
    }
}
