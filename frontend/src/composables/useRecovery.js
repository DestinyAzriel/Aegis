import { ref } from 'vue'
import axios from 'axios'

// Configure axios base URL
const API_BASE_URL = 'http://localhost:8002'

axios.defaults.baseURL = API_BASE_URL

export function useRecovery() {
    const loading = ref(false)
    const error = ref(null)

    /**
     * Fetch all available devices
     */
    const fetchDevices = async () => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.get('/devices')
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to fetch devices'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Fetch partition map for a specific device
     */
    const fetchPartitionMap = async (deviceId) => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.get(`/device/${deviceId}/partition_map`)
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to fetch partition map'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Start a recovery scan
     */
    const startScan = async (config) => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.post('/start_scan', {
                source: config.source,
                mode: config.mode || 'deep',
                chunk_size: config.chunkSize || 1048576,
                out_dir: config.outDir || './recovered',
                ai_enabled: config.aiEnabled !== false,
                policy: config.policy || 'default'
            })
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to start scan'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Get job status
     */
    const getJobStatus = async (jobId) => {
        try {
            const response = await axios.get(`/job/${jobId}`)
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to get job status'
            throw err
        }
    }

    /**
     * Cancel a running job
     */
    const cancelJob = async (jobId) => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.post(`/job/${jobId}/cancel`)
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to cancel job'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Get session manifest (recovered artifacts)
     */
    const getSessionManifest = async (sessionId, page = 1, pageSize = 50) => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.get(`/session/${sessionId}/manifest`, {
                params: { page, page_size: pageSize }
            })
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to get session manifest'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Read raw device data (for hex view)
     */
    const readDeviceData = async (deviceId, offset = 0, length = 512) => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.get(`/device/${deviceId}/read`, {
                params: { offset, length }
            })
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to read device data'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Poll job status until completion
     */
    const pollJobStatus = async (jobId, onProgress, interval = 2000) => {
        return new Promise((resolve, reject) => {
            const poll = async () => {
                try {
                    const status = await getJobStatus(jobId)

                    if (onProgress) {
                        onProgress(status)
                    }

                    if (status.state === 'completed') {
                        resolve(status)
                    } else if (status.state === 'failed' || status.state === 'cancelled') {
                        reject(new Error(`Job ${status.state}`))
                    } else {
                        setTimeout(poll, interval)
                    }
                } catch (err) {
                    reject(err)
                }
            }

            poll()
        })
    }

    /**
     * Get artifact preview
     */
    const getArtifactPreview = async (sessionId, artifactId) => {
        try {
            const response = await axios.get(`/artifact/${sessionId}/${artifactId}/preview`)
            return response.data
        } catch (err) {
            console.error('Failed to get preview:', err)
            return { type: 'error', content: 'Preview unavailable' }
        }
    }

    /**
     * Get artifact content (download)
     */
    const getArtifactContent = async (sessionId, artifactId) => {
        try {
            const response = await axios.get(`/artifact/${sessionId}/${artifactId}/content`, {
                responseType: 'blob'
            })
            return response.data
        } catch (err) {
            console.error('Failed to get content:', err)
            throw err
        }
    }

    /**
     * Fetch disk images
     */
    const fetchImages = async (path = './images') => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.get('/images', { params: { path } })
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to fetch images'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Recover specific artifacts
     */
    const recoverArtifacts = async (sessionId, artifactIds, outputDir) => {
        loading.value = true
        error.value = null
        try {
            const response = await axios.post(`/session/${sessionId}/recover`, {
                artifact_ids: artifactIds,
                output_dir: outputDir
            })
            return response.data
        } catch (err) {
            error.value = err.response?.data?.detail || 'Failed to recover artifacts'
            throw err
        } finally {
            loading.value = false
        }
    }

    /**
     * Clear error
     */
    const clearError = () => {
        error.value = null
    }

    return {
        loading,
        error,
        fetchDevices,
        fetchPartitionMap,
        startScan,
        getJobStatus,
        cancelJob,
        getSessionManifest,
        readDeviceData,
        pollJobStatus,
        getArtifactPreview,
        getArtifactContent,
        recoverArtifacts,
        fetchImages,
        clearError
    }
}
