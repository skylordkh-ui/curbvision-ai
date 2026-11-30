// Clock updater
function updateClock() {
    const now = new Date();
    document.getElementById('clock').textContent = now.toTimeString().split(' ')[0];
}
setInterval(updateClock, 1000);
updateClock();

// WebSocket connection for live telemetry & frame updates
const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const wsUrl = `${wsProtocol}//${window.location.host}/ws`;
let socket = null;

function connectWebSocket() {
    socket = new WebSocket(wsUrl);
    const indicator = document.getElementById('ws-indicator');

    socket.onopen = () => {
        indicator.textContent = 'WEBSOCKET ONLINE';
        indicator.className = 'status-chip connected';
    };

    socket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            
            // Update live video image if image payload present
            if (data.image) {
                const img = document.getElementById('live-stream');
                if (img) img.src = data.image;
            }

            // Update telemetry metrics
            if (data.telemetry) {
                const t = data.telemetry;
                document.getElementById('metric-legal').textContent = t.legal_count || 0;
                document.getElementById('metric-grace').textContent = t.grace_count || 0;
                document.getElementById('metric-violation').textContent = t.violation_count || 0;
                document.getElementById('metric-moving').textContent = t.moving_count || 0;

                // Update vehicle rows table
                const tbody = document.getElementById('vehicle-rows');
                if (t.active_vehicles && t.active_vehicles.length > 0) {
                    tbody.innerHTML = t.active_vehicles.map(v => {
                        let statusClass = 'moving';
                        if (v.status.includes('LEGAL')) statusClass = 'legal';
                        else if (v.status.includes('GRACE')) statusClass = 'grace';
                        else if (v.status.includes('VIOLATION')) statusClass = 'violation';

                        return `
                            <tr>
                                <td>#${v.track_id}</td>
                                <td>${v.zone ? v.zone.toUpperCase() : 'LANE'}</td>
                                <td><span class="badge-status ${statusClass}">${v.status}</span></td>
                                <td>${v.dwell_time > 0 ? v.dwell_time.toFixed(1) + 's' : '-'}</td>
                            </tr>
                        `;
                    }).join('');
                } else {
                    tbody.innerHTML = `<tr><td colspan="4" class="empty-state">No vehicles in frame</td></tr>`;
                }
            }
        } catch (e) {
            console.error('Error parsing WebSocket frame', e);
        }
    };

    socket.onclose = () => {
        indicator.textContent = 'RECONNECTING...';
        indicator.className = 'status-chip disconnected';
        setTimeout(connectWebSocket, 2000);
    };

    socket.onerror = () => {
        socket.close();
    };
}

connectWebSocket();
