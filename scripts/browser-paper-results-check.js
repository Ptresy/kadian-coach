async (page,base='http://127.0.0.1:18717/')=>{
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('A fresh browser context is required');
  const endpoint=new URL('api/',base).href;
  const account=page.waitForResponse(r=>r.url()===endpoint+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const errors=[];
  page.setDefaultTimeout(9600);
  page.on('pageerror',e=>errors.push(e.name));
  await page.emulateMedia({reducedMotion:'reduce'});
  const button=name=>page.getByRole('button',{name,exact:true});
  const click=async name=>button(name).click();
  const dialog=page.locator('.paper-dialog');
  const input=name=>dialog.getByRole('textbox',{name,exact:true});
  const check=(x,why)=>{if(!x)throw Error(why)};
  const waitFor=async selector=>page.locator(selector).first().waitFor();
  const shots=[];
  const snap=async name=>{
    await page.waitForTimeout(200);
    const shape=await page.evaluate(()=>{
      const scope=document.querySelector('.paper-dialog[open] .paper-frame')||document.documentElement;
      return {width:scope.scrollWidth,overflow:scope.scrollWidth-scope.clientWidth,
        errors:document.querySelectorAll('.katex-error').length,
        hidden:[...scope.querySelectorAll('.paper-question,.paper-input,.paper-transfer,.transfer-values,.answer-card,.paper-review,.paper-bottom,.paper-progress,.report-summary,.exam-blueprint,.assessment-tile')].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+2).map(e=>e.className)};
    });
    check(!shape.errors&&!shape.hidden.length&&shape.overflow<=1,'overflow '+name+' '+JSON.stringify(shape));
    await page.screenshot({path:'output/playwright/paper-results-'+name+'.png',animations:'disabled'});
    shots.push(name);
  };
  const openLIB=async()=>{await button('开始一次练习').waitFor();await click('手机导航：题库');await waitFor('.practice-switch');};
  const mocks=async()=>{await page.locator('.practice-switch button').last().click();await waitFor('.assessment-list .assessment-tile');};
  const jump=async i=>{await click('答题卡');await page.locator('.paper-number-grid button').nth(i-1).click();};
  await page.setViewportSize({width:390,height:844});await page.goto(base);
  const {user}=await (await account).json();
  if(!user?.guest)throw Error('Use a disposable QA guest');
  try{
  await openLIB();await mocks();
  await click('开始 A 卷');await waitFor('.paper-choices');
  const results=dialog.locator('.paper-part input[type="text"]');
  const work=dialog.locator('.process-copy textarea');
  const values=async expected=>{
    const got=await results.evaluateAll(nodes=>nodes.map(n=>n.value));
    check(JSON.stringify(got)===JSON.stringify(expected),'cells '+JSON.stringify(got));
  };
  const calls=[];
  page.on('request',req=>{
    const route=new URL(req.url()).pathname.split('/api/')[1];
    if(route && /^(?:ai-|chat|sessions|uploads)/.test(route))calls.push(req.method()+' '+route.split('/')[0]);
  });
  await jump(13);
  const raw='第三列展开\nC_{13}=8，C₃₃＝−５；D = 19。';
  await work.fill(raw);
  await button('填入 3 个空格').waitFor();await values(['','','']);
  await jump(12);await click('交卷');await click('查看第 13 题待填结果');
  await button('填入 3 个空格').waitFor();await snap('process');
  check(await work.inputValue()===raw,'process lost');
  await click('填入 3 个空格');await values(['8','-5','19']);
  await click('撤销填入');await values(['','','']);
  await input('D').fill('20');
  await waitFor('.transfer-issue');
  await click('填入 2 个空格');await values(['8','-5','20']);
  await input('D').fill('19');
  check(await button('撤销填入').count()===0,'stale undo');
  await jump(14);
  await input('新右下角元素').fill('-1');
  await click('整块输入 2 × 2');
  const draft=dialog.locator('.paper-bulk textarea');
  await draft.fill('[-5 2;3]');
  await waitFor('.transfer-issue');await click('下一题');await click('回去核对');
  check(await draft.inputValue()==='[-5 2;3]','guard lost unsaved input');
  await click('取消整块输入');
  await results.nth(1).fill('-5.0');
  await results.nth(2).evaluate(el=>{
    const data=new DataTransfer();data.setData('text/plain','-5\t2\n3\t-1');
    el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,bubbles:true,cancelable:true}));
  });
  await button('填入 3 个空格').waitFor();await values(['-1','-5.0','','','']);
  await page.setViewportSize({width:320,height:680});
  await button('填入 3 个空格').scrollIntoViewIfNeeded();await snap('grid320');
  await click('填入 3 个空格');await values(['-1','-5.0','2','3','-1']);
  await jump(15);
  await work.fill('rank(A)=2\n特解=(2,2,0)ᵀ\n齐次基=[2;1;-3]');
  await click('填入 7 个空格');await values(['2','2','2','0','2','1','-3']);
  await click('保存退出');await dialog.waitFor({state:'hidden'});await page.reload();
  await openLIB();await mocks();await click('继续 A 卷');
  await input('系数秩').waitFor();
  await values(['2','2','2','0','2','1','-3']);
  await jump(13);await values(['8','-5','19']);
  check(await work.inputValue()===raw,'process changed after save');
  check(!calls.some(c=>c.startsWith('POST ')),'external help before submit '+calls.join(','));
  await click('交卷');await click('确认交卷');await waitFor('.report-summary');
  const scores=await dialog.locator('.report-scores').innerText();
  check(/30\s*\/\s*88/.test(scores),'score '+scores);
  check(!errors.length,errors.join(','));
  return {scores,shots,calls};
  } finally {
    const cleaned=await page.evaluate(async({endpoint,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const owner=await (await fetch(endpoint+'me',{headers})).json();
      if(owner.id!==id||!owner.guest)return false;
      const deleted=await fetch(endpoint+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})});
      if(deleted.ok)localStorage.removeItem('stuck-coach-token');
      return deleted.ok;
    },{endpoint,id:user.id});
    check(cleaned,'QA guest cleanup failed');
  }
}
