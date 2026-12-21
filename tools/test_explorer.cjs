// Run against a locally generated MODEL analogy example with jsdom installed.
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
assert.equal(tabs.length,4);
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
click($('.links button'));assert.match($('aside small').textContent,/Source/);
change($('#mode'),'out');assert.equal(nodes().length,2);
console.log('Explorer passed', $('#state').textContent);
dom.window.close();
