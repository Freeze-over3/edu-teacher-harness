const target = process.argv[2] || 'http://127.0.0.1:9222';
const list = await (await fetch(target + '/json')).json();
const page = list.find((item) => item.type === 'page') || list[0];
if (!page) throw new Error('no page target');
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
  if (['Runtime.exceptionThrown', 'Runtime.consoleAPICalled', 'Log.entryAdded', 'Network.responseReceived', 'Network.loadingFailed'].includes(message.method)) {
    events.push(message);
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
const evaluate = async (expression) => {
  const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (result.result && result.result.exceptionDetails) {
    return { error: result.result.exceptionDetails.text, details: result.result.exceptionDetails.exception };
  }
  return result.result && result.result.result ? result.result.result.value : result;
};

await send('Runtime.enable');
await send('Log.enable');
await send('Network.enable');

const found = await evaluate(`(async () => {
  const plans = (await (await fetch('/edu/api/lesson-plans?limit=50')).json()).items || [];
  for (const plan of plans) {
    const files = (await (await fetch('/edu/api/lesson-plans/' + plan.id + '/files')).json()).items || [];
    if (files.length > 0) return { planId: plan.id, title: plan.title, file: files[0] };
  }
  return null;
})()`);
console.log('FOUND', JSON.stringify(found));

if (found && found.planId) {
  const select = await evaluate(`(() => {
    const title = ${JSON.stringify(found.title)};
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes(title));
    if (!button) return 'plan button not found';
    button.click();
    return 'clicked plan';
  })()`);
  console.log('SELECT', JSON.stringify(select));
  await new Promise((resolve) => setTimeout(resolve, 1200));
  const clicked = await evaluate(`(() => {
    const buttons = [...document.querySelectorAll('button')].filter((item) => item.textContent.trim() === '预览');
    if (!buttons.length) return 'preview button not found';
    buttons[0].click();
    return 'clicked preview, count=' + buttons.length;
  })()`);
  console.log('CLICK', JSON.stringify(clicked));
  await new Promise((resolve) => setTimeout(resolve, 2500));
  const state = await evaluate(`(() => ({
    bodyHasPreview: document.body.innerText.includes('预览：'),
    textNear: document.body.innerText.slice(-1200),
  }))()`);
  console.log('STATE', JSON.stringify(state));
}

for (const event of events) {
  if (event.method === 'Runtime.exceptionThrown') {
    console.log('EXCEPTION', JSON.stringify(event.params.exceptionDetails && event.params.exceptionDetails.exception));
  } else if (event.method === 'Runtime.consoleAPICalled') {
    console.log('CONSOLE', event.params.type, JSON.stringify((event.params.args || []).map((arg) => arg.value || arg.description)));
  } else if (event.method === 'Log.entryAdded') {
    console.log('LOG', event.params.entry.level, event.params.entry.text);
  } else if (event.method === 'Network.responseReceived') {
    const response = event.params.response;
    if (response.status >= 400) console.log('HTTP', response.status, response.url);
  } else if (event.method === 'Network.loadingFailed') {
    console.log('FAILED', event.params.errorText, event.params.blockedReason || '');
  }
}
socket.close();
