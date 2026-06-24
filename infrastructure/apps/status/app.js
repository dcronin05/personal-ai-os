// Status Dashboard Engine - Powered by Gatus REST API
const API_ENDPOINT = '/api/v1/endpoints/statuses';

// Format duration to readable string (ms)
function formatDuration(ns) {
    if (!ns) return '0ms';
    const ms = ns / 1000000;
    if (ms > 1000) return (ms / 1000).toFixed(2) + 's';
    return Math.round(ms) + 'ms';
}

function updateDashboard(endpoints) {
    const container = document.getElementById('groups-container');
    // Remove loading state if it exists
    const loadingState = container.querySelector('.loading-state');
    if (loadingState) loadingState.remove();

    let totalEndpoints = endpoints.length;
    let incidentCount = 0;
    let successfulEndpoints = 0;

    // Group endpoints
    const groups = {};
    endpoints.forEach(ep => {
        if (!groups[ep.group]) {
            groups[ep.group] = [];
        }
        groups[ep.group].push(ep);
    });

    // Create or update DOM nodes
    Object.keys(groups).forEach((groupName, gIndex) => {
        const groupId = `group-${groupName.replace(/[^a-zA-Z0-9]/g, '-')}`;
        let groupDiv = document.getElementById(groupId);
        let grid;

        if (!groupDiv) {
            groupDiv = document.createElement('div');
            groupDiv.className = 'group';
            groupDiv.id = groupId;
            // No animation delay needed anymore since we aren't rebuilding

            const groupTitle = document.createElement('h2');
            groupTitle.className = 'group-title';
            groupTitle.textContent = groupName;
            groupDiv.appendChild(groupTitle);

            grid = document.createElement('div');
            grid.className = 'endpoints-grid';
            groupDiv.appendChild(grid);
            
            container.appendChild(groupDiv);
        } else {
            grid = groupDiv.querySelector('.endpoints-grid');
        }

        groups[groupName].forEach(ep => {
            const isSuccess = ep.results && ep.results.length > 0 ? ep.results[ep.results.length - 1].success : false;
            
            if (isSuccess) {
                successfulEndpoints++;
            } else {
                incidentCount++;
            }

            const cardId = `ep-${ep.key.replace(/[^a-zA-Z0-9]/g, '-')}`;
            let card = document.getElementById(cardId);
            
            if (!card) {
                card = document.createElement('div');
                card.id = cardId;
                card.innerHTML = `
                    <div class="endpoint-header">
                        <div class="endpoint-name">${ep.name}</div>
                        <div class="endpoint-status-badge"></div>
                    </div>
                    <div class="endpoint-metrics">
                        <div class="metric">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
                            <span class="duration-text">--</span>
                        </div>
                    </div>
                    <div class="uptime-bar"></div>
                `;
                
                // Initialize 20 pips
                const bar = card.querySelector('.uptime-bar');
                for(let i=0; i<20; i++) {
                    const pip = document.createElement('div');
                    pip.className = 'uptime-pip pip-empty';
                    bar.appendChild(pip);
                }
                grid.appendChild(card);
            }

            card.className = `endpoint-card ${isSuccess ? 'success' : 'error'}`;
            card.querySelector('.endpoint-status-badge').textContent = isSuccess ? 'Operational' : 'Incident';
            
            const results = ep.results || [];
            const lastDuration = results.length > 0 ? formatDuration(results[results.length - 1].duration) : '--';
            card.querySelector('.duration-text').textContent = lastDuration;
            
            // Update pip styles
            const pips = card.querySelectorAll('.uptime-pip');
            for (let i = 0; i < 20; i++) {
                const pip = pips[i]; // 0 is leftmost (oldest), 19 is rightmost (newest)
                
                // We want oldest on left, newest on right
                // The results array has oldest at 0, newest at length-1.
                // If we have fewer than 20 results, the empty slots should be on the left.
                const resultIndex = results.length - 20 + i;
                
                if (resultIndex >= 0 && resultIndex < results.length) {
                    const r = results[resultIndex];
                    const height = Math.max(10, Math.min(100, 100 - (r.duration / 10000000)));
                    pip.className = `uptime-pip ${r.success ? '' : 'pip-error'}`;
                    pip.style.height = `${r.success ? height : 100}%`;
                    pip.title = `${r.success ? 'Success' : 'Failed'} - ${formatDuration(r.duration)}`;
                } else {
                    pip.className = 'uptime-pip pip-empty';
                    pip.style.height = '10%';
                    pip.title = 'No Data';
                }
            }
        });
    });

    // Update Stats
    document.getElementById('stat-endpoints').textContent = totalEndpoints;
    document.getElementById('stat-incidents').textContent = incidentCount;
    
    const uptimePercent = totalEndpoints === 0 ? 0 : Math.round((successfulEndpoints / totalEndpoints) * 100);
    document.getElementById('stat-uptime').textContent = `${uptimePercent}%`;

    // Update Global Indicator
    const globalIndicator = document.getElementById('global-status');
    const globalText = globalIndicator.querySelector('.status-text');
    if (incidentCount === 0) {
        globalIndicator.className = 'global-status all-good';
        globalText.textContent = 'All Systems Operational';
    } else {
        globalIndicator.className = 'global-status issues';
        globalText.textContent = `${incidentCount} System Issue${incidentCount > 1 ? 's' : ''}`;
    }

    // Update time
    document.getElementById('last-updated-time').textContent = new Date().toLocaleTimeString();
}

async function fetchStatus() {
    try {
        const res = await fetch(API_ENDPOINT);
        if (!res.ok) throw new Error('API Error');
        const data = await res.json();
        updateDashboard(data);
    } catch (err) {
        console.error('Failed to fetch status', err);
        // On error, show a degraded state
        const globalIndicator = document.getElementById('global-status');
        globalIndicator.className = 'global-status issues';
        globalIndicator.querySelector('.status-text').textContent = 'API Connection Lost';
    }
}

// Initialize particles.js background
function initParticles() {
    if (window.particlesJS) {
        particlesJS('particles-js', {
            particles: {
                number: { value: 40, density: { enable: true, value_area: 800 } },
                color: { value: '#05f2db' },
                shape: { type: 'circle' },
                opacity: { value: 0.3, random: true },
                size: { value: 3, random: true },
                line_linked: { enable: true, distance: 150, color: '#05f2db', opacity: 0.1, width: 1 },
                move: { enable: true, speed: 0.5, direction: 'none', random: true, straight: false, out_mode: 'out', bounce: false }
            },
            interactivity: {
                detect_on: 'canvas',
                events: {
                    onhover: { enable: true, mode: 'grab' },
                    resize: true
                },
                modes: {
                    grab: { distance: 140, line_linked: { opacity: 0.5 } }
                }
            },
            retina_detect: true
        });
    }
}

// Start
document.addEventListener('DOMContentLoaded', () => {
    initParticles();
    fetchStatus();
    // Refresh every 10 seconds
    setInterval(fetchStatus, 10000);
});
