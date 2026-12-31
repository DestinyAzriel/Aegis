import { createRouter, createWebHistory } from 'vue-router'
import DashboardView from '../views/DashboardView.vue'
import RecoveryView from '../views/RecoveryView.vue'

const router = createRouter({
    history: createWebHistory(),
    routes: [
        {
            path: '/',
            name: 'Dashboard',
            component: DashboardView
        },
        {
            path: '/recovery',
            name: 'Recovery',
            component: RecoveryView
        },
        {
            path: '/files',
            name: 'Files',
            component: () => import('../views/FilesView.vue')
        },
        {
            path: '/system',
            name: 'System',
            component: () => import('../views/SystemView.vue')
        },
        {
            path: '/settings',
            name: 'Settings',
            component: () => import('../views/SettingsView.vue')
        }
    ]
})

export default router
