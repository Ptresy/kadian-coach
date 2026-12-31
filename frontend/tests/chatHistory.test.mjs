import assert from 'node:assert/strict';
import { test, beforeEach } from 'node:test';
import { ChatArchive, empty, snapshot, fallbackCheck } from '../src/chatHistory.ts';
import { exerciseTopic, makeRequest, paperTopic } from '../src/aiChat.ts';
import { StudyDrafts } from '../src/studyDrafts.ts';

function storage() {
  const map = new Map();
  return {
    get length() {
      return map.size;
    },
    key: (i) => [...map.keys()][i],
    getItem: (key) => map.get(key) ?? null,
    setItem: (key, value) => map.set(key, value),
    removeItem: (key) => map.delete(key),
  };
}
const store = (user = 'alice', service = 'a') => new ChatArchive(new StudyDrafts(user, service).chatPrefix);
const task = exerciseTopic(
  { id: 'det-01', title: '行列式', prompt: '算', latex: 'A' },
  ['first step'],
  false,
  1,
  'secret-id',
);
const one = () => ({ ...empty('free'), draft: '继续讲讲', turns: [{ question: '秩', answer: '例子' }] });
beforeEach(() => {
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: storage() });
  Object.defineProperty(globalThis, 'sessionStorage', { configurable: true, value: storage() });
  globalThis.window = { localStorage, sessionStorage };
});
test('only a matching, bounded local check can appear on a failed question', () => {
  const valid = { state: 'ok', line: 0, title: '矩阵的迹', detail: '4' };
  assert.deepEqual(fallbackCheck({...valid, answer: 'ignored'},'free'), valid);
  const step = {...valid, line:1, state:'issue'};
  assert.deepEqual(fallbackCheck(step, 'steps', task),step);
  assert.equal(fallbackCheck(step,'free'),undefined);
  assert.equal(fallbackCheck(step,'problem',task),undefined);
  assert.equal(fallbackCheck(step,'steps',{...task,unconfirmed:true}),undefined);
  assert.equal(fallbackCheck(step,'steps',{...task,ref:{attempt_id:'a',index:1}}),undefined);
  assert.equal(fallbackCheck({...step,line:2},'steps',task),undefined);
  for (const input of [null,false,[],{},'ok',{...valid,line:-1},{...valid,state:'bad'},
    {...valid,detail:'x'.repeat(381)}, {...valid,title:4}, {...valid,line:'0'}])
    assert.equal(fallbackCheck(input,'free'),undefined);
});
test('reload restores unsent input and turns without reusing consent or failure state', () => {
  const saved = store().save({ ...one(), approved: 'yes', error: 'failed',
    fallback: {state:'ok',line:0,title:'temporary',detail:'4'} });
  const restored = store().resume();
  assert.equal(restored.id, saved.id);
  assert.deepEqual(makeRequest('free', undefined, restored.turns, restored.draft).history, [
    { question: '秩', answer: '例子' },
  ]);
  assert.equal(restored.draft, '继续讲讲');
  assert.equal(restored.approved, undefined);
  assert.equal(restored.error, undefined);
  assert.equal(restored.fallback, undefined);
  assert.equal(store('bob').resume(), undefined);
  assert.equal(store('alice', 'b').resume(), undefined);
  assert.ok(store('').save(one()).warning);
});
test('history never contains raw upload keys, unconfirmed OCR, or unapproved exercise work', () => {
  const question = store().save({ ...one(), mode: 'problem', topic: snapshot('problem', task, true) });
  const draft = store().save({ ...one(), mode: 'steps', topic: snapshot('steps', task) });
  const pending = store().save({
    ...one(),
    mode: 'steps',
    topic: snapshot('steps', { ...task, unconfirmed: true }, true),
  });
  for (const t of [draft, pending, question]) assert.deepEqual(t.topic.steps, []);
  const confirmed = store().save({ ...one(), mode: 'steps', topic: snapshot('steps', task, true) });
  assert.deepEqual(store().resume().topic.steps, task.steps);
  const raw = localStorage.getItem(store().prefix + confirmed.id);
  assert.ok(!raw.includes('secret-id'));
});
test('paper history includes only the chosen question and confirmed work', () => {
  const topic = paperTopic(
    'a'.repeat(32),
    1,
    { title: '计算', latex: 'x', prompt: '求值', parts: [{ label: 'A', answer: 'secret' }] },
    { cells: [['1']], work: 'x=1' },
  );
  store().save({ ...one(), mode: 'steps', topic: snapshot('steps', topic, true) });
  const recovered = store().resume();
  assert.ok(!JSON.stringify(recovered).includes('secret'));
  assert.deepEqual(recovered.topic.steps, ['A = 1', 'x=1']);
  assert.deepEqual(recovered.topic.ref, topic.ref);
});
test('a stale tab cannot overwrite a revision or revive a removed record', () => {
  const chat = store().save(one());
  const next = store().save({ ...chat, draft: '另一个页面' });
  assert.ok(store().save(chat).warning);
  assert.equal(store().remove(chat), false);
  assert.equal(store().resume().draft, next.draft);
  assert.equal(store().remove(next), true);
  assert.ok(store().save(next, false).warning);
  assert.equal(store().list().chats.length, 0);
});
test('focus, clear and logout are isolated per account and leave unrelated data alone', () => {
  const a = store(),
    b = store('bob');
  const first = a.save(one());
  a.save(one());
  b.save(one());
  a.focus(first.id);
  assert.equal(a.resume().id, first.id);
  a.focus('');
  assert.equal(a.resume(), undefined);
  const drafts = new StudyDrafts('alice', 'a');
  drafts.write('independent:test', '123');
  a.remove('all');
  assert.equal(a.list().chats.length, 0);
  assert.equal(drafts.read('independent:test'), '123');
  a.save(one());
  drafts.clean(true);
  assert.equal(a.list().chats.length, 0);
  assert.equal(b.list().chats.length, 1);
});
test('limits history, discards expired and corrupt entries, surfaces full storage', () => {
  const book = store();
  for (let i = 0; i < 32; i++) book.save(one());
  assert.equal(book.list().chats.length, 30);
  const key = book.prefix + book.resume().id;
  const raw = JSON.parse(localStorage.getItem(key));
  localStorage.setItem(key, JSON.stringify({ ...raw, until: Date.now() - 10 }));
  localStorage.setItem(book.prefix + 'broken', '{');
  assert.equal(book.list().chats.length, 29);
  assert.equal(book.resume(), undefined);
  localStorage.setItem = () => {
    throw Error('quota');
  };
  const failed = book.save(one());
  assert.ok(failed.warning);
  assert.equal(failed.draft, '继续讲讲');
});
test('clearing an unsent draft removes it without leaving empty rows behind', () => {
  const a = store();
  const first = a.save({ ...empty('free'), draft: 'x' });
  assert.ok(first.modified);
  assert.equal(a.save({ ...first, draft: ' ' }).modified, 0);
  assert.equal(a.list().chats.length, 0);
});


