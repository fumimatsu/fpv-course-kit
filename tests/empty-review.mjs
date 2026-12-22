// Exercise the empty review page with the same generated data as the CLI test.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const html=readFileSync(process.argv[2],'utf8');
const nodes=new Map();
const classes=new Set();
function element(id){
  if(!nodes.has(id)) nodes.set(id,{hidden:true,replaceChildren(){}});
  return nodes.get(id);
}
const document={getElementById:element,body:{classList:classes}};
runInNewContext(html.split('<script>')[1].split('</script>')[0],{document},{timeout:2000});
assert(classes.has('empty'));
assert.equal(element('diagnostics').hidden,false);
assert.match(element('diagnostics').textContent,/Posts 6.*Matching pairs 0/);
assert.match(element('diagnostics').textContent,/縮尺/);
assert.match(element('diagnostics').textContent,/--span 1.6/);
assert.match(element('diagnostics').textContent,/--height 2.8/);
assert.match(element('diagnostics').textContent,/上方向（--frame）/);
assert.match(element('diagnostics').textContent,/2.8 m（参考値）/);
assert.match(element('count').textContent,/0 candidates/);
