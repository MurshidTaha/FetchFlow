const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const calls = [];
let capture, responseOk = true;
const listener = {addListener:()=>{}};
const chrome = {
  storage:{local:{get:async()=>({token:"test",capture:true})}},
  runtime:{onInstalled:listener},
  contextMenus:{onClicked:listener,create:()=>{}},
  action:{onClicked:listener,setBadgeText:async()=>{}},
  downloads:{
    onCreated:{addListener:fn=>{capture=fn;}},
    pause:async()=>calls.push("pause"),
    cancel:async()=>calls.push("cancel"),
    resume:async()=>calls.push("resume")
  }
};
vm.runInNewContext(fs.readFileSync("browser-extension/background.js","utf8"),{
  chrome,fetch:async(url)=>{calls.push(url.endsWith("/capture")?"capture":"unexpected");return {ok:responseOk};},
  console:{warn:()=>{}}
});
(async()=>{
  await capture({id:1,url:"https://example.test/file.zip",state:"in_progress"});
  assert.deepEqual(calls,["pause","capture","cancel"]);
  calls.length=0;responseOk=false;
  await capture({id:2,url:"https://example.test/file.zip",state:"in_progress"});
  assert.deepEqual(calls,["pause","capture","resume"]);
  calls.length=0;
  await capture({id:3,url:"blob:test",state:"in_progress"});
  assert.deepEqual(calls,[]);
  console.log("Browser handoff tests passed");
})().catch(error=>{console.error(error);process.exitCode=1;});
