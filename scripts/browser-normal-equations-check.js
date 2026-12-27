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
    await page.screenshot({path:'output/playwright/normal-equations-'+name+'.png',animations:'disabled'});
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
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('orthogonality-04');
    const field=n=>page.getByRole('textbox',{name:'第 '+n+' 步',exact:true});
    const key=async text=>{
      const k=btn('插入 '+text);
      await k.scrollIntoViewIfNeeded();
      const b=await k.boundingBox();
      check(b.height>=43.8&&b.width>=43.8,'small notation key');
      await k.tap();await page.waitForTimeout(60);
    };
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    await field(1).fill('3');await key('x₁');
    await field(1).pressSequentially('+3');await key('x₂');
    await field(1).pressSequentially('=7');
    check((await field(1).inputValue())==='3x₁+3x₂=7','carets and subscripts');
    await save('keys');
    const one=await submit(false);
    check(one.status==='in_progress'&&!one.goal_reached&&one.coach.label.includes('继续求解'),'setup auto-graded');
    await btn('再写一步').tap();
    await field(2).fill('3x₁+5x₂=9');
    await btn('再写一步').tap();
    await field(3).fill('x=(AᵀA)⁻¹Aᵀb=(5/6,3/2)');
    const bad=await submit(true);
    check(bad.first_issue===1&&bad.final_check?.correct&&bad.coach.detail.includes('第 2 列'),'missed false premise');
    await page.getByText('末行答案正确',{exact:true}).first().waitFor();
    await page.locator('.step-item').nth(2).locator('.katex').first().waitFor();
    check(!await page.locator('.step-item .katex-error').count(),'broken chain');
    await page.locator('.step-item').nth(1).scrollIntoViewIfNeeded();
    await save('issue');
    await field(2).fill('2x₂=3');
    const good=await submit(true);
    check(good.goal_reached&&good.coach.detail.includes('Aᵀ(b−Ax)=(0,0)ᵀ'),'missed equivalent row or missing evidence');
    await page.getByText(/b−Ax=\(1\/6,-1\/3,1\/6\)ᵀ/).first().scrollIntoViewIfNeeded();
    await save('verified');
    const request=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await request).json();
    const values=variant.latex.match(/-?\d+/g).map(Number);
    check(values.length===9&&!('answer' in variant),'no implicit answer in givens');
    const [a,b,c,d,e,f,g,k,j]=values;
    const left=a*a+c*c+e*e,middle=a*b+c*d+e*f,right=b*b+d*d+f*f;
    const u=a*g+c*k+e*j,v=b*g+d*k+f*j,det=left*right-middle*middle;
    const x=u*right-v*middle,y=v*left-u*middle;
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    const preview=async text=>{
      await answer.fill(text);
      const pending=response('/preview');
      await page.getByRole('button',{name:/先看读法|重新预览/}).tap();
      return await (await pending).json();
    };
    const formula='x=(AᵀA)⁻¹Aᵀb';
    check((await preview(formula)).detail?.includes('数值向量'),'formula counted as answer');
    const wrong=await preview(formula+'=(0,0)');
    check(wrong.reading==='x=[[0],[0]]'&&!('correct' in wrong),'preview revealed target');
    const last=await preview(formula+'=('+x+'/'+det+','+y+'/'+det+')');
    check(last.layout==='2 行 × 1 列'&&!('correct' in last),'wrong shape');
    await page.locator('.variant-reading .katex').first().waitFor();
    await save('preview');
    const grade=response('/answer');
    await btn('提交我的答案').tap();
    const graded=await (await grade).json();
    check(graded.first_correct&&graded.attempts===1,'previews affected grade');
    check(!errors.length,JSON.stringify(errors));
    check(!checks&&submissions===1&&!cloud,'traffic');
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
