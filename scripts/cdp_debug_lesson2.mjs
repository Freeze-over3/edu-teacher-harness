const target = process.argv[2] || 'http://127.0.0.1:9222';
const list = await (await fetch(target + '/json')).json();
const page = list.find((item) => item.type === 'page') || list[0];
const socket = new WebSocket(page.webSocketDebuggerUrl);
let nextId = 1;
const pending = new Map();
const events = [];
socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
    return;
  }
  events.push(message);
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
const evaluate = async (expression) => {
  const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (result.result && result.result.exceptionDetails) {
    return { error: result.result.exceptionDetails.text };
  }
  return result.result && result.result.result ? result.result.result.value : result;
};
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

await send('Runtime.enable');
await send('Log.enable');
await send('Network.enable');

// 1. 打开备课页
const nav = await evaluate(`(() => {
  const candidates = [...document.querySelectorAll('button, a, [role="tab"], [role="button"]')];
  const item = candidates.find((element) => element.textContent.trim() === '备课');
  if (!item) return 'nav not found';
  item.click();
  return 'nav clicked';
})()`);
console.log('NAV', JSON.stringify(nav));
await sleep(1500);
console.log('PAGE', JSON.stringify(await evaluate(`document.body.innerText.slice(0, 300)`)));

// 2. 找到一个有文件的课程包并选中
const plan = await evaluate(`(async () => {
  const plans = (await (await fetch('/edu/api/lesson-plans?limit=50')).json()).items || [];
  for (const plan of plans) {
    const files = (await (await fetch('/edu/api/lesson-plans/' + plan.id + '/files')).json()).items || [];
    if (files.length > 0) return { planId: plan.id, title: plan.title, file: files[0] };
  }
  return null;
})()`);
console.log('PLAN', JSON.stringify(plan));

if (plan) {
  const picked = await evaluate(`(() => {
    const title = ${JSON.stringify(plan.title)};
    const buttons = [...document.querySelectorAll('button')];
    const match = buttons.find((item) => item.textContent.includes(title));
    if (!match) return 'plan item not found; buttons=' + buttons.map((b) => b.textContent.trim()).filter(Boolean).slice(0, 20).join('|');
    match.click();
    return 'plan picked';
  })()`);
  console.log('PICK', JSON.stringify(picked));
  await sleep(1500);

  const clicked = await evaluate(`(() => {
    const buttons = [...document.querySelectorAll('button')];
    const preview = buttons.filter((item) => item.textContent.trim() === '预览');
    if (!preview.length) return 'no preview button; buttons=' + buttons.map((b) => b.textContent.trim()).filter(Boolean).slice(0, 30).join('|');
    preview[0].click();
    return 'preview clicked, count=' + preview.length;
  })()`);
  console.log('CLICK', JSON.stringify(clicked));
  await sleep(2500);
  console.log('AFTER', JSON.stringify(await evaluate(`(() => ({
    hasPreviewPanel: document.body.innerText.includes('预览：'),
    tail: document.body.innerText.slice(-800),
  }))()`)));
}

const relevant = events.filter((event) => ['Runtime.exceptionThrown', 'Runtime.consoleAPICalled', 'Log.entryAdded', 'Network.responseReceived', 'Network.loadingFailed'].includes(event.method));
for (const event of relevant) {
  if (event.method === 'Runtime.exceptionThrown') {
    console.log('EXCEPTION', JSON.stringify(event.params.exceptionDetails && event.params.exceptionDetails.exception));
  } else if (event.method === 'Runtime.consoleAPICalled') {
    console.log('CONSOLE', event.params.type, JSON.stringify((event.params.args || []).map((arg) => arg.value || arg.description)));
  } else if (event.method === 'Log.entryAdded') {
    console.log('LOG', event.params.entry.level, event.params.entry.text, event.params.entry.url || '');
  } else if (event.method === 'Network.responseReceived') {
    const response = event.params.response;
    if (response.url.includes('/files/') || response.status >= 400) {
      console.log('HTTP', response.status, response.url);
    }
  } else if (event.method === 'Network.loadingFailed') {
    console.log('FAILED', event.params.errorText, event.params.blockedReason || '');
  }
}
socket.close();
