// Exercise the offline demo script without network access or a browser dependency.
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import assert from 'node:assert/strict';
const html=readFileSync(process.argv[2],'utf8');
const src=html.split('<script>')[1].split('</script>')[0];
const nodes=new Map();
let strokes=0;
const ctx=new Proxy({stroke(){strokes++}},{get:(obj,key)=>obj[key]??(()=>{})});
function node(id){
  if(!nodes.has(id)) nodes.set(id,{
    style:{},classes:new Set(),
    classList:{toggle(name,on){const c=nodes.get(id).classes;on?c.add(name):c.delete(name)}},
    children:[],clientWidth:840,clientHeight:440,getContext:()=>ctx,
    append(n){this.children.push(n)},setAttribute(){},
  });
  return nodes.get(id);
}
let tick;
const document={getElementById:node,querySelector:node,createElement:()=>node(Symbol())};
runInNewContext(src,{document,window:{},devicePixelRatio:1,performance:{now:()=>0},
  requestAnimationFrame:f=>{tick=f}},{timeout:2000});
const flags=process.argv[3]==='skyloop-flags';
const skyloop=flags||process.argv[3]==='skyloop';
const events=node('events').children;
const done=()=>events.filter(b=>b.classes.has('done')).length;
assert.equal(events.length,flags?17:skyloop?11:6);
assert.equal(node('source').hidden,false); // Both sample paths are synthetic.
assert.equal(done(),0);
assert.match(node('lap').textContent,/Waiting/);
assert(strokes>85);
if(html.includes('id="pick"')){
 assert.ok(node('pick').children.length>=2);
 node('front').onclick();
 const first=node('pick').value;
 node('next').onclick();
 assert.notEqual(node('pick').value,first);
 node('prev').onclick();
 assert.equal(node('pick').value,first);
 assert.match(node('stats').textContent,/cm/);
 node('orbit').onclick();
}
node('events').children[2].onclick();
assert.equal(node('input').value,skyloop?4.32:.9);
for(const id of ['top','side','orbit','labels','play'])node(id).onclick();
tick(300);
assert.ok(Math.abs(node('input').value-(skyloop?4.62:1.2))<1e-8);
assert.equal(done(),3);
assert.match(node('lap').textContent,/Lap 1/);
if(skyloop){
  events[flags?8:5].onclick();
  assert.equal(done(),flags?9:6);
  assert.match(node('lap').textContent,/Lap 2 .*Last 11.64/);
}
events.at(-1).onclick();
assert.equal(done(),events.length);
assert.match(node('lap').textContent,skyloop?/2周完了 .*11.58/:/1周完了 .*2.50/);
node('play').onclick();
tick(100000);
assert.equal(node('input').value,node('input').max);
assert.equal(node('play').textContent,'Play');
node('input').value=0;
node('input').oninput();
assert.equal(done(),0);
assert.match(node('lap').textContent,/Waiting/);
console.log('Demo draw, views, seek, playback and lap timing OK');
