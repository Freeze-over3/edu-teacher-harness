const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync(process.argv[2] || 'packages/client-education/lib/client.js', 'utf8');
let factory = null;
const registered = [];
const h = (type, props, ...children) => {
  if (typeof type === 'function') {
    return type({ ...(props || {}), children });
  }
  return { type, props, children };
};
const React = {
  createElement: h,
  useState: (init) => [typeof init === 'function' ? init() : init, () => {}],
  useEffect: () => {},
  useRef: (init) => ({ current: init }),
  useCallback: (fn) => fn,
  useMemo: (fn) => fn(),
};
const ctx = {
  slots: {
    inject: (_name, fn) => fn(),
    register: (spec, comp) => registered.push({ spec, comp }),
  },
  sessions: {},
  uiWorkspace: {},
};
const document = {
  head: { appendChild: () => {} },
  getElementById: () => null,
  createElement: () => ({ set textContent(v) {}, set id(v) {}, appendChild() {} }),
  addEventListener: () => {},
  removeEventListener: () => {},
};
const window = { __ModuleLoader__: { load: (def) => { factory = def.factory; } }, addEventListener: () => {}, removeEventListener: () => {}, innerHeight: 800 };
const sandbox = { window, document, console, setTimeout, clearTimeout, fetch: () => new Promise(() => {}) };
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const moduleObj = factory((name) => (name === 'react' ? React : {}));
moduleObj.apply(ctx);

for (const entry of registered.filter((item) => item.spec && item.spec.name === 'main')) {
  try {
    entry.comp({});
    console.log('OK', entry.spec.key);
  } catch (error) {
    console.log('FAIL', entry.spec.key, error && error.stack ? error.stack.split('\n').slice(0, 4).join(' | ') : error);
  }
}
