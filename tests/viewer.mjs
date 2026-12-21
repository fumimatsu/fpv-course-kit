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
    children:[],clientWidth:840,clientHeight:440,getContext:()=>ctx,
    append(n){this.children.push(n)},setAttribute(){},
  });
  return nodes.get(id);
}
let tick;
const document={getElementById:node,querySelector:node,createElement:()=>node(Symbol())};
runInNewContext(src,{document,window:{},devicePixelRatio:1,performance:{now:()=>0},
  requestAnimationFrame:f=>{tick=f}},{timeout:2000});
assert.equal(node('events').children.length,6);
assert(strokes>85);
node('events').children[2].onclick();
assert.equal(node('input').value,.9);
for(const id of ['top','side','orbit','labels','play'])node(id).onclick();
tick(300);
assert.equal(node('input').value,1.2);
console.log('Demo draw, views, seek and playback OK');
