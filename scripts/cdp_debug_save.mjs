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
  if (result.result && result.result.exceptionDetails) return { error: result.result.exceptionDetails.text };
  return result.result && result.result.result ? result.result.result.value : result;
};
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
await send('Runtime.enable');

// 替换保存对话框，记录调用而不弹真实窗口
await evaluate(`(() => {
  window.__saved = [];
  window.showSaveFilePicker = async (options) => {
    window.__saved.push(options && options.suggestedName);
    return { createWritable: async () => ({ write: async () => {}, close: async () => { window.__saved.push('closed'); } }) };
  };
  return 'patched';
})()`);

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
  const buttons = [...document.querySelectorAll('button')].filter((item) => item.textContent.trim() === '下载');
  if (!buttons.length) return 'no download button';
  buttons[0].click();
  return 'clicked download';
})()`);
await sleep(2500);
console.log('CLICK', JSON.stringify(clicked));
console.log('SAVED', JSON.stringify(await evaluate(`window.__saved`)));
const errors = events.filter((event) => event.method === 'Runtime.exceptionThrown').map((event) => event.params.exceptionDetails && event.params.exceptionDetails.exception && event.params.exceptionDetails.exception.description);
console.log('ERRORS', JSON.stringify(errors.slice(0, 3)));
socket.close();
