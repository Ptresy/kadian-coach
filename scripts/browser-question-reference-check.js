async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('A new context is required');
  const api=new URL('api/',base).href;
  const response=path=>page.waitForResponse(r=>r.url().startsWith(api)&&r.url().endsWith(path)&&r.request().method()==='POST');
  const guest=response('auth/guest');
  const check=(test,message)=>{if(!test)throw Error(message)};
  const btn=name=>page.getByRole('button',{name,exact:true});
  const save=async(name)=>{
    await page.waitForTimeout(190);
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=(visualViewport?.width || innerWidth)+1),'horizontal overflow '+name);
    await page.screenshot({path:'output/playwright/question-reference-'+name+'.png',animations:'disabled'});
  };
  const errors=[];
  let checks=0,submissions=0,cloud=0;
  page.on('request',req=>{
    if(req.method()!=='POST')return;
    if(req.url()===api+'ai-chat/check')checks++;
    if(req.url()===api+'ai-chat')cloud++;
    if(req.url()===api+'sessions')submissions++;
  });
  page.on('pageerror',e=>errors.push(e.name));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:320,height:720});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const pin=btn('对照题目'),unpin=btn('收起题目');
    const pane=page.getByRole('region',{name:'正在对照的题目'});
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const fit=async(box,name)=>{
      await page.waitForTimeout(320);
      const facts=await box.evaluate(el=>{
        const bounds=el.getBoundingClientRect(),bar=document.querySelector('.topbar').getBoundingClientRect();
        const rail=document.querySelector('.mobile-rail').getBoundingClientRect();
        return {field:[Math.round(bounds.top),Math.round(bounds.bottom)],bar:Math.round(bar.bottom),
          bottom:Math.round(rail.top),focus:document.activeElement===el,cursor:el.selectionStart};
      });
      await save(name);
      check(facts.field[0]>=facts.bar-1&&facts.field[1]<=facts.bottom+1&&facts.focus,name+' hidden or lost focus '+JSON.stringify(facts));
      check(await pane.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'card width');
      return facts;
    };
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('linear-systems-02');
    const barHit=async()=>{
      const controls=page.locator('.topbar button:visible,.chat-fab:visible');
      const visible=await controls.evaluateAll(items=>items.every(b=>{
        const r=b.getBoundingClientRect();
        return r.top>=0&&r.bottom<=63&&r.width>=44&&r.height>=44&&[0.12,0.5,0.88].every(p=>b.contains(document.elementFromPoint(r.left+r.width*p,r.top+r.height/2)));
      }));
      check(visible,'header controls obstructed or too small '+page.viewportSize().width);
    };
    for(const width of [320,334,355,356,375,390,412,430,460,461,540,640,760]) {
      await page.setViewportSize({width,height:720});
      await page.waitForTimeout(80);
      await barHit();
    }
    await page.setViewportSize({width:320,height:720});
    await page.waitForTimeout(120);
    const initial='取 x₃=0，得特解 x=(1,2,0)';
    await first.fill(initial);
    await first.evaluate(el=>{el.focus();el.setSelectionRange(3,3);el.scrollIntoView({block:'center'})});
    await pin.tap();
    await pane.locator('.katex').first().waitFor();
    const writing=await fit(first,'writing');
    check(writing.cursor===3&&await first.inputValue()===initial,'caret or draft changed');
    await page.setViewportSize({width:320,height:423});
    await fit(first,'keyboard');
    await unpin.tap();
    check(!await pane.count()&&await first.inputValue()===initial,'toggle changed draft');
    await page.setViewportSize({width:320,height:720});
    await pin.tap();
    await pane.waitFor();
    const submitted=response('/sessions');
    await btn('找到我的卡点').tap();
    check((await (await submitted).json()).diagnosis.goal_reached,'short coordinates');
    const issue=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await issue).json();
    const values=variant.latex.match(/-?\d+/g).map(Number);
    check(values.length===8,'expected two equations of three unknowns');
    const [a,b,,d,e,,f,g]=values;
    const det=a*e-b*d;
    const x=(f*e-b*g)/det,y=(a*g-f*d)/det;
    check(Number.isInteger(x)&&Number.isInteger(y)&&a*x+b*y===f&&d*x+e*y===g,'exact variant');
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    await pin.waitFor();
    check(!await pane.count(),'previous question still open');
    await answer.fill('取 x₃=0\nx=('+x+','+y+',0)');
    const saved=await answer.inputValue();
    await answer.evaluate(el=>{el.focus();el.scrollIntoView({block:'center'})});
    await pin.tap();
    await pane.locator('annotation').last().waitFor({state:'attached'});
    check((await pane.locator('annotation').allTextContents()).join(',\\quad ')===variant.latex,'wrong variant');
    await fit(answer,'variant');
    await page.setViewportSize({width:360,height:442});
    await fit(answer,'small');
    await page.keyboard.press('Escape');
    await pin.waitFor();
    check(await answer.inputValue()===saved,'answer draft changed');
    await btn('填格作答').tap();
    const cell=page.locator('.grid-brackets input').first();
    await cell.waitFor();
    await cell.fill('7');
    await pin.tap();
    await fit(cell,'grid');
    check(await cell.inputValue()==='7','grid entry changed');
    await page.setViewportSize({width:912,height:700});
    await page.waitForTimeout(180);
    check(!await pin.isVisible()&&!await unpin.isVisible()&&!await pane.count(),'desktop overlap');
    check(!errors.length&&!await page.locator('.katex-error').count(),'page errors');
    check(!checks&&!cloud&&submissions===1,'unexpected requests');
    return {checks,submissions,cloud};
  } finally {
    const clean=await page.evaluate(async({id,api})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const owner=await (await fetch(api+'me',{headers})).json();
      if(owner.id!==id||!owner.guest)return false;
      const deleted=await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})});
      return deleted.ok;
    },{api,id:user.id});
    check(clean,'guest deletion');
  }
}
