const target = process.argv[2] || 'http://127.0.0.1:9222';
const expression = process.argv[3] || 'document.title + "\\n" + document.body.innerText.slice(0, 2000)';

const list = await (await fetch(target + '/json')).json();
const page = list.find((item) => item.type === 'page') || list[0];
if (!page) throw new Error('no page target');
const socket = new WebSocket(page.webSocketDebuggerUrl);
let nextId = 1;
const pending = new Map();
socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
});
await new Promise((resolve, reject) => {
  socket.addEventListener('open', resolve);
  socket.addEventListener('error', reject);
});
const send = (method, params = {}) => new Promise((resolve) => {
  const id = nextId++;
  pending.set(id, resolve);
  socket.send(JSON.stringify({ id, method, params }));
});
const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
console.log(JSON.stringify(result.result && result.result.result ? result.result.result.value : result, null, 2));
socket.close();
