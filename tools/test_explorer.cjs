// Run against a locally generated MODEL explorer example with jsdom installed.
const {JSDOM}=require('jsdom');
const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync(process.argv[2],'utf8');
const dom=new JSDOM(html,{runScripts:'dangerously',beforeParse(w){
 Object.defineProperty(w.Element.prototype,'clientWidth',{get:()=>1000});
 Object.defineProperty(w.Element.prototype,'clientHeight',{get:()=>650});
}});
const doc=dom.window.document;
const $=s=>doc.querySelector(s);
function click(el){el.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}))}
function change(el,value,event='change'){el.value=value;el.dispatchEvent(new dom.window.Event(event))}
const nodes=()=>Array.from(doc.querySelectorAll('g[role=button]'));
const tabs=doc.querySelectorAll('nav button');
const tab=title=>Array.from(tabs).find(t=>t.textContent===title);
if(tab('Comparison')){
 assert.equal($('aside h2').textContent,'3 lost support');
 const follow=text=>click(Array.from(doc.querySelectorAll('.links button')).find(b=>b.textContent.includes(text)));
 follow('Lesson.all_mice');
 assert.match($('#detail').textContent,/PROVED → UNKNOWN/);
 follow('mouse_mammal');
 assert.match($('aside b').textContent,/REMOVED OR MODIFIED/);
 follow('declares');
 assert.equal($('aside h2').textContent,'Animals');
 assert.equal($('#detail').textContent.match(/sha256: [a-f0-9]{64}/g).length,2);
 click($('#back'));
 assert.match($('aside h2').textContent,/mouse_mammal/);
}else if(!tab('Analogies')){
 click(tab('Proofs'));
 const premises=()=>Array.from(doc.querySelectorAll('#premises button'));
 assert.equal(premises().length,3);
 for(const [label,line,names] of [
  ['mouse_mammal',9,['Rodents']],
  ['mammal_animal',10,['Fauna','Rodents']],
  ['fact line',6,['Rodents']],
 ]){
  const premise=premises().find(b=>b.textContent.includes(label));
  for(const name of names)assert.ok(premise.textContent.includes(name+' 1.0.0'));
  click(premise);
  assert.equal(tab('Proof trees').getAttribute('aria-pressed'),'true');
  assert.ok($('#sources button').textContent.includes('line '+line));
  for(const name of names){
   click(Array.from(doc.querySelectorAll('#sources button')).find(b=>b.textContent.includes(name)));
   assert.equal($('aside h2').textContent,name+' 1.0.0');
   assert.match($('#detail').textContent,/Source SHA-256: [a-f0-9]{64}/);
   click($('#back'));
  }
  click($('#back'));
  assert.equal(tab('Proofs').getAttribute('aria-pressed'),'true');
 }
 click($('#trace'));
 assert.equal(premises().length,3);
 assert.equal(tab('Proof trees').getAttribute('aria-pressed'),'true');
 assert.equal($('#mode').value,'in');
 assert.equal(nodes().length,6);
 click($('.links:not(#sources) button'));
 assert.match($('aside h2').textContent,/Fauna.Animal/);
 click(nodes().find(n=>n.textContent.includes('mammal_animal')));
 const sources=Array.from(doc.querySelectorAll('#sources button'));
 assert.match(sources[0].textContent,/line 10/);
 click(sources.find(b=>b.textContent.includes('Fauna')));
 assert.equal($('aside h2').textContent,'Fauna 1.0.0');
 assert.match($('#detail').textContent,/Publisher: nature-museum/);
 assert.match($('#detail').textContent,/Package SHA-256: [a-f0-9]{64}/);
 click($('#back'));
 assert.equal($('aside h2').textContent,'mammal_animal');
 click($('#back'));click($('#back'));
 assert.equal(nodes().length,6);
 click(tab('Inferences'));
 click(nodes().find(n=>n.textContent.includes('Fauna.Animal')||n.textContent.includes('is a Animal')));
 click($('#trace'));
 assert.equal(nodes().length,3);
}else{
 assert.equal(tabs.length,6);
 assert.equal(nodes().length,20);
 assert.ok(!$('#scene').getAttribute('transform').includes('NaN'));
 const start=$('#scene').getAttribute('transform');
 click($('#plus'));assert.notEqual($('#scene').getAttribute('transform'),start);
 click($('#fit'));assert.equal($('#scene').getAttribute('transform'),start);
 change($('input'),'no such concept','input');assert.equal(nodes().length,0);
 click($('#reset'));change($('#scope'),$('#scope').options[1].value);assert.equal(nodes().length,7);
 click(tabs[1]);assert.equal(nodes().length,14);
 click(tabs[2]);assert.ok(nodes().length>=9);
 click(nodes().find(n=>n.textContent.includes('Oak is a Organism')));
 change($('#mode'),'in');assert.equal(nodes().length,3);
 click(tabs[3]);const goal=nodes().find(n=>n.textContent.includes('living_tree')&&n.textContent.includes('TRANSFER'));
 goal.dispatchEvent(new dom.window.KeyboardEvent('keydown',{key:'Enter'}));
 assert.equal($('aside h2').textContent,'living_tree');
 assert.match($('#detail').textContent,/Graduate/);
 if($('#state').textContent==='BLOCKED')assert.match($('#detail').textContent,/unverified mapping/);
 change($('#mode'),'in');assert.ok(nodes().length>=5);
 click($('.links:not(#sources) button'));assert.match($('aside small').textContent,/Source/);
 change($('#mode'),'out');assert.equal(nodes().length,2);
}
console.log('Explorer passed', $('#state').textContent);
dom.window.close();
