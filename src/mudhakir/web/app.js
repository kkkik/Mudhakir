'use strict';
const $ = id => document.getElementById(id);
const tabs = [...document.querySelectorAll('[data-kind]')];
let state, file, current = 'summary', revision = 0, example = false;
function node(tag, text, cls) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (cls) element.className = cls;
  if (['p','strong','summary'].includes(tag)) element.dir='auto';
  return element;
}
function source(s) {
  return node('cite', (s.page ? 'p.' + s.page + ' · ' : '') + s.chunk);
}
function draw() {
  const root = $('content');
  root.replaceChildren();
  tabs.forEach(t => t.setAttribute('aria-pressed',String(t.dataset.kind === current)));
  if (!state) return;
  const rows = state.study[current];
  if (!rows.length) root.append(node('p', 'لا توجد عناصر كافية في المادة لهذا القسم.'));
  let heading = '';
  for (const [i, row] of rows.entries()) {
    if (current === 'flashcards') {
      const card = node('details');
      card.append(node('summary',row.question), node('p',row.answer), source(row.source));
      root.append(card);
      continue;
    }
    const article = node('article'), body = node('div');
    if (current === 'quiz') {
      body.append(node('p',row.question));
      const feedback = node('p','','feedback');
      const options = row.choices.map((choice,j) => {
        const option = node('button',choice,'choice');
        option.onclick = () => {
          options.forEach(b => b.className='choice');
          options[row.correct].classList.add('correct');
          if (row.correct !== j) option.classList.add('wrong');
          feedback.textContent = (row.correct === j ? 'إجابة صحيحة. ' : 'الإجابة الصحيحة هي «' + row.choices[row.correct] + '». ') + row.explanation;
        };
        return option;
      });
      body.append(...options, feedback);
    } else if (current === 'glossary') {
      body.append(node('strong',row.term),node('p',row.definition));
    } else {
      if (state.study.style === 'detailed' && row.source.heading && row.source.heading !== heading) {
        heading = row.source.heading;
        root.append(node('h3',heading));
      }
      body.append(node('p',row.text));
    }
    body.append(source(row.source));
    article.append(node('b',String(i+1)),body);
    root.append(article);
  }
}
function reset() {
  revision++;
  state = null;
  example = false;
  $('run').disabled = false;
  $('error').hidden = true;
  $('notes').textContent = '';
  $('lesson').textContent = 'مراجعة جديدة';
  $('mode').textContent = 'بانتظار المادة';
  $('download').disabled = true;
  $('content').replaceChildren(node('p','اضغط على «إعداد المراجعة» لعرض النتائج.'));
}
function selectFile(f) {
  reset();
  file=f;
  $('name').textContent = f ? f.name : 'أو الصق نصًا';
  $('text').hidden=Boolean(f);
  $('text').value='';
  $('text').style.display=f?'none':'block';
}
async function run(auto=false) {
  const ticket=++revision;
  const params = new URLSearchParams({ext:file?file.name.split('.').pop().toLowerCase():'md',
    count:$('count').value,style:$('style').value,ocr:Number($('ocr').checked),model:Number($('model').checked)});
  $('error').hidden=true;
  $('run').disabled=true;
  $('mode').textContent='جارٍ إعداد المراجعة…';
  $('download').disabled=true;
  try {
    if (!$('count').value || !$('count').checkValidity() || (!file&&!$('text').value.trim())) throw Error('أدخل المادة وعددًا من 1 إلى 500 / Check input and count');
    const response = await fetch('/study?'+params,{method:'POST',body:file||$('text').value,headers:{'X-Mudhakir':'study'}});
    if (!response.ok) throw Error(await response.text());
    const data = await response.json();
    if (ticket!==revision) return;
    state=data;
    current='summary';
    $('lesson').textContent = file?.name || data.study.summary[0]?.source.heading || 'مراجعة النص';
    $('mode').textContent = example?'مثال تفاعلي':'نتيجة المراجعة';
    $('download').disabled=false;
    $('notes').textContent = data.warnings.join(' · ');
    draw();
    if(!auto && innerWidth<=850)document.querySelector('.output').scrollIntoView();
  } catch(error) {
    if(ticket!==revision)return;
    $('error').hidden=false;
    $('error').textContent=error instanceof TypeError?'تعذّر الاتصال بالخادم المحلي / Server unavailable':error.message;
    $('mode').textContent='لم تكتمل المراجعة';
    state=null;
    draw();
  } finally { if(ticket===revision)$('run').disabled=false; }
}
async function sample() {
  if ((file || ($('text').value && !example)) && !confirm('استبدال محتوى المحرّر بالمثال؟'))return;
  selectFile(null);
  const ticket=revision;
  const content=await fetch('/example.md').then(r=>r.text());
  if (ticket!==revision)return;
  $('text').value=content;
  $('name').textContent='نص المثال';
  $('style').value='medium';
  $('count').value=4;
  $('model').checked=$('ocr').checked=false;
  example=true;
  await run(true);
}
tabs.forEach(t => t.onclick=()=>{if(state){current=t.dataset.kind;draw();}});
$('theme').onclick=()=>{
  const dark=document.documentElement.classList.toggle('dark');
  $('theme').textContent=dark?'☀':'☾';
  $('theme').setAttribute('aria-pressed',String(dark));
};
$('open').onclick=()=>$('file').click();
$('file').onchange=()=>{if($('file').files[0])selectFile($('file').files[0]);$('file').value='';};
$('drop').ondragover=e=>{e.preventDefault();$('drop').classList.add('over');};
$('drop').ondragleave=()=>$('drop').classList.remove('over');
$('drop').ondrop=e=>{e.preventDefault();$('drop').classList.remove('over');if(e.dataTransfer.files[0])selectFile(e.dataTransfer.files[0]);};
$('clear').onclick=()=>{selectFile(null);$('text').focus();};
$('text').oninput=()=>{reset();$('name').textContent='نص المادة';};
for(const id of ['model','count','style','ocr']) $(id).oninput=reset;
$('run').onclick=()=>run();
$('example').onclick=sample;
$('download').onclick=()=>{
  if (!state)return;
  const a=node('a');
  a.href=URL.createObjectURL(new Blob([state.md],{type:'text/markdown;charset=utf-8'}));
  a.download='mudhakir.md';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),10000);
};
sample();
