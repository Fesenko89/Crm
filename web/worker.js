// Python-частина СРМ у браузері. База лежить в IndexedDB цього браузера.
const V = '314.0.8', DIR = '/crm-demo';
const FILES = ['core', 'extra', 'more', 'plus', 'schema', 'seed', 'server', 'values', 'web/bridge'];
let py, handle, timer, chain;
const step = t => postMessage({step: t});
const sync = load => new Promise((ok, no) => py.FS.syncfs(load, e => e ? no(e) : ok()));
const save = () => { clearTimeout(timer); timer = setTimeout(() => { chain = chain.then(() => sync(false)).catch(console.error); }, 400); };

async function start(role) {
  step('Завантажую програму, близько 7 МБ…');
  const {loadPyodide} = await import(`https://cdn.jsdelivr.net/pyodide/v${V}/full/pyodide.mjs`);
  const src = Promise.all(FILES.map(async f => { const r = await fetch(`../${f}.py`); if (!r.ok) throw new Error(`немає файлу ${f}.py`); return [f.split('/').pop(), await r.text()]; }));
  py = await loadPyodide();
  py.FS.mkdirTree('/app'); py.FS.mkdirTree(DIR);
  for (const [f, t] of await src) py.FS.writeFile(`/app/${f}.py`, t);
  py.FS.mount(py.FS.filesystems.IDBFS, {}, DIR);
  await sync(true);
  step('Готую базу з вигаданими даними…');
  py.runPython('import sys; sys.path.insert(0, "/app")');
  const b = py.pyimport('bridge');
  b.start(DIR, role);
  handle = b.handle;
  await sync(false);
  setInterval(() => { chain = chain.then(() => b.tick()).catch(console.error); }, 60000);
}

async function run({id, method, url, body, reset}) {
  if (reset) {
    clearTimeout(timer);
    py.pyimport('bridge').wipe();
    await sync(false);
    return postMessage({id});
  }
  const p = handle(method, url, body), [code, type, name, bytes] = p.toJs();
  p.destroy();
  postMessage({id, code, type, name, body: bytes});
  if (method !== 'GET') save();
}

onmessage = ({data: d}) => {
  if (d.start) chain = start(d.start).catch(e => { console.error(e); postMessage({fail: String(e.message || e).trim().split('\n').pop()}); throw e; });
  else chain = chain.then(() => run(d));
};
