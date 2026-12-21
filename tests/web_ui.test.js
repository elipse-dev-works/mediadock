const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const i18nSource = fs.readFileSync(path.join(root, 'static/i18n.js'), 'utf8');

test('every interface text key exists in both languages', () => {
  const dictionarySource = i18nSource.split('const storedLanguage')[0];
  const translations = vm.runInNewContext(`${dictionarySource}\ntranslations`);
  const html = fs.readFileSync(path.join(root, 'static/index.html'), 'utf8');
  const app = fs.readFileSync(path.join(root, 'static/app.js'), 'utf8');
  const used = new Set([...html.matchAll(/data-i18n(?:-aria|-alt|-placeholder)?="([^"]+)"/g)].map(match => match[1]));
  for (const match of app.matchAll(/\bt\('([^']+)'/g)) used.add(match[1]);
  for (const key of used) {
    assert.equal(typeof translations.ru[key], 'string', `Russian: ${key}`);
    assert.equal(typeof translations.en[key], 'string', `English: ${key}`);
  }
  assert.deepEqual(Object.keys(translations.ru).sort(), Object.keys(translations.en).sort());
});

test('system theme follows OS and explicit choices override it', () => {
  const storage = new Map();
  const elements = {languageSelect: {addEventListener() {}, value: ''}, themeSelect: {addEventListener() {}, value: ''}};
  const media = {matches: false, addEventListener(_type, handler) { this.onchange = handler; }};
  const document = {
    documentElement: {dataset: {}, lang: ''}, title: '',
    querySelector() { return {content: ''}; }, querySelectorAll() { return []; },
    getElementById(id) { return elements[id]; }, dispatchEvent() {},
  };
  const context = vm.createContext({
    document, localStorage: {getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value)},
    navigator: {language: 'en-US'}, matchMedia: () => media, Event: class Event {},
  });
  vm.runInContext(i18nSource, context);
  assert.equal(document.documentElement.dataset.theme, 'light');
  assert.equal(document.documentElement.lang, 'en');
  vm.runInContext("setTheme('dark'); setLanguage('ru')", context);
  assert.equal(document.documentElement.dataset.theme, 'dark');
  assert.equal(document.documentElement.lang, 'ru');
  vm.runInContext("setTheme('system')", context);
  media.matches = true;
  media.onchange();
  assert.equal(document.documentElement.dataset.theme, 'dark');
  assert.equal(storage.get('mediadock.theme'), 'system');
  vm.runInContext("setLanguage('en')", context);
  const lockMessage = vm.runInContext("translateServerText('Закройте Edge на пару секунд и нажмите «Повторить». После сохранения файла браузер можно снова открыть.')", context);
  assert.match(lockMessage, /Close Edge.*Retry/);
});

test('player queue defaults to the current type and can include all finished files', () => {
  const source = fs.readFileSync(path.join(root, 'static/app.js'), 'utf8');
  const start = source.indexOf('function playableFiles()');
  const end = source.indexOf('function renderPlayerQueue()', start);
  const scope = {value: 'same'};
  const context = vm.createContext({
    state: {playerMode: 'audio_only', jobs: [
      {id: 'video', mode: 'video_only', status: 'done', created_at: 3, files: ['v.mp4']},
      {id: 'second', mode: 'audio_only', status: 'done', created_at: 2, files: ['b.mp3']},
      {id: 'pending', mode: 'audio_only', status: 'downloading', created_at: 4, files: ['partial.mp3']},
      {id: 'first', mode: 'audio_only', status: 'done', created_at: 1, files: ['a.mp3']},
    ]},
    $: () => scope,
  });
  vm.runInContext(source.slice(start, end), context);
  assert.deepEqual(JSON.parse(vm.runInContext('JSON.stringify(playableFiles().map(item => item.key))', context)), ['first:0', 'second:0']);
  scope.value = 'all';
  assert.deepEqual(JSON.parse(vm.runInContext('JSON.stringify(playableFiles().map(item => item.key))', context)), ['first:0', 'second:0', 'video:0']);
});

test('player fits wide and portrait video inside the available screen', () => {
  const source = fs.readFileSync(path.join(root, 'static/app.js'), 'utf8');
  const start = source.indexOf('function fitVideoFrame(');
  const end = source.indexOf('function attachAmbient(', start);
  const context = vm.createContext({});
  vm.runInContext(source.slice(start, end), context);
  const scene = {clientWidth: 1920, clientHeight: 955, closest: () => null};
  const frame = {style: {}};
  vm.runInContext('fitVideoFrame', context)({videoWidth: 1920, videoHeight: 1080}, scene, frame);
  assert.equal(frame.style.width, '1498px');
  assert.equal(frame.style.height, '843px');
  vm.runInContext('fitVideoFrame', context)({videoWidth: 1080, videoHeight: 1920}, scene, frame);
  assert.equal(frame.style.width, '474px');
  assert.equal(frame.style.height, '843px');
  const defaultScene = {clientWidth: 1388, clientHeight: 929, closest: () => null};
  vm.runInContext('fitVideoFrame', context)({videoWidth: 1920, videoHeight: 1080}, defaultScene, frame);
  const defaultWidth = parseInt(frame.style.width, 10);
  const theaterScene = {clientWidth: 1906, clientHeight: 883, closest: () => ({})};
  vm.runInContext('fitVideoFrame', context)({videoWidth: 1920, videoHeight: 1080}, theaterScene, frame);
  assert.ok(parseInt(frame.style.width, 10) > defaultWidth, 'theater mode should enlarge the video frame');
});
