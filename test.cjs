const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const cache=new Map(),nodes={},addEventListener=()=>{};
 const c={console,location:{protocol:'file:'},AbortController,localStorage:{getItem:k=>cache.get(k),setItem:(k,v)=>cache.set(k,v),removeItem:k=>cache.delete(k)},document:{getElementById:k=>nodes[k]??={style:{}},querySelectorAll:()=>[],addEventListener},addEventListener,setInterval:(f,t)=>0,setTimeout:(f,t)=>f.name==='step'?f():setTimeout(f,t).unref(),clearTimeout};

c.window=c;
const html=fs.readFileSync('index.html','utf8');
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],c);
setImmediate(async()=>{
 assert.equal(c.S.students.length,0);
 c.S.classes=['A'];c.S.students=[{id:'demo',cls:'A',nm:'Demo',pts:0}];
 c.enterPick('A');c.startRoll();await c.saveNow();
 assert.deepEqual(JSON.parse(cache.get(c.LS_KEY)).pickLog.A,['demo']);
 c.tSet(120000);assert.equal(c.tLeftMs,120000);
 console.log('OK');
});
