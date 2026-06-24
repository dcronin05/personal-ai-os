import React, { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import { io } from 'socket.io-client';
import './App.css';

const EMPIRE_NODES = [
  { name: 'Home Base (TX/AR)', coordinates: [-92.2896, 34.7465], color: '#00FF00' },
  { name: 'Chicago Relay', coordinates: [-87.6500, 41.8500], color: '#FF6400' },
  { name: 'The Vault (NL)', coordinates: [4.8897, 52.3740], color: '#f59e0b' },
  { name: 'Baremetal (FR)', coordinates: [8.1785, 48.9751], color: '#f59e0b' }
];

const GLOBAL_HUBS = [
  { name: 'Ashburn, VA', coordinates: [-77.4874, 39.0438] },
  { name: 'New York, NY', coordinates: [-74.006, 40.7128] },
  { name: 'Miami, FL', coordinates: [-80.1917, 25.7617] },
  { name: 'Dallas, TX', coordinates: [-96.797, 32.7767] },
  { name: 'San Jose, CA', coordinates: [-121.8949, 37.3393] },
  { name: 'Seattle, WA', coordinates: [-122.3321, 47.6062] },
  { name: 'Honolulu, HI', coordinates: [-157.8583, 21.3069] },
  { name: 'Fortaleza, BR', coordinates: [-38.5267, -3.7327] },
  { name: 'Sao Paulo, BR', coordinates: [-46.6333, -23.5505] },
  { name: 'Buenos Aires, AR', coordinates: [-58.3816, -34.6037] },
  { name: 'Santiago, CL', coordinates: [-70.6483, -33.4569] },
  { name: 'London, UK', coordinates: [-0.1278, 51.5074] },
  { name: 'Amsterdam, NL', coordinates: [4.8951, 52.3702] },
  { name: 'Frankfurt, DE', coordinates: [8.6821, 50.1109] },
  { name: 'Marseille, FR', coordinates: [5.3697, 43.2964] },
  { name: 'Madrid, ES', coordinates: [-3.7038, 40.4168] },
  { name: 'Stockholm, SE', coordinates: [18.0686, 59.3293] },
  { name: 'Moscow, RU', coordinates: [37.6173, 55.7558] },
  { name: 'Cape Town, ZA', coordinates: [18.4232, -33.9249] },
  { name: 'Lagos, NG', coordinates: [3.3792, 6.5244] },
  { name: 'Nairobi, KE', coordinates: [36.8219, -1.2921] },
  { name: 'Cairo, EG', coordinates: [31.2357, 30.0444] },
  { name: 'Dubai, AE', coordinates: [55.2708, 25.2048] },
  { name: 'Mumbai, IN', coordinates: [72.8777, 19.076] },
  { name: 'Chennai, IN', coordinates: [80.2707, 13.0827] },
  { name: 'Singapore, SG', coordinates: [103.8198, 1.3521] },
  { name: 'Hong Kong, HK', coordinates: [114.1694, 22.3193] },
  { name: 'Taipei, TW', coordinates: [121.5654, 25.033] },
  { name: 'Manila, PH', coordinates: [120.9842, 14.5995] },
  { name: 'Tokyo, JP', coordinates: [139.6917, 35.6895] },
  { name: 'Seoul, KR', coordinates: [126.978, 37.5665] },
  { name: 'Jakarta, ID', coordinates: [106.8229, -6.2088] },
  { name: 'Sydney, AU', coordinates: [151.2093, -33.8688] },
  { name: 'Perth, AU', coordinates: [115.8605, -31.9505] },
  { name: 'Auckland, NZ', coordinates: [174.7633, -36.8485] }
];

export default function App() {
  const chartRef = useRef(null);

  useEffect(() => {
    let isMounted = true;
    let chart = null;
    let trafficData = [];
    let handleResize = null;
    
    const initChart = async () => {
      // 1. Fetch geo data
      const cacheBuster = `?v=${Date.now()}`;
      const countriesRes = await fetch(`/data/countries.geojson${cacheBuster}`);
      if (!isMounted) return; 
      
      const worldJson = await countriesRes.json();

      // 1.5 Duplicate GeoJSON to create the Triple Map Illusion
      const tripleFeatures = [];
      worldJson.features.forEach(feature => {
        tripleFeatures.push(feature); // Center Earth
        
        const cloneFeature = (feat, offset) => {
          const clone = JSON.parse(JSON.stringify(feat));
          const shiftCoords = (coords) => {
            if (typeof coords[0] === 'number') {
              coords[0] += offset;
            } else {
              coords.forEach(shiftCoords);
            }
          };
          if (clone.geometry && clone.geometry.coordinates) {
            shiftCoords(clone.geometry.coordinates);
          }
          return clone;
        };
        
        tripleFeatures.push(cloneFeature(feature, -360)); // Left Earth
        tripleFeatures.push(cloneFeature(feature, 360));  // Right Earth
      });
      worldJson.features = tripleFeatures;

      // 3. Prepare Hubs Data (Duplicated)
      const hubsData = [];
      GLOBAL_HUBS.forEach(hub => {
        const baseStyle = { color: '#38bdf8', shadowBlur: 10, shadowColor: '#38bdf8' };
        hubsData.push({ name: hub.name, value: hub.coordinates, itemStyle: baseStyle });
        hubsData.push({ name: hub.name, value: [hub.coordinates[0] - 360, hub.coordinates[1]], itemStyle: baseStyle });
        hubsData.push({ name: hub.name, value: [hub.coordinates[0] + 360, hub.coordinates[1]], itemStyle: baseStyle });
      });
      
      const empireData = [];
      EMPIRE_NODES.forEach(node => {
        const baseStyle = { color: node.color, shadowBlur: 10, shadowColor: node.color };
        empireData.push({ name: node.name, value: node.coordinates, itemStyle: baseStyle, symbolSize: 10 });
        empireData.push({ name: node.name, value: [node.coordinates[0] - 360, node.coordinates[1]], itemStyle: baseStyle, symbolSize: 10 });
        empireData.push({ name: node.name, value: [node.coordinates[0] + 360, node.coordinates[1]], itemStyle: baseStyle, symbolSize: 10 });
      });

      // 4. Initialize ECharts instance
      echarts.registerMap('world', worldJson);
      chart = echarts.init(chartRef.current);

      const calculateZoom = () => {
        const width = window.innerWidth;
        const height = window.innerHeight;
        const arContainer = width / height;
        
        // Natural aspect ratio of 3 Equirectangular Earths (1080 width / 180 height)
        let fullMapAspect = 6.0; 
        let targetCropAspect = 5.924; 
        
        let baseCoverZoom = 1;
        if (arContainer < fullMapAspect) {
          baseCoverZoom = fullMapAspect / arContainer;
        } else {
          baseCoverZoom = arContainer / fullMapAspect;
        }
        
        return baseCoverZoom * (targetCropAspect / fullMapAspect) * 1.02;
      };

      let aggressiveZoom = calculateZoom();

      // Unified Canvas: Map, Hubs, and Traffic
      try {
        chart.setOption({
          backgroundColor: '#000000',
          geo: {
            map: 'world',
            roam: true, 
            zoom: aggressiveZoom,
            center: [0, 10], // Slightly offset to center Northern Hemisphere
            scaleLimit: { min: aggressiveZoom },
            itemStyle: {
              areaColor: '#1e293b',
              borderColor: '#334155',
              borderWidth: 1
            },
            emphasis: {
              itemStyle: { areaColor: '#0A1520' }
            }
          },
          series: [
            {
              id: 'hubs',
              type: 'effectScatter',
              coordinateSystem: 'geo',
              data: [...hubsData, ...empireData],
              symbolSize: 5,
              showEffectOn: 'render',
              rippleEffect: { brushType: 'stroke', scale: 3 }
            },
            {
              id: 'traffic',
              type: 'lines',
              coordinateSystem: 'geo',
              data: [],
              lineStyle: { width: 0, opacity: 0 },
              effect: {
                show: true,
                period: 2,
                trailLength: 0.5,
                color: '#00FFFF',
                symbolSize: 3
              }
            }
          ]
        });
      } catch (e) {
        document.body.innerHTML = `<div style="color:red; background:white; padding:50px; font-family:monospace;"><h2>ECharts Initialization Crash:</h2><pre>${e.message}</pre><pre>${e.stack}</pre></div>`;
      }

      // Clamp panning to prevent seeing the void
      chart.on('georoam', () => {
        const option = chart.getOption();
        const geoOpt = option.geo[0];
        
        let [cx, cy] = geoOpt.center || [0, 0];
        let clamped = false;
        
        if (cx < -360) { cx = -360; clamped = true; }
        if (cx > 360) { cx = 360; clamped = true; }
        
        if (cy > 45) { cy = 45; clamped = true; }
        if (cy < -25) { cy = -25; clamped = true; }

        if (clamped) {
          chart.setOption({ geo: { center: [cx, cy] } });
        }
      });

      handleResize = () => {
        if (!chart) return;
        chart.resize();
        const newZoom = calculateZoom();
        chart.setOption({ geo: { scaleLimit: { min: newZoom } } });
      };

      window.addEventListener('resize', handleResize);
      setTimeout(handleResize, 50); 
    };

    initChart();

    // 5. Connect WebSocket
    const socket = io('http://localhost:4000');
    
    // Smooth rendering loop
    let pathBuffer = [];
    const updateInterval = setInterval(() => {
      if (!chart || pathBuffer.length === 0) return;

      trafficData.push(...pathBuffer);
      pathBuffer = [];

      // Max active comets (20 per Earth x 3) to prevent GPU overload
      if (trafficData.length > 60) {
        trafficData = trafficData.slice(-60);
      }

      try {
        chart.setOption({
          series: [{ id: 'traffic', data: trafficData }]
        });
      } catch (e) {
        document.body.innerHTML = `<div style="color:red; background:white; padding:50px; font-family:monospace;"><h2>ECharts Update Crash:</h2><pre>${e.message}</pre><pre>${e.stack}</pre></div>`;
      }
    }, 1500); // 1.5s batching instead of 250ms to allow comets to actually fly smoothly between re-renders
    
    socket.on('path', (data) => {
      if (!data.path || data.path.length < 2) return;

      const effectColor = data.type === 'personal_traffic' ? '#f59e0b' : '#06b6d4';
      const symbolSize = data.type === 'personal_traffic' ? 6 : 3;

      const shiftPath = (offset) => data.path.map(pt => [pt[0] + offset, pt[1]]);

      // Duplicate the comet for all 3 Earths
      pathBuffer.push({ coords: shiftPath(-360), effect: { color: effectColor, symbolSize: symbolSize } });
      pathBuffer.push({ coords: shiftPath(0), effect: { color: effectColor, symbolSize: symbolSize } });
      pathBuffer.push({ coords: shiftPath(360), effect: { color: effectColor, symbolSize: symbolSize } });
    });

    return () => {
      isMounted = false;
      socket.disconnect();
      clearInterval(updateInterval);
      if (handleResize) window.removeEventListener('resize', handleResize);
      if (chart) chart.dispose();
    };
  }, []);

  return (
    <div className="map-container" style={{ position: 'relative' }}>
      <div className="ui-panel">
        <h1 className="ui-title">NORAD</h1>
        <div className="ui-subtitle">GLOBAL TOPOLOGY // LIVE</div>
        <div className="ui-divider"></div>
        <div className="legend-item">
          <div className="legend-color hub"></div>
          Empire Nodes
        </div>
        <div className="legend-item">
          <div className="legend-color traffic"></div>
          Active Streams
        </div>
      </div>
      <div ref={chartRef} style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', zIndex: 1 }} />
    </div>
  );
}

