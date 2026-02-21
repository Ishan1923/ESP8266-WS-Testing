// Real-time Monitoring Dashboard

let autoRefresh = true;
let refreshInterval = 2000; // 2 seconds
let latencyHistory = [];
let queueHistory = [];
let charts = {};

// Chart.js instances
let latencyChart, queueChart, successRateChart;

// Initialize dashboard on page load
document.addEventListener('DOMContentLoaded', function() {
    initializeCharts();
    setupWebSocket();
    startAutoRefresh();
});

function initializeCharts() {
    // Latency Chart
    const latencyCtx = document.getElementById('latencyChart').getContext('2d');
    latencyChart = new Chart(latencyCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'API Latency (ms)',
                data: [],
                borderColor: '#667eea',
                backgroundColor: 'rgba(102, 126, 234, 0.1)',
                tension: 0.4,
                fill: true,
                pointRadius: 3,
                pointBackgroundColor: '#667eea'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        callback: function(value) {
                            return value + 'ms';
                        }
                    }
                }
            }
        }
    });
    
    // Queue Depth Chart
    const queueCtx = document.getElementById('queueChart').getContext('2d');
    queueChart = new Chart(queueCtx, {
        type: 'bar',
        data: {
            labels: ['Ingestion', 'Inference', 'Broadcast'],
            datasets: [{
                label: 'Queue Depth',
                data: [0, 0, 0],
                backgroundColor: [
                    '#667eea',
                    '#f59e0b',
                    '#10b981'
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: {
                    beginAtZero: true
                }
            }
        }
    });
    
    // Success Rate Chart
    const successCtx = document.getElementById('successRateChart').getContext('2d');
    successRateChart = new Chart(successCtx, {
        type: 'doughnut',
        data: {
            labels: ['Success', 'Errors'],
            datasets: [{
                data: [100, 0],
                backgroundColor: [
                    '#10b981',
                    '#ef4444'
                ],
                borderColor: [
                    '#059669',
                    '#dc2626'
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true
        }
    });
}

function setupWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws_url = `${protocol}//${window.location.host}/ws/monitoring`;
    
    try {
        const ws = new WebSocket(ws_url);
        
        ws.onopen = function() {
            console.log('Connected to monitoring WebSocket');
            updateConnectionStatus(true);
        };
        
        ws.onmessage = function(event) {
            try {
                const data = JSON.parse(event.data);
                handleMonitoringUpdate(data);
            } catch (e) {
                console.error('Error parsing WebSocket message:', e);
            }
        };
        
        ws.onerror = function(error) {
            console.error('WebSocket error:', error);
            updateConnectionStatus(false);
        };
        
        ws.onclose = function() {
            console.log('WebSocket closed');
            updateConnectionStatus(false);
            // Attempt to reconnect after 5 seconds
            setTimeout(setupWebSocket, 5000);
        };
    } catch (e) {
        console.error('WebSocket setup failed:', e);
        updateConnectionStatus(false);
    }
}

function handleMonitoringUpdate(data) {
    // This function handles real-time updates from WebSocket
    if (data.event === 'metrics_update') {
        updateMetrics(data.metrics);
    }
}

function updateConnectionStatus(connected) {
    const indicator = document.getElementById('connectionStatus');
    const text = document.getElementById('connectionText');
    
    if (connected) {
        indicator.classList.remove('error');
        text.textContent = '🟢 Connected';
    } else {
        indicator.classList.add('error');
        text.textContent = '🔴 Disconnected';
    }
}

function startAutoRefresh() {
    setInterval(function() {
        if (autoRefresh) {
            refreshData();
        }
    }, refreshInterval);
}

function refreshData() {
    // Fetch monitoring data from API
    fetch('/api/monitoring/')
        .then(response => response.json())
        .then(data => updateDashboard(data))
        .catch(error => console.error('Error fetching monitoring data:', error));
    
    // Fetch queue status
    fetch('/api/queue-status/')
        .then(response => response.json())
        .then(data => updateQueueStatus(data.queues))
        .catch(error => console.error('Error fetching queue status:', error));
    
    // Fetch cache stats
    fetch('/api/cache-stats/')
        .then(response => response.json())
        .then(data => updateCacheStats(data))
        .catch(error => console.error('Error fetching cache stats:', error));
    
    updateTimestamp();
}

function updateDashboard(data) {
    // Update metrics display
    if (data.inference_latency && data.inference_latency.avg) {
        const latency = Math.round(data.inference_latency.avg);
        document.getElementById('apiLatency').textContent = latency;
        addToLatencyHistory(latency);
        updateLatencyChart();
    }
    
    if (data.db_latency && data.db_latency.avg) {
        const dbLatency = Math.round(data.db_latency.avg);
        document.getElementById('dbLatency').textContent = dbLatency;
    }
    
    // Update metrics
    const metrics = data.metrics || {};
    document.getElementById('messagesReceived').textContent = Math.round(metrics['websocket:messages_received'] || 0);
    document.getElementById('predictionsMade').textContent = Math.round(metrics['broadcast:predictions_sent'] || 0);
    
    // Update error count
    const totalErrors = (data.errors || {});
    updateErrorLog(totalErrors);
    
    // Update success chart
    const successCount = Math.round(metrics['inference:success'] || 0);
    const errorCount = Math.round(metrics['inference:error'] || 0);
    const total = successCount + errorCount || 1;
    updateSuccessChart(successCount / total * 100, errorCount / total * 100);
}

function updateQueueStatus(queues) {
    if (queues) {
        // Ingestion Queue
        const ingestionDepth = queues.ingestion || 0;
        document.getElementById('ingestionDepth').textContent = ingestionDepth;
        document.getElementById('ingestionBar').style.width = Math.min(ingestionDepth / 100 * 100, 100) + '%';
        
        // Inference Queue
        const inferenceDepth = queues.inference || 0;
        document.getElementById('inferenceDepth').textContent = inferenceDepth;
        document.getElementById('inferenceBar').style.width = Math.min(inferenceDepth / 50 * 100, 100) + '%';
        
        // Broadcast Queue
        const broadcastDepth = queues.broadcast || 0;
        document.getElementById('broadcastDepth').textContent = broadcastDepth;
        document.getElementById('broadcastBar').style.width = Math.min(broadcastDepth / 50 * 100, 100) + '%';
        
        // Update queue chart
        updateQueueChart([ingestionDepth, inferenceDepth, broadcastDepth]);
    }
}

function updateCacheStats(stats) {
    if (stats) {
        const sensorHitRate = ((stats.sensor_hit_rate * 100) || 0).toFixed(1);
        const predictionHitRate = ((stats.prediction_hit_rate * 100) || 0).toFixed(1);
        const dedupHitRate = ((stats.dedup_hit_rate * 100) || 0).toFixed(1);
        
        document.getElementById('sensorHitRate').textContent = sensorHitRate + '%';
        document.getElementById('predictionHitRate').textContent = predictionHitRate + '%';
        document.getElementById('dedupHitRate').textContent = dedupHitRate + '%';
    }
}

function updateErrorLog(errors) {
    const errorLogDiv = document.getElementById('errorLog');
    let hasErrors = false;
    let errorContent = '';
    
    for (const [errorType, count] of Object.entries(errors)) {
        if (count > 0) {
            hasErrors = true;
            errorContent += `<div class="error-item">⚠️ ${errorType}: ${count} errors</div>`;
        }
    }
    
    if (!hasErrors) {
        errorContent = '<div style="color: #999; text-align: center; padding: 20px;">✅ No errors</div>';
    }
    
    errorLogDiv.innerHTML = errorContent;
}

// Chart update functions
function addToLatencyHistory(latency) {
    latencyHistory.push(latency);
    if (latencyHistory.length > 20) {
        latencyHistory.shift();
    }
}

function updateLatencyChart() {
    if (latencyChart) {
        const now = new Date();
        const labels = latencyHistory.map((_, i) => {
            const time = new Date(now.getTime() - (latencyHistory.length - i - 1) * refreshInterval);
            return time.toLocaleTimeString();
        });
        
        latencyChart.data.labels = labels;
        latencyChart.data.datasets[0].data = latencyHistory;
        latencyChart.update();
    }
}

function updateQueueChart(data) {
    if (queueChart) {
        queueChart.data.datasets[0].data = data;
        queueChart.update();
    }
}

function updateSuccessChart(successRate, errorRate) {
    if (successRateChart) {
        successRateChart.data.datasets[0].data = [successRate, errorRate];
        successRateChart.update();
    }
}

function updateTimestamp() {
    const now = new Date();
    document.getElementById('updateTime').textContent = 'Last update: ' + now.toLocaleTimeString();
}

// Control functions
function toggleAutoRefresh() {
    autoRefresh = !autoRefresh;
    const button = document.getElementById('autoRefreshBtn');
    button.textContent = autoRefresh ? '⏸ Pause Auto Refresh' : '▶ Resume Auto Refresh';
}

async function resetMetrics() {
    if (confirm('Are you sure you want to reset all metrics?')) {
        try {
            const response = await fetch('/api/admin/clear-queues/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken')
                }
            });
            
            if (response.ok) {
                alert('Metrics reset successfully');
                latencyHistory = [];
                refreshData();
            } else {
                alert('Failed to reset metrics');
            }
        } catch (error) {
            console.error('Error resetting metrics:', error);
            alert('Error: ' + error.message);
        }
    }
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// Initial data load
refreshData();
