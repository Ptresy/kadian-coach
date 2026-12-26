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
    await page.screenshot({path:'output/playwright/paper-format-'+name+'.png',animations:'disabled'});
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
  let writes=0;
  const previews=[];
  const focus=async key=>{
    await page.waitForFunction(k=>document.activeElement?.dataset.paperCell===k,key);
  };
  page.on('request',req=>{
    if(req.url().endsWith('/format') && req.method()==='POST')previews.push(req.postDataJSON());
    if(req.url().includes('/assessments/')&&req.method()==='PUT'&&req.postDataJSON()?.submit)writes++;
  });
  await jump(7);await input('D').fill('D=1\\quad1');
  await jump(8);await input('(A⁻¹)₁₂').fill('=-\\frac16');
  await jump(13);await input('C₁₃').fill('C_{13}=8');await input('C₃₃').fill('C33=−5');
  await input('D').fill('Ｄ＝１９');
  await dialog.locator('.process-copy textarea').fill('不传递这行过程');
  await jump(14);
  const last=dialog.locator('.paper-cells input').last();
  await last.fill('1/0');
  await click('交卷');
  await waitFor('.preflight-issues');
  await snap('summary');
  check(await page.locator('.preflight-issues button').count()===2,'exact issue count');
  check(previews.length===1 && Object.keys(previews[0]).join()==='cells'
    && !JSON.stringify(previews[0]).includes('这行过程'),'extra information');
  await click('修改第 7 题 · D');await focus('0-0');
  check(await input('D').inputValue()==='D=1\\quad1','original not retained');
  await input('D').fill('D=22/2');
  await page.setViewportSize({width:320,height:640});await click('交卷');
  await waitFor('.preflight-issues');await snap('summary320');
  check(await button('确认交卷').evaluate(el=>{
    const btn=el.getBoundingClientRect(),modal=el.closest('dialog').getBoundingClientRect();
    return btn.bottom<=modal.bottom && btn.bottom<=innerHeight && btn.top>=modal.top;
  }),'small-screen actions hidden below the fold');
  await click('修改第 14 题 · A⁻¹ · 第 2 行第 2 列');await focus('1-3');
  await last.fill('99');
  await page.route('**/assessments/*/format',r=>r.fulfill({status:503,contentType:'application/json',body:'{}'}),{times:1});
  await click('交卷');await button('重新检查写法').waitFor();
  check(!writes && await button('确认交卷').isEnabled(),'network outage should allow explicit choice');
  await click('重新检查写法');await waitFor('.preflight-readable');
  const summary=await page.locator('.preflight-readable').innerText();
  check(/6 个数值格写法可读，尚未判分/.test(summary),'readable '+summary);
  check(!writes,'format check submitted work');
  await click('确认交卷');await waitFor('.report-summary');
  const scores=await dialog.locator('.report-scores').innerText();
  check(writes===1 && /16\s*\/\s*88/.test(scores),'grade '+scores);
  check(!errors.length,errors.join(','));
  return {scores,shots,writes,previews:previews.length};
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