test('核对摘要随本次草稿归档，追问只发送当前步骤和旧问答', async () => {
  const { makeRequest, nextQuestions }=await import('../src/aiChat.ts');
  const check={state:'issue',line:2,title:'代回检查',detail:'第 2 个方程不符合。'};
  const turn={question:'哪里不对',answer:'先看第二式。',check};
  store().save({...one(),mode:'steps',topic:snapshot('steps',task,true),turns:[turn]});
  const saved=store().resume();
  assert.deepEqual(saved.turns[0].check,check);
  const request=makeRequest('steps',task,saved.turns,'我改过了，帮我再看一遍');
  assert.deepEqual(request.history,[{question:turn.question,answer:turn.answer}]);
  assert.match(nextQuestions(check)[0][1],/第 2 步/);
  assert.match(nextQuestions({...check,state:'ok',line:0})[0][1],/为什么/);
  assert.match(nextQuestions({...check,state:'pending'})[0][1],/补充/);
  const before={...saved,turns:[{...turn,check:{...check,detail:{not:'text'}}}]};
  store().save(before);
  assert.equal(store().resume().turns[0].check,undefined);
});


test('自由提问验算与讲解分别恢复，重新发送时不带旧的数学判断', async()=>{
  const {nextQuestions,makeRequest,tokens}=await import('../src/aiChat.ts');
  const check={state:'ok',line:0,title:'逆矩阵',detail:'\\[\\begin{pmatrix}2&3\\\\1&4\\end{pmatrix}\\]双向验算。'};
  const turn={question:'求逆',answer:'消元',truncated:false,check};
  store().save({...one(),turns:[turn]});
  const row=store().resume();
  assert.deepEqual(row.turns,[turn]);
  assert.equal(tokens(row.turns[0].check.detail)[0].type,'block');
  assert.deepEqual(makeRequest('free',undefined,row.turns,'再求秩').history,[{question:'求逆',answer:'消元'}]);
  assert.equal(nextQuestions(check,true)[0][0],'展开步骤');
});


test('本站重新验算的来源标注随记录保存，追问不会回传核验字段', () => {
  const check={state:'ok',line:0,title:'特征多项式',detail:'按主子式核对'};
  const turn={question:'求矩阵的特征多项式',answer:'按本站结果重新计算。',truncated:false,check,origin:'site'};
  store().save({...one(),turns:[turn]});
  const row=store().resume();
  assert.deepEqual(row.turns,[turn]);
  const history=makeRequest('free',undefined,row.turns,'为什么？').history;
  assert.deepEqual(history,[{question:turn.question,answer:turn.answer}]);
  for(const extra of [{check:undefined},{truncated:true},{origin:'other'}]){
    store().save({...one(),turns:[{...turn,...extra}]});
    assert.equal(store().resume().turns[0].origin,undefined);
  }
})


test('自由提问逐行不相等的验算也能恢复，不混入作答步骤和未确定的核对', () => {
  const check = {state:'issue', line:0, title:'特征值不对应', detail:'第 2 行不相等。'};
  const turn = {question:'v=(0,1) 对吗？', answer:'代回原矩阵。', truncated:false, check, origin:'site'};
  store().save({...one(), turns:[turn]});
  const restored = store().resume().turns;
  assert.deepEqual(restored,[turn]);
  assert.deepEqual(makeRequest('free',undefined,restored,'如何修改？').history,
    [{question:turn.question,answer:turn.answer}]);
  for(const extra of [{line:1},{state:'pending'}]){
    store().save({...one(),turns:[{...turn,check:{...check,...extra}}]});
    assert.equal(store().resume().turns[0].check,undefined);
    assert.equal(store().resume().turns[0].origin,undefined);
  }
});

test('课程资料引用随对话保存，并可带资料发送', () => {
  const sources = [{name:'讲义.pdf', page:2, excerpt:'矩阵可逆的充要条件是 det(A) ≠ 0。'}];
  const turn = {question:'可逆条件？', answer:'看第 2 页。', truncated:false, sources};
  const saved = store().save({...one(), turns:[turn]});
  assert.ok(saved.id);
  assert.deepEqual(store().resume().turns, [turn]);
  assert.deepEqual(
    makeRequest('free', undefined, store().resume().turns, '再解释一下', 'a'.repeat(32)).document_id,
    'a'.repeat(32),
  );
  store().save({...one(), turns:[{...turn, sources:[{name:'讲义.pdf', page:0, excerpt:'x'}]}]});
  assert.equal(store().resume().turns[0].sources, undefined);
});
