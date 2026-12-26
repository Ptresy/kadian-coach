import assert from 'node:assert/strict';
import { test } from 'node:test';

const store = new Map();
globalThis.localStorage = {
  getItem: key => store.get(key) ?? null,
  setItem: (key, value) => store.set(key, value),
  removeItem: key => store.delete(key),
};
globalThis.window = { setTimeout, clearTimeout, location:{origin:'https://local.test'} };
const { loadStudyState, setToken, APIError } = await import('../src/api.ts');
const expected = { progress: { sessions:0, concepts:[],week:[] }, sessions:[], variants:[], documents:[] };

function fixture(respond) {
  setToken('local-student');
  const paths = [];
  globalThis.fetch = async (url, options) => {
    const part = url.split('/api/')[1];
    paths.push(part);
    assert.equal(options.headers.Authorization, 'Bearer local-student');
    return respond(part);
  };
  return paths;
}

test('an ordinary refresh makes one authenticated request', async () => {
  const requests = fixture(() => Response.json(expected));
  assert.deepEqual(await loadStudyState(), expected);
  assert.deepEqual(requests, ['study-state']);
});

test('a missing endpoint on an earlier server uses the four public views', async () => {
  for (const status of [404,405]) {
    const requests = fixture(path => path === 'study-state' ? new Response(null, { status }) : Response.json(expected[path]));
    assert.deepEqual(await loadStudyState(), expected);
    assert.deepEqual(requests, ['study-state','progress','sessions','variants','documents']);
  }
});

test('do not repeat requests on service errors, limits, damaged state or a lost connection', async () => {
  for (const status of [401,403,429,500,503]) {
    const requests = fixture(() => Response.json({detail:'稍后重试'}, { status }));
    await assert.rejects(loadStudyState(), err => err instanceof APIError && err.status === status);
    assert.deepEqual(requests, ['study-state']);
  }
  for (const respond of [() => Response.json({...expected,variants:null}), () => { throw new Error('offline'); }]) {
    const requests = fixture(respond);
    await assert.rejects(loadStudyState());
    assert.deepEqual(requests, ['study-state']);
  }
});

test('a changed identity cancels both paths', async () => {
  for (const status of [200,404]) {
    const requests = fixture(() => {
      setToken('a-different-student');
      return Response.json(expected, { status });
    });
    await assert.rejects(loadStudyState());
    assert.deepEqual(requests,['study-state']);
  }
});

test('a short server delay is readable on Android and AI quota details stay intact', async () => {
  for (const delay of ['1','29','60','0','-1','Infinity','3000','22.3']) {
    fixture(() => Response.json({detail:'保留服务端说明'}, {status:429, headers:{'Retry-After':delay}}));
    await assert.rejects(loadStudyState(), err =>
      err.message==='保留服务端说明' && err.retryAfter=== (['1','29','60'].includes(delay)?Number(delay):undefined));
  }
  fixture(() => new Response('Too many requests',{status:429}));
  await assert.rejects(loadStudyState(), /网络请求较多/);
});
