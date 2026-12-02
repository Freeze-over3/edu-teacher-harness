import { writeFileSync } from 'node:fs';
const target = process.argv[2] || 'http://127.0.0.1:9222';
const out = process.argv[3] || 'tmp/classroom-shot.png';
const list = await (await fetch(target + '/json')).json();
const page = list.find((item) => item.type === 'page') || list[0];
const socket = new WebSocket(page.webSocketDebuggerUrl);
let nextId = 1;
const pending = new Map();
socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) { pending.get(message.id)(message); pending.delete(message.id); }
});
await new Promise((resolve, reject) => { socket.addEventListener('open', resolve); socket.addEventListener('error', reject); });
const send = (method, params = {}) => new Promise((resolve) => {
  const id = nextId++;
  pending.set(id, resolve);
  socket.send(JSON.stringify({ id, method, params }));
});
const result = await send('Page.captureScreenshot', { format: 'png' });
writeFileSync(out, Buffer.from(result.result.data, 'base64'));
console.log(out);
socket.close();
