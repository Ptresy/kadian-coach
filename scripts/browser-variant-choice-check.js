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
    await page.screenshot({path:'output/playwright/variant-choice-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:735});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('linear-systems-02');
    await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('取 x₃=0，得特解 x=(1,2,0)');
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
    const button=page.getByRole('button',{name:/先看读法|重新预览/});
    const reading=page.locator('.variant-reading');
    const format=page.locator('#variant-format');
    check((await format.innerText()).includes('取 x₃=…'),'missing format guidance');
    const preview=async text=>{
      await answer.fill(text);
      const posted=response('/preview');
      await button.tap();
      return posted;
    };
    const fixed='取 x₃=0\nx=('+x+','+y+',0)';
    const conflict=fixed.replace('x₃=0','x₃=1');
    const result=await preview(conflict);
    check(result.status()===422,'conflicting entries should not be graded');
    await reading.getByText(/第 3 个分量/).waitFor();
    check((await reading.innerText()).includes('不计作答'),'attempt status');
    await save('local-conflict');
    await btn('返回填写').tap();
    check(await answer.inputValue()===conflict,'lost original');
    const wrong=(await (await preview(fixed.replace('x=('+x+',','x=('+(x+1)+','))).json());
    check(wrong.reading==='x=[['+(x+1)+'],['+y+'],[0]]'&&Object.keys(wrong).sort().join()==='layout,reading','preview disclosed solution');
    const correct=await (await preview(fixed)).json();
    check(correct.layout===wrong.layout&&correct.layout.includes('x₃=0')&&correct.reading==='x=[['+x+'],['+y+'],[0]]','readback');
    await reading.locator('.katex').waitFor();
    check((await reading.innerText()).includes('尚未判对错'),'ungraded');
    check(await reading.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&!el.querySelector('.katex-error')),'readback overflow');
    await save('value');
    const post=response('/answer');
    await btn('提交我的答案').tap();
    const score=await (await post).json();
    check(score.correct&&score.first_correct&&score.attempts===1,'preview spent attempts or grade mismatch');
    await btn('已完成本题').waitFor();
    check(!await reading.count()&&!errors.length,'stale readback or browser issues');
    await save('submitted');
    check(!checks && submissions===1 && !cloud,'unexpected sessions or cloud calls');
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
