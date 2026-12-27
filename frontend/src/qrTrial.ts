/** A phone entry aid for the plain-text subset accepted by qr_numbers.
 * Validation never computes a score. The server parses all numbers again. */
export type QRInput = { label:string; entries:string[][]; q?:string; r?:string };
export type QRResult = QRInput & {
  q:string; r:string; failure:string; steps: ('pass'|'issue'|'pending')[];
};

const value = /^(?:\d{1,9}(?:\.\d{1,5})?|\d{0,9}\*?√\d{1,9})$/;

function scalar(token:string) {
  if (token.length>40) return false;
  const [top,divisor,...extra] = token.replace(/^[-+]/,'').split('/');
  if (!value.test(top) || top.startsWith('*') || extra.length) return false;
  if (divisor===undefined) return true;
  const bottom = divisor.replace(/^\(([^()]+)\)$/,'$1');
  if (divisor===bottom && /\d.*√/.test(bottom)) return false;
  if (!value.test(bottom) || bottom.startsWith('*')) return false;
  const [n,d] = bottom.replace('*','').split('√');
  return (n==='' || Number(n)!==0) && (d===undefined || Number(d)!==0);
}

function factor(text:string, name:'Q'|'R') {
  const input=text.trim().replace(/[［］；，＝（）]/g,c=>String.fromCharCode(c.charCodeAt(0)-0xfee0))
    .replace(/[−－]/g,'-').replace(/[×·]/g,'*')
    .replace(/(?:sqrt|√)\s*\(\s*(\d{1,9})\s*\)/g,'√$1')
    .replace(new RegExp('^'+name+'\\s*=\\s*'),'').trim();
  if (!input) return {error:'请先填写 '+name+'。'};
  if (/\t[ \t]*\t/.test(input)) return {error:name+' 有空白单元格，请把零也填上。'};
  if (input.includes('=') || input.includes('≈')) return {error:'检查矩阵名，只填 '+name+' 的精确值。'};
  const match=/^([^\[\]]*)\[([\s\S]+)\]$/.exec(input);
  if (!match && /[\[\]]/.test(input)) return {error:name+' 的方括号没有配好。'};
  const scale=(match?.[1] ?? '').trim().replace(/\s*\*$/,'*');
  if (scale && !scalar(scale.replace(/\*$/,'').trimEnd()))
    return {error:name+' 的整体系数请写成 1/√2 这样的形式。'};
  const body=(match ? match[2] : input).trim();
  const rows=body.startsWith('[') && body.endsWith(']') ?
    body.slice(1,-1).split(/\]\s*,\s*\[/) : body.split(/;[ \t]*\r?\n?|[\r\n]+/);
  if (rows.length>4) return {error:name+' 最多支持 4 行。'};
  let width=0;
  const formatted=[];
  for (const [i,row] of rows.entries()) {
    const cells=row.includes(',')?row.split(',').map(s=>s.trim()):row.trim().split(/\s+/);
    const at=name+' 第 '+(i+1)+' 行';
    if (cells.length>4) return {error:at+'最多支持 4 列。'};
    if (width && width!==cells.length) return {error:at+'需要和第一行一样填 '+width+' 列。'};
    width=cells.length;
    const bad=cells.findIndex(x=>!scalar(x));
    if (bad!==-1) return {error:at+'第 '+(bad+1)+' 列请填数字、分数或根式，分母不能为 0。'};
    formatted.push(cells.join(' '));
  }
  return {text:(scale?scale+' ':'')+'['+formatted.join(';')+']'};
}

export function buildQR(source:QRInput,left:string,right:string) {
  const q=factor(left,'Q');
  if (!q.text) return {field:'Q' as const, error:q.error};
  const r=factor(right,'R');
  if (!r.text) return {field:'R' as const, error:r.error};
  const a=source.label+'=['+source.entries.map(row=>row.join(' ')).join(';')+']';
  const question=a+'，Q='+q.text+'，R='+r.text+'，我的 QR 分解对吗？';
  if (question.length>800) return {field:'R' as const, error:'这次输入超过 800 字，请精简后再核验。'};
  return {question};
}
