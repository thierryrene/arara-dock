// Pure protocol test: no real browser, profile, or browser automation.
const assert = require("node:assert/strict");
const handle = require("../browser/chrome/background.js");
const tabs = Array.from({length:100}, (_,id) => ({
  id, windowId:id%2, incognito:false, title:"Mesmo título", url:"https://example.invalid/",
  audible:id===1, active:id===0
}));
tabs.push({id:120, windowId:0, incognito:true, title:"Privado"});
let result, selected, focused;
const api = {
  tabs:{
    query:(_,f)=>f(tabs),
    get:(id,f)=>f(tabs.find(t=>t.id===id)),
    update:(id,options,f)=>{selected=id; f(tabs[id])}
  },
  windows:{update:(id,options,f)=>{focused=id; f()}},
  runtime:{}
};
const send = req=>handle(req, resp=>{result=resp.result},api);
send({op:"list"});
assert.equal(result.length,100);
assert.ok(!JSON.stringify(result).includes("example.invalid"));
assert.equal(result[1].audible,true);
for(const [id,window] of [[120,0],[444,0],[1,0]]) {
  send({op:"activate",id,window});
  assert.equal(result,false);
  assert.equal(selected,undefined);
}
send({op:"activate",id:1,window:1});
assert.equal(result,true);
assert.equal(selected,1);
assert.equal(focused,1);
console.log("Protocolo: 100 guias, privacidade, seleção e falhas OK");
