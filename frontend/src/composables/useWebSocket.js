import { ref, onMounted, onUnmounted } from 'vue'

export function useWebSocket(url) {
    const ws = ref(null)
    const isConnected = ref(false)
    const lastMessage = ref(null)
    const reconnectAttempts = ref(0)
    const maxReconnectAttempts = 5

    const connect = () => {
        try {
            ws.value = new WebSocket(url)

            ws.value.onopen = () => {
                console.log('WebSocket connected')
                isConnected.value = true
                reconnectAttempts.value = 0
            }

            ws.value.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data)
                    lastMessage.value = data
                } catch (err) {
                    console.error('Failed to parse WebSocket message:', err)
                }
            }

            ws.value.onerror = (error) => {
                console.error('WebSocket error:', error)
            }

            ws.value.onclose = () => {
                console.log('WebSocket disconnected')
                isConnected.value = false

                // Attempt to reconnect
                if (reconnectAttempts.value < maxReconnectAttempts) {
                    reconnectAttempts.value++
                    console.log(`Reconnecting... Attempt ${reconnectAttempts.value}`)
                    setTimeout(connect, 2000 * reconnectAttempts.value)
                }
            }
        } catch (err) {
            console.error('Failed to create WebSocket:', err)
        }
    }

    const disconnect = () => {
        if (ws.value) {
            ws.value.close()
            ws.value = null
        }
    }

    const send = (data) => {
        if (ws.value && isConnected.value) {
            ws.value.send(typeof data === 'string' ? data : JSON.stringify(data))
        }
    }

    onMounted(() => {
        connect()
    })

    onUnmounted(() => {
        disconnect()
    })

    return {
        isConnected,
        lastMessage,
        send,
        reconnect: connect
    }
}
