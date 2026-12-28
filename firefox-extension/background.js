const api = globalThis.browser || chrome;
async function send(url, capture = false) {
  if (!/^https?:\/\//i.test(url || "")) throw new Error("Unsupported URL");
  if (api.runtime.sendNativeMessage) {
    try { const result=await api.runtime.sendNativeMessage("me.tahagillani.fetchflow",{url,capture}); if(result?.ok)return; throw new Error(result?.error || "Native handoff failed"); } catch(error){console.warn(error);}
  }
  const { token } = await api.storage.local.get("token");
  if (!token) throw new Error("Pair FetchFlow in extension options");
  const response = await fetch("http://127.0.0.1:48173/" + (capture ? "capture" : "download"), {
    method: "POST", headers: {"X-FetchFlow-Token": token, "Content-Type": "application/json"},
    body: JSON.stringify({url})
  });
  if (!response.ok) throw new Error("FetchFlow rejected the request");
}
async function sendWithStatus(url) {
  try { await send(url); await api.action.setBadgeText({text:"OK"}); }
  catch (error) { await api.action.setBadgeText({text:"ERR"}); await api.action.setTitle({title:'FetchFlow: '+error.message}); if(api.runtime.openOptionsPage) await api.runtime.openOptionsPage(); console.warn(error); }
}
api.runtime.onMessage.addListener((message,sender)=>{if(message?.type==='fetchflow-media' && sender.tab) return sendWithStatus(message.url);});
api.runtime.onInstalled.addListener(() => {
  api.contextMenus.create({id:"fetchflow", title:"Download with FetchFlow", contexts:["link","video","audio","page"]});
  api.contextMenus.create({id:"all-links", title:"Send downloadable links to FetchFlow", contexts:["page"]});
});
api.contextMenus.onClicked.addListener(async (info,tab) => {
  if(info.menuItemId==="all-links"){
    try{
      const [{result}] = await api.scripting.executeScript({target:{tabId:tab.id},func:()=>Array.from(document.querySelectorAll("a[href]")).map(a=>a.href).filter(u=>/\.(pdf|zip|7z|rar|exe|msi|docx|xlsx|mp4|webm)(\?|$)/i.test(u)).slice(0,100)});
      for(const url of new Set(result))await send(url,true);
      await api.action.setBadgeText({text:"OK"});
    }catch(error){await api.action.setBadgeText({text:"ERR"});}
    return;
  }
  await sendWithStatus(info.linkUrl || info.srcUrl || info.pageUrl);
});
api.action.onClicked.addListener(async (tab) => {
  let url = tab.url;
  try {
    const [{result}] = await api.scripting.executeScript({target:{tabId:tab.id},func:()=>Array.from(document.querySelectorAll("video,audio")).map(e=>e.currentSrc || e.src).find(u=>/^https?:\/\//i.test(u))});
    if(result)url=result;
  } catch (_) {}
  await sendWithStatus(url);
});
api.downloads.onCreated.addListener(async (item) => {
  const {capture} = await api.storage.local.get("capture");
  if (!capture || !/^https?:\/\//i.test(item.url) || item.state !== "in_progress") return;
  try {
    await api.downloads.pause(item.id);
    await send(item.finalUrl || item.url,true);
    await api.downloads.cancel(item.id);
    await api.action.setBadgeText({text:"OK"});
  } catch (error) {
    try { await api.downloads.resume(item.id); } catch (_) {}
    await api.action.setBadgeText({text:"ERR"});
    console.warn(error);
  }
});
