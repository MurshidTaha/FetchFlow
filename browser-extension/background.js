async function send(url) {
  if (!/^https?:\/\//i.test(url || "")) throw new Error("Unsupported URL");
  const { token } = await chrome.storage.local.get("token");
  if (!token) throw new Error("Pair FetchFlow in extension options");
  const response = await fetch("http://127.0.0.1:48173/download", {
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
});
chrome.contextMenus.onClicked.addListener((info) => sendWithStatus(info.linkUrl || info.srcUrl || info.pageUrl));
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
  if (!capture || !/^https?:\/\//i.test(item.url)) return;
  await sendWithStatus(item.url);
});
