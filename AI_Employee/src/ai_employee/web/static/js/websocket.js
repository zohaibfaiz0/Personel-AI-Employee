/**
 * WebSocket client for AI Employee Dashboard.
 *
 * Handles connection, reconnection, and message routing.
 */

class DashboardWebSocket {
    /**
     * Create a new WebSocket connection.
     * @param {string} url - WebSocket URL (e.g., 'ws://localhost:8501/ws')
     */
    constructor(url) {
        this.url = url;
        this.ws = null;
        this.reconnectInterval = 3000;
        this.maxReconnectInterval = 30000;
        this.currentInterval = this.reconnectInterval;

        // Callbacks
        this.onStateUpdate = null;
        this.onActivity = null;
        this.onConnectionChange = null;

        // State
        this.connected = false;
        this.shouldReconnect = true;

        this.connect();
    }

    /**
     * Establish WebSocket connection.
     */
    connect() {
        try {
            this.ws = new WebSocket(this.url);

            this.ws.onopen = () => {
                console.log('[WS] Connected');
                this.connected = true;
                this.currentInterval = this.reconnectInterval;
                this._notifyConnectionChange(true);
            };

            this.ws.onmessage = (event) => {
                try {
                    const message = JSON.parse(event.data);
                    this._handleMessage(message);
                } catch (e) {
                    console.error('[WS] Failed to parse message:', e);
                }
            };

            this.ws.onclose = (event) => {
                console.log('[WS] Disconnected:', event.code, event.reason);
                this.connected = false;
                this._notifyConnectionChange(false);

                if (this.shouldReconnect) {
                    this._scheduleReconnect();
                }
            };

            this.ws.onerror = (error) => {
                console.error('[WS] Error:', error);
                this.connected = false;
                this._notifyConnectionChange(false);
            };
        } catch (e) {
            console.error('[WS] Failed to create WebSocket:', e);
            this._scheduleReconnect();
        }
    }

    /**
     * Handle incoming WebSocket message.
     * @param {Object} message - Parsed JSON message
     */
    _handleMessage(message) {
        switch (message.type) {
            case 'state_update':
                if (this.onStateUpdate && message.data) {
                    this.onStateUpdate(message.data);
                }
                break;

            case 'activity':
                if (this.onActivity && message.data) {
                    this.onActivity(message.data);
                }
                break;

            case 'ping':
                this.send({ type: 'pong' });
                break;

            case 'pong':
                // Keepalive response
                break;

            default:
                console.log('[WS] Unknown message type:', message.type);
        }
    }

    /**
     * Schedule reconnection attempt.
     */
    _scheduleReconnect() {
        console.log(`[WS] Reconnecting in ${this.currentInterval}ms...`);
        setTimeout(() => {
            if (this.shouldReconnect) {
                this.connect();
            }
        }, this.currentInterval);

        // Exponential backoff
        this.currentInterval = Math.min(
            this.currentInterval * 1.5,
            this.maxReconnectInterval
        );
    }

    /**
     * Send a message to the server.
     * @param {Object} data - Data to send
     */
    send(data) {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify(data));
        }
    }

    /**
     * Notify connection change callback.
     * @param {boolean} connected - Connection status
     */
    _notifyConnectionChange(connected) {
        if (this.onConnectionChange) {
            this.onConnectionChange(connected);
        }
    }

    /**
     * Close the WebSocket connection.
     */
    close() {
        this.shouldReconnect = false;
        if (this.ws) {
            this.ws.close();
        }
    }

    /**
     * Request current state from server.
     */
    requestState() {
        this.send({ type: 'get_state' });
    }
}

// Export for use in other scripts
window.DashboardWebSocket = DashboardWebSocket;
