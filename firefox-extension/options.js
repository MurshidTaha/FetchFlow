const api=globalThis.browser || chrome;
const token=document.getElementById("token"), capture=document.getElementById("capture");
api.storage.local.get(["token","capture"]).then(data=>{token.value=data.token||"";capture.checked=!!data.capture;});
document.getElementById("save").onclick=async()=>{await api.storage.local.set({token:token.value.trim(),capture:capture.checked});document.getElementById("status").textContent="Saved";};
