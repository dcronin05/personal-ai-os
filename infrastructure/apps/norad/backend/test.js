const { EventSource } = require('eventsource');
const url = 'https://stream.wikimedia.org/v2/stream/recentchange';
const es = new EventSource(url);
es.onopen = () => console.log('OPEN');
es.onerror = (e) => console.log('ERROR', e);
es.onmessage = (e) => { console.log('MSG'); process.exit(0); };
