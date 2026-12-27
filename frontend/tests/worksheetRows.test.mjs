import { test } from 'node:test';
import assert from 'node:assert/strict';
import { editorLine, matchWorksheet, reference, worksheetRows } from '../src/worksheetRows.ts';
import { exerciseTopic, makeRequest } from '../src/aiChat.ts';
import { snapshot } from '../src/chatHistory.ts';

test('map empty and duplicate lines by position, not by value', () => {
  const source = [' ', '1=1', '\t', '1=1', ' 1=2 ', '', ''];
  const sheet = worksheetRows(source);
  assert.deepEqual(sheet.numbers, [2,4,5]);
  assert.equal(sheet.resume, 6);
  assert.equal(editorLine(sheet, 2), 4);
  assert.equal(reference(sheet, 2),'原稿第 4 步（答疑第 2 步）');
  assert.equal(reference(sheet, 0),'');
  assert.equal(reference(undefined, 2),'第 2 步');
  assert.equal(worksheetRows(['','']).resume,1);
  assert.equal(worksheetRows(['1=1','1=2']).resume,2);
  assert.equal(worksheetRows([]).resume,0);
});

test('missing, incomplete or changed snapshots have no editor destination', () => {
  const steps = ['x+y=3','2x+3y=8'];
  const sheet = worksheetRows(['',...steps], () => { throw Error('unexpected navigation'); });
  assert.equal(matchWorksheet(sheet, [...steps], steps),sheet);
  assert.equal(matchWorksheet(sheet, steps, [...steps].reverse()),undefined);
  assert.equal(matchWorksheet(sheet, steps, steps.slice(0,1)),undefined);
  assert.equal(matchWorksheet(sheet, [], []),undefined);
  assert.equal(matchWorksheet(undefined, steps, steps),undefined);
  assert.equal(matchWorksheet(worksheetRows(['']), steps, steps),undefined);
});

test('extra rows and editor links are never serialized in messages, consent or chat snapshots', () => {
  const task = { id:'det-01', prompt:'计算', title:'行列式', latex:'A' };
  const compact = ['1=1','1=2'];
  const spaced = ['1=1','', '  ', '1=2'];
  const a = exerciseTopic(task, compact, false, 1);
  const b = exerciseTopic(task, spaced, false, 1);
  assert.deepEqual(a,b);
  for (const mode of ['steps','problem','free']) {
    assert.deepEqual(makeRequest(mode,a,[],'怎么做'),makeRequest(mode,b,[],'怎么做'));
    assert.deepEqual(snapshot(mode,a,true),snapshot(mode,b,true));
  }
  assert.notDeepEqual(worksheetRows(compact).numbers,worksheetRows(spaced).numbers);
});
