async function send(url, capture = false) {
  if (!/^https?:\/\//i.test(url || "")) throw new Error("Unsupported URL");
  const { token } = await chrome.storage.local.get("token");
  if (!token) throw new Error("Pair FetchFlow in extension options");
  const response = await fetch("http://127.0.0.1:48173/" + (capture ? "capture" : "download"), {
    method: "POST", headers: {"X-FetchFlow-Token": token, "Content-Type": "application/json"},
    body: JSON.stringify({url})
  });
  if (!response.ok) throw new Error("FetchFlow rejected the request");
}
async function sendWithStatus(url) {
  try { await send(url); await chrome.action.setBadgeText({text:"OK"}); }
  catch (error) { await chrome.action.setBadgeText({text:"ERR"}); console.warn(error); }
}
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({id:"fetchflow", title:"Download with FetchFlow", contexts:["link","video","audio","page"]});
  chrome.contextMenus.create({id:"all-links", title:"Send downloadable links to FetchFlow", contexts:["page"]});
});
chrome.contextMenus.onClicked.addListener(async (info,tab) => {
  if(info.menuItemId==="all-links"){
    try{
      const [{result}] = await chrome.scripting.executeScript({target:{tabId:tab.id},func:()=>Array.from(document.querySelectorAll("a[href]")).map(a=>a.href).filter(u=>/\.(pdf|zip|7z|rar|exe|msi|docx|xlsx|mp4|webm)(\?|$)/i.test(u)).slice(0,100)});
      for(const url of new Set(result))await send(url,true);
      await chrome.action.setBadgeText({text:"OK"});
    }catch(error){await chrome.action.setBadgeText({text:"ERR"});}
    return;
  }
  await sendWithStatus(info.linkUrl || info.srcUrl || info.pageUrl);
});
chrome.action.onClicked.addListener(async (tab) => {
  let url = tab.url;
  try {
    const [{result}] = await chrome.scripting.executeScript({target:{tabId:tab.id},func:()=>Array.from(document.querySelectorAll("video,audio")).map(e=>e.currentSrc || e.src).find(u=>/^https?:\/\//i.test(u))});
    if(result)url=result;
  } catch (_) {}
  await sendWithStatus(url);
});
chrome.downloads.onCreated.addListener(async (item) => {
  const {capture} = await chrome.storage.local.get("capture");
  if (!capture || !/^https?:\/\//i.test(item.url) || item.state !== "in_progress") return;
  try {
    await chrome.downloads.pause(item.id);
    await send(item.finalUrl || item.url,true);
    await chrome.downloads.cancel(item.id);
    await chrome.action.setBadgeText({text:"OK"});
  } catch (error) {
    try { await chrome.downloads.resume(item.id); } catch (_) {}
    await chrome.action.setBadgeText({text:"ERR"});
    console.warn(error);
  }
});
