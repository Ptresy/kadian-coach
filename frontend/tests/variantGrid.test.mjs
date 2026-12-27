import assert from 'node:assert/strict';
import test from 'node:test';
import {isGridShape, isGridDraft, openGrid, readBlock, resizeGrid, cellProblem, formatGrid} from '../src/variantGrid.ts';
import {StudyDrafts} from '../src/studyDrafts.ts';
import {DraftEdit} from '../src/draftEdit.ts';

test('read the whole clipboard as a grid or retain the draft without guessing a missing cell', () => {
  for (const text of ['[[1,-2],[3/4,0]]','[1 -2; 3/4 0]', '1\t-2\r\n3/4\t0\r\n',
    '１，−２；３ ／ ４，０', '1,-2\n3 / 4,0', '1 -2\n3/4 0']) {
    const grid = openGrid([2,2], text);
    assert.deepEqual(grid.cells,['1','-2','3/4','0'],text);
    assert.equal(grid.original,text);
    assert.equal(formatGrid(grid,[2,2]),'[[1,-2],[3/4,0]]');
  }
  for (const text of ['1 2 3 4','[[1,2,3,4]]','1\t\t2\n3\t4','\t1\t2\n3\t4','1\t2\n3\t4\t',
    '[1 2; 3]','[1 2; 3 4;]', '1 - 2\n3 4', '[1,2;3,4]^T','[1,2;\n3,4]',
    '1 2\n\n3 4', '1,2\n3,1/0','1 2\n3 4a','[[1,2],[3,4]] = 0','A=[1,2;3,4]', '1,2;;3,4']) {
    assert.equal(readBlock(text,[2,2]),undefined,text);
    const grid = openGrid([2,2],text);
    assert.deepEqual(grid.cells,['','','','']);
    assert.equal(grid.original,text);
    assert.equal(formatGrid(grid,[2,2]),undefined);
  }
});

test('orientation follows the question only for a plain list, never for an explicit matrix',()=>{
  for (const text of ['(1,2)','1，2','(1,2)ᵀ','1\n2','[[1],[2]]','[1;2]']) {
    assert.equal(formatGrid(openGrid([2,1],text),[2,1]),'[[1],[2]]',text);
  }
  assert.equal(formatGrid(openGrid([1,2],'1，2'),[1,2]),'[[1,2]]');
  for (const [wrong,shape] of [['[[1,2]]',[2,1]],['[[1],[2]]',[1,2]],['(1,2)ᵀ',[1,2]],
    ['[1;2]^T',[2,1]],['1,2,3',[2,1]],['(1,2) extra',[2,1]],['x=1,y=2',[2,1]]]) {
    assert.equal(readBlock(wrong,shape),undefined);
  }
  assert.equal(formatGrid(openGrid([1,1],'−3/4'),[1,1]),'[[-3/4]]');
});

test('basis width is never inferred from a solution and reducing it cannot discard a cell',()=>{
  const first=openGrid([3,null],'');
  assert.equal(first.width,1);
  const filled={...first,cells:['1','-2','3']};
  const wider=resizeGrid(filled,3);
  assert.deepEqual(wider.cells,['1','','','-2','','','3','','']);
  assert.deepEqual(resizeGrid(wider,1),filled);
  wider.cells[5]='0';
  assert.equal(resizeGrid(wider,2),undefined);
  assert.equal(resizeGrid(filled,4),undefined);
  assert.equal(resizeGrid(filled,0),undefined);
  assert.equal(formatGrid(wider,[3,null]),undefined);
  const pasted=openGrid([3,null],'1 2; 3 4; 5 6');
  assert.equal(pasted.width,2);
  assert.equal(formatGrid(pasted,[3,null]),'[[1,2],[3,4],[5,6]]');
  assert.equal(formatGrid(pasted,[3,1]),undefined);
});

test('empty is not zero, invalid fractions and excessive values remain editable but cannot be applied',()=>{
  for (const v of ['','1/','1/0','２／０','-1 / -0','3²','10e2','100000001','.','1x']) {
    assert.ok(cellProblem(v));
    const grid={...openGrid([2,1],''),cells:['1',v]};
    assert.equal(formatGrid(grid,[2,1]),undefined);
  }
  assert.match(cellProblem('1/0'),/分母/);
  assert.equal(formatGrid({...openGrid([2,1],''),cells:['０','−１ / −２']},[2,1]),'[[0],[1/2]]');
});

test('bound persisted cell drafts and retain the previous answer for cancel',()=>{
  const draft=openGrid([2,2],'original');
  assert.ok(isGridDraft(draft,[2,2]));
  assert.equal(isGridDraft(draft,[2,1]),false);
  for(const shape of [null,[],[0,2],[2],[1,8],[2,0],[2.5,1],['2',1],[4,4,4]])assert.equal(isGridShape(shape),false);
  for(const edit of [{rows:5},{width:-1},{mode:null},{cells:[1,2,3,4]},{cells:['a'.repeat(33),'','','']},{original:5},{original:'x'.repeat(801)}]){
    assert.equal(isGridDraft({...draft,...edit}),false);
  }
});

test('part-filled grids resume on the shelf and stale tabs cannot erase newer writing',()=>{
  const mem = new Map();
  globalThis.localStorage = {get length(){return mem.size;},key:i=>[...mem.keys()][i],
    getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,v),removeItem:k=>mem.delete(k)};
  try {
    const drafts = new StudyDrafts('visitor','server');
    const key='independent:one';
    const a=new DraftEdit(drafts,key),b=new DraftEdit(drafts,key);
    a.open();
    const draft=openGrid([2,1],'');
    assert.equal(a.save(draft),'saved');
    assert.equal(drafts.list().length,0);
    draft.cells[0]='-1/';
    assert.equal(a.save(draft),'saved');
    assert.deepEqual(b.open(),draft);
    assert.equal(drafts.list()[0].id,'one');
    assert.equal(new StudyDrafts('second','server').list().length,0);
    assert.equal(a.save('3,4'),'saved');
    assert.equal(b.save(undefined),'conflict');
    assert.equal(b.save(draft),'conflict');
    assert.equal(drafts.read(key),'3,4');
  } finally { delete globalThis.localStorage; }
});
