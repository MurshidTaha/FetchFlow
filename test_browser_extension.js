const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
async function test(folder, namespace) {
  const calls = [];
  let capture, responseOk = true;
  const listener = {addListener:()=>{}};
  const api = {
    storage:{local:{get:async()=>({token:"test",capture:true})}},
    runtime:{onInstalled:listener,onMessage:listener},
    contextMenus:{onClicked:listener,create:()=>{}},
    action:{onClicked:listener,setBadgeText:async()=>{}},
    downloads:{
      onCreated:{addListener:fn=>{capture=fn;}},
      pause:async()=>calls.push("pause"),
      cancel:async()=>calls.push("cancel"),
      resume:async()=>calls.push("resume")
    }
  };
  vm.runInNewContext(fs.readFileSync(folder+"/background.js","utf8"),{
    [namespace]:api,fetch:async(url)=>{calls.push(url.endsWith("/capture")?"capture":"unexpected");return {ok:responseOk};},
    console:{warn:()=>{}}
  });
  await capture({id:1,url:"https://example.test/file.zip",state:"in_progress"});
  assert.deepEqual(calls,["pause","capture","cancel"]);
  calls.length=0;responseOk=false;
  await capture({id:2,url:"https://example.test/file.zip",state:"in_progress"});
  assert.deepEqual(calls,["pause","capture","resume"]);
  calls.length=0;
  await capture({id:3,url:"blob:test",state:"in_progress"});
  assert.deepEqual(calls,[]);
  const manifest=JSON.parse(fs.readFileSync(folder+"/manifest.json","utf8"));
  assert.equal(manifest.manifest_version,3);
  for(const script of manifest.content_scripts[0].js)assert.ok(fs.existsSync(folder+"/"+script));
  console.log(folder+" handoff tests passed");
}
(async()=>{
  await test("browser-extension","chrome");
  await test("firefox-extension","browser");
})().catch(error=>{console.error(error);process.exitCode=1;});
