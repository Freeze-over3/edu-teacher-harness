const target = process.argv[2] || 'http://127.0.0.1:9222';
const list = await (await fetch(target + '/json')).json();
const page = list.find((item) => item.type === 'page') || list[0];
const socket = new WebSocket(page.webSocketDebuggerUrl);
let nextId = 1;
const pending = new Map();
const events = [];
socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) { pending.get(message.id)(message); pending.delete(message.id); return; }
  events.push(message);
});
await new Promise((resolve, reject) => { socket.addEventListener('open', resolve); socket.addEventListener('error', reject); });
const send = (method, params = {}) => new Promise((resolve) => { const id = nextId++; pending.set(id, resolve); socket.send(JSON.stringify({ id, method, params })); });
const evaluate = async (expression) => {
  const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  return result.result && result.result.result ? result.result.result.value : result;
};
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
await send('Runtime.enable');
await send('Network.enable');

await evaluate(`(() => { const item=[...document.querySelectorAll('button,a,[role="tab"]')].find(e=>e.textContent.trim()==='备课'); if(item) item.click(); return 'nav'; })()`);
await sleep(1200);
const plan = await evaluate(`(async () => {
  const plans = (await (await fetch('/edu/api/lesson-plans?limit=50')).json()).items || [];
  for (const plan of plans) {
    const files = (await (await fetch('/edu/api/lesson-plans/' + plan.id + '/files')).json()).items || [];
    if (files.length > 0) return { planId: plan.id, title: plan.title };
  }
  return null;
})()`);
await evaluate(`(() => {
  const title = ${JSON.stringify(plan && plan.title || '')};
  const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes(title));
  if (button) button.click();
  return 'picked';
})()`);
await sleep(1200);
const clicked = await evaluate(`(() => {
  const links = [...document.querySelectorAll('a')].filter((item) => item.textContent.trim() === '下载');
  if (!links.length) return 'no download link';
  links[0].click();
  return 'download clicked, count=' + links.length;
})()`);
console.log('CLICK', JSON.stringify(clicked));
await sleep(2500);
for (const event of events) {
  if (event.method === 'Network.responseReceived' && event.params.response.url.includes('/files/')) {
    console.log('HTTP', event.params.response.status, event.params.response.url);
  }
  if (event.method === 'Runtime.exceptionThrown') {
    console.log('EXCEPTION', JSON.stringify(event.params.exceptionDetails && event.params.exceptionDetails.exception));
  }
}
socket.close();
