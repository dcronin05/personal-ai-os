const express = require('express');
const http = require('http');
const { Server } = require('socket.io');
const { EventSource } = require('eventsource');
const geoip = require('geoip-lite');
const { Tail } = require('tail');
const fs = require('fs');

const app = express();
const server = http.createServer(app);
const io = new Server(server, {
  cors: {
    origin: '*',
  }
});

// Datacenter locations
const WIKI_DATACENTERS = [
  { name: 'Ashburn', coordinates: [-77.4874, 39.0438] },
  { name: 'Amsterdam', coordinates: [4.9041, 52.3676] },
  { name: 'Singapore', coordinates: [103.8198, 1.3521] }
];

io.on('connection', (socket) => {
  console.log('Frontend connected to NORAD Backend.');
});

const GLOBAL_HUBS = {
  "ASH": {
    "name": "Ashburn, VA",
    "coordinates": [-77.4874, 39.0438]
  },
  "NYC": {
    "name": "New York, NY",
    "coordinates": [-74.006, 40.7128]
  },
  "MIA": {
    "name": "Miami, FL",
    "coordinates": [-80.1917, 25.7617]
  },
  "DAL": {
    "name": "Dallas, TX",
    "coordinates": [-96.797, 32.7767]
  },
  "SJC": {
    "name": "San Jose, CA",
    "coordinates": [-121.8949, 37.3393]
  },
  "SEA": {
    "name": "Seattle, WA",
    "coordinates": [-122.3321, 47.6062]
  },
  "HNL": {
    "name": "Honolulu, HI",
    "coordinates": [-157.8583, 21.3069]
  },
  "FOR": {
    "name": "Fortaleza, BR",
    "coordinates": [-38.5267, -3.7327]
  },
  "SAO": {
    "name": "Sao Paulo, BR",
    "coordinates": [-46.6333, -23.5505]
  },
  "EZE": {
    "name": "Buenos Aires, AR",
    "coordinates": [-58.3816, -34.6037]
  },
  "SCL": {
    "name": "Santiago, CL",
    "coordinates": [-70.6483, -33.4569]
  },
  "LON": {
    "name": "London, UK",
    "coordinates": [-0.1278, 51.5074]
  },
  "AMS": {
    "name": "Amsterdam, NL",
    "coordinates": [4.8951, 52.3702]
  },
  "FRA": {
    "name": "Frankfurt, DE",
    "coordinates": [8.6821, 50.1109]
  },
  "MRS": {
    "name": "Marseille, FR",
    "coordinates": [5.3697, 43.2964]
  },
  "MAD": {
    "name": "Madrid, ES",
    "coordinates": [-3.7038, 40.4168]
  },
  "ARN": {
    "name": "Stockholm, SE",
    "coordinates": [18.0686, 59.3293]
  },
  "DME": {
    "name": "Moscow, RU",
    "coordinates": [37.6173, 55.7558]
  },
  "CPT": {
    "name": "Cape Town, ZA",
    "coordinates": [18.4232, -33.9249]
  },
  "LOS": {
    "name": "Lagos, NG",
    "coordinates": [3.3792, 6.5244]
  },
  "NBO": {
    "name": "Nairobi, KE",
    "coordinates": [36.8219, -1.2921]
  },
  "CAI": {
    "name": "Cairo, EG",
    "coordinates": [31.2357, 30.0444]
  },
  "DXB": {
    "name": "Dubai, AE",
    "coordinates": [55.2708, 25.2048]
  },
  "BOM": {
    "name": "Mumbai, IN",
    "coordinates": [72.8777, 19.076]
  },
  "MAA": {
    "name": "Chennai, IN",
    "coordinates": [80.2707, 13.0827]
  },
  "SIN": {
    "name": "Singapore, SG",
    "coordinates": [103.8198, 1.3521]
  },
  "HKG": {
    "name": "Hong Kong, HK",
    "coordinates": [114.1694, 22.3193]
  },
  "TPE": {
    "name": "Taipei, TW",
    "coordinates": [121.5654, 25.033]
  },
  "MNL": {
    "name": "Manila, PH",
    "coordinates": [120.9842, 14.5995]
  },
  "TYO": {
    "name": "Tokyo, JP",
    "coordinates": [139.6917, 35.6895]
  },
  "ICN": {
    "name": "Seoul, KR",
    "coordinates": [126.978, 37.5665]
  },
  "CGK": {
    "name": "Jakarta, ID",
    "coordinates": [106.8229, -6.2088]
  },
  "SYD": {
    "name": "Sydney, AU",
    "coordinates": [151.2093, -33.8688]
  },
  "PER": {
    "name": "Perth, AU",
    "coordinates": [115.8605, -31.9505]
  },
  "AKL": {
    "name": "Auckland, NZ",
    "coordinates": [174.7633, -36.8485]
  }
};

