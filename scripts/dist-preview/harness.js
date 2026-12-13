/* 教师工作台 · 预览引导：加载真实插件组件并逐页渲染。 */
(function () {
  var mod = window.__EDU_MODULE__;
  var React = window.React, ReactDOM = window.ReactDOM;
  var root = document.getElementById('root');
  var nav = document.getElementById('nav');
  if (!mod || !React || !ReactDOM) { root.textContent = '依赖未加载'; return; }
  var panels = [], labels = {};
  var ctx = {
    sessions: { create: function () { return Promise.resolve('session-1'); }, binding: function () {} },
    workspaces: { archiveSession: function () { return Promise.resolve(); }, unarchiveSession: function () { return Promise.resolve(); } },
    remote: { commands: { execute: function () { return Promise.resolve({ ok: true }); } }, session: { openWorkspacePath: function () {} } },
    fileActions: { canSaveAs: false, save: function () { return Promise.resolve({ status: 'requested' }); } },
    uiWorkspace: { openSession: function () {}, startSession: function () {}, pickDirectory: function () { return Promise.resolve(null); } },
    slots: {
      inject: function (name, fn) { try { fn(); } catch (error) { console.warn('slot inject failed:', name, error); } },
      register: function (options, Component) {
        if (options.name === 'main') panels.push({ key: options.key, Component: Component });
        if (options.name === 'sidebar.panellist' && typeof options.label === 'function') labels[options.id] = options.label();
        return function () {};
      }
    }
  };
  var exported = mod.factory(function (specifier) {
    if (specifier === 'react') return React;
    if (specifier === 'react-dom') return ReactDOM;
    if (specifier === '@deepseek-ai/dsh-client-ui-primitives') return { FileTypeIcon: function () { return null; }, fileSizeText: function (bytes) { return String(bytes == null ? '' : bytes); } };
    throw new Error('unexpected module: ' + specifier);
  });
  exported.apply(ctx);
  var current = panels.length ? panels[0].key : '';
  function renderNav() {
    nav.textContent = '';
    panels.forEach(function (panel) {
      var button = document.createElement('button');
      button.textContent = labels[panel.key] || panel.key;
      button.setAttribute('aria-current', panel.key === current ? 'true' : 'false');
      button.onclick = function () { current = panel.key; render(); };
      nav.appendChild(button);
    });
  }
  function render() {
    renderNav();
    root.textContent = '';
    var target = null;
    for (var i = 0; i < panels.length; i += 1) { if (panels[i].key === current) { target = panels[i]; break; } }
    if (!target) { root.textContent = '没有可渲染的页面'; return; }
    var element = React.createElement(target.Component, {});
    if (ReactDOM.createRoot) ReactDOM.createRoot(root).render(element);
    else ReactDOM.render(element, root);
  }
  render();
})();
