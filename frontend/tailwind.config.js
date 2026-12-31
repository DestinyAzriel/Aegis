/** @type {import('tailwindcss').Config} */
export default {
    content: [
        "./index.html",
        "./src/**/*.{vue,js,ts,jsx,tsx}",
    ],
    theme: {
        extend: {
            colors: {
                // Professional Dark Theme
                background: '#0A0E1A',
                surface: '#1A2332',
                'surface-light': '#232D3F',
                primary: '#3B82F6',
                'primary-dark': '#2563EB',
                accent: '#10B981',
                warning: '#F59E0B',
                danger: '#EF4444',
                muted: '#9CA3AF',
                'text-primary': '#F9FAFB',
                'text-secondary': '#D1D5DB',
            },
            fontFamily: {
                sans: ['Inter', 'system-ui', 'sans-serif'],
                mono: ['JetBrains Mono', 'Consolas', 'monospace'],
            },
            boxShadow: {
                'glow-blue': '0 0 20px rgba(59, 130, 246, 0.3)',
                'glow-green': '0 0 20px rgba(16, 185, 129, 0.3)',
            },
        },
    },
    plugins: [],
}