const HUB_LINKS = {
  "ASH": ["NYC", "MIA", "DAL", "SJC", "SEA"],
  "NYC": ["ASH", "MIA", "DAL", "LON"],
  "MIA": ["ASH", "NYC", "DAL", "FOR"],
  "DAL": ["ASH", "NYC", "MIA", "SJC", "SEA", "HNL"],
  "SJC": ["SEA", "DAL", "ASH", "HNL", "TYO"],
  "SEA": ["SJC", "DAL", "ASH", "HNL"],
  "HNL": ["SJC", "SEA", "DAL", "AKL", "TYO", "SYD"],
  "FOR": ["SAO", "EZE", "SCL", "MIA"],
  "SAO": ["FOR", "EZE", "SCL", "CPT"],
  "EZE": ["FOR", "SAO", "SCL"],
  "SCL": ["FOR", "SAO", "EZE", "SYD"],
  "LON": ["AMS", "FRA", "MRS", "MAD", "NYC"],
  "AMS": ["LON", "FRA", "MRS", "ARN", "DME"],
  "FRA": ["LON", "AMS", "MRS", "MAD", "ARN", "DME"],
  "MRS": ["LON", "AMS", "FRA", "MAD", "CAI", "DXB"],
  "MAD": ["MRS", "LON", "FRA", "LOS"],
  "ARN": ["AMS", "FRA", "DME"],
  "DME": ["ARN", "FRA", "AMS", "CAI"],
  "CPT": ["NBO", "LOS", "SAO"],
  "LOS": ["CPT", "NBO", "MAD", "CAI"],
  "NBO": ["CPT", "LOS", "CAI", "DXB"],
  "CAI": ["LOS", "NBO", "DXB", "MRS", "DME"],
  "DXB": ["NBO", "CAI", "BOM", "MAA", "MRS"],
  "BOM": ["DXB", "MAA", "SIN"],
  "MAA": ["DXB", "BOM", "SIN"],
  "SIN": ["BOM", "MAA", "CGK", "MNL", "HKG", "PER"],
  "HKG": ["SIN", "TPE", "MNL", "ICN", "TYO"],
  "TPE": ["HKG", "MNL", "ICN", "TYO"],
  "MNL": ["SIN", "HKG", "TPE", "CGK"],
  "TYO": ["ICN", "TPE", "HKG", "SJC", "HNL"],
  "ICN": ["HKG", "TPE", "TYO"],
  "CGK": ["SIN", "MNL", "PER", "SYD"],
  "SYD": ["AKL", "PER", "CGK", "HNL", "SCL"],
  "PER": ["CGK", "SYD", "SIN", "AKL"],
  "AKL": ["SYD", "PER", "HNL"]
};

// Remove the post-processing filter so trans-pacific links remain intact!

function getDistance(c1, c2) {
  const [lon1, lat1] = c1;
  const [lon2, lat2] = c2;
  const p = Math.PI / 180;
  const a = 0.5 - Math.cos((lat2 - lat1) * p)/2 + 
            Math.cos(lat1 * p) * Math.cos(lat2 * p) * 
            (1 - Math.cos((lon2 - lon1) * p))/2;
  return 12742 * Math.asin(Math.sqrt(a));
}

function getNearestHubId(coord) {
  let nearestId = null;
  let minDist = Infinity;
  for (const [id, hub] of Object.entries(GLOBAL_HUBS)) {
    const dist = getDistance(coord, hub.coordinates);
    if (dist < minDist) {
      minDist = dist;
      nearestId = id;
    }
  }
  return nearestId;
}

// Simple Breadth-First Search for the shortest logical hop count
function getHubPath(startId, endId) {
  if (startId === endId) return [startId];
  
  const queue = [[startId]];
  const visited = new Set([startId]);

  while (queue.length > 0) {
    const path = queue.shift();
    const node = path[path.length - 1];

    if (node === endId) return path;

    for (const neighbor of HUB_LINKS[node]) {
      if (!visited.has(neighbor)) {
        visited.add(neighbor);
        queue.push([...path, neighbor]);
      }
    }
  }
  return [startId, endId]; // Fallback
}

