(() => {
  const api = globalThis.browser || chrome;
  const attached = new WeakSet();
  function inspect() {
    for (const video of document.querySelectorAll("video")) {
      if (attached.has(video) || !video.parentElement || video.getBoundingClientRect().width < 120) continue;
      attached.add(video);
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = "FetchFlow ↓";
      button.title = "Download authorized media with FetchFlow";
      Object.assign(button.style, {display:"block",position:"relative",zIndex:"1000",background:"#172b43",color:"white",border:"0",padding:"6px 12px",borderRadius:"5px",cursor:"pointer",font:"600 13px system-ui"});
      button.addEventListener("click",event=>{
        event.preventDefault();event.stopPropagation();
        const source=video.currentSrc || video.src;
        const url=/^https?:\/\//i.test(source || "") ? source : location.href;
        api.runtime.sendMessage({type:"fetchflow-media",url});
        button.textContent="Sent to FetchFlow";
        setTimeout(()=>button.textContent="FetchFlow ↓",1500);
      });
      video.insertAdjacentElement("afterend",button);
    }
  }
  inspect();
  setInterval(inspect,2500);
})();