function fixAntimeridian(pathCoords) {
  if (pathCoords.length === 0) return pathCoords;
  const fixed = [pathCoords[0]];
  let currentOffset = 0;
  
  for (let i = 1; i < pathCoords.length; i++) {
    let prevLon = fixed[i-1][0];
    let currLon = pathCoords[i][0] + currentOffset;
    
    let diff = currLon - prevLon;
    if (diff > 180) {
      currentOffset -= 360;
      currLon -= 360;
    } else if (diff < -180) {
      currentOffset += 360;
      currLon += 360;
    }
    
    fixed.push([currLon, pathCoords[i][1]]);
  }
  return fixed;
}

function routeTraffic(origin, destination, type, color) {
  const startHubId = getNearestHubId(origin);
  const endHubId = getNearestHubId(destination);
  
  const hubPathIds = getHubPath(startHubId, endHubId);
  
  // We ONLY draw the path between the Hubs to avoid messy spiderwebs.
  let path = [];
  for (const id of hubPathIds) {
    path.push(GLOBAL_HUBS[id].coordinates);
  }
  
  // For personal traffic, we can draw the final "last mile" to the Empire Node
  if (type === 'personal_traffic') {
    path.push(destination);
  }

  // Ensure the path mathematically unwraps across the antimeridian
  path = fixAntimeridian(path);

  io.emit('path', {
    type,
    path,
    color,
    timestamp: Date.now()
  });
}

// 1. Wikipedia Background Traffic
console.log('Connecting to Wikimedia EventStream...');
const url = 'https://stream.wikimedia.org/v2/stream/recentchange';
const eventSource = new EventSource(url);

eventSource.onmessage = (event) => {
  try {
    const data = JSON.parse(event.data);
    if (data.type !== 'edit') return;

    let origin = null;
    const ipRegex = /^(\d{1,3}\.){3}\d{1,3}$|^([0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}$/;
    if (ipRegex.test(data.user)) {
      const geo = geoip.lookup(data.user);
      if (geo && geo.ll) {
        origin = [geo.ll[1], geo.ll[0]]; // [lon, lat]
      }
    }

    if (!origin) {
      // Pick a random hub as the origin instead of a random coordinate in the ocean
      const hubKeys = Object.keys(GLOBAL_HUBS);
      const randomHubId = hubKeys[Math.floor(Math.random() * hubKeys.length)];
      origin = GLOBAL_HUBS[randomHubId].coordinates;
    }

    const targetNode = WIKI_DATACENTERS[Math.floor(Math.random() * WIKI_DATACENTERS.length)];
    
    routeTraffic(origin, targetNode.coordinates, 'wiki_noise', [0, 150, 255, 100]); // Faint Blue
  } catch (err) {
    console.error('Error in wikiStream:', err);
  }
};

// 2. Personal Traffic (Live Caddy Logs)
const EMPIRE_NODES = [
  { name: 'Home Base (TX/AR)', coordinates: [-92.2896, 34.7465] },
  { name: 'Chicago Relay', coordinates: [-87.6500, 41.8500] },
  { name: 'The Vault (NL)', coordinates: [4.8897, 52.3740] },
  { name: 'Baremetal (FR)', coordinates: [8.1785, 48.9751] }
];

const caddyLogPath = process.env.CADDY_LOG_PATH || './dummy_caddy.log';
if (!fs.existsSync(caddyLogPath)) {
  console.log(`Warning: Caddy log file not found at ${caddyLogPath}`);
} else {
  const tail = new Tail(caddyLogPath);

  tail.on('line', (line) => {
    try {
      const data = JSON.parse(line);
      const ip = data.request?.remote_ip || data.client_ip;
      if (!ip) return;

      const geo = geoip.lookup(ip);
      if (geo && geo.ll) {
        routeTraffic(
          [geo.ll[1], geo.ll[0]],
          EMPIRE_NODES[0].coordinates, // Hits Home Base!
          'personal_traffic',
          [255, 0, 50, 255] // Bright Neon Red
        );
        console.log(`Intercepted Caddy hit from ${ip} routed through hubs!`);
      }
    } catch (err) {
      // ignore
    }
  });

  tail.on('error', (err) => {
    console.log('Error watching Caddy log:', err);
  });
}

const PORT = process.env.PORT || 4000;
server.listen(PORT, () => {
  console.log(`NORAD Backend running on port ${PORT}`);
});
