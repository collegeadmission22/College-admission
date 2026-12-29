document.addEventListener("DOMContentLoaded",()=>{
  const watch=document.querySelector("[data-ca-watch]");
  const overlay=document.getElementById("apply-overlay");
  // Reuse the portal form; attach reel attribution, clear it for unrelated enquiries.
  if(overlay){
    const form=overlay.querySelector("form");
    if(form){
      const input=document.createElement("input");
      input.type="hidden";input.name="reel_slug";form.append(input);
      const source = document.createElement("input");
      source.type="hidden"; source.name="reel_channel"; form.append(source);
      const channel = (new URLSearchParams(location.search).get("utm_source")||"").toLowerCase();
      document.querySelectorAll("[data-open-apply],.channel-lead").forEach(trigger=>{
        trigger.addEventListener("click",()=>{
          input.value=trigger.dataset.reelSlug||"";
          source.value=input.value ? channel : "";
          if(input.value){
            watch?.querySelector("video")?.pause();
            if(window.dataLayer) window.dataLayer.push({event:"reel_enquiry_open",reel:input.value});
          }
        });
      });
    }
  }
  if(!watch)return;
  const video=watch.querySelector("video");
  for(const event of ["play","ended"]){
    video?.addEventListener(event,()=>window.dataLayer?.push({event:"reel_"+event,reel:location.pathname}));
  }
  const prev=watch.querySelector('[rel="prev"]'),next=watch.querySelector('[rel="next"]');
  document.addEventListener("keydown",e=>{
    if(overlay?.classList.contains("open")||/INPUT|TEXTAREA|SELECT|BUTTON|IFRAME|VIDEO/.test(e.target.tagName))return;
    const a=e.key==="ArrowDown"?next:e.key==="ArrowUp"?prev:null;
    if(a){e.preventDefault();location.assign(a.href);}
  });
  // Touch swipe over the navigation/outer viewer area. Native iframe gestures stay with YouTube.
  let start=null;
  const gestureArea=watch.querySelector(".ca-reel-watch > div:first-child");
  gestureArea?.addEventListener("touchstart",e=>{
    if(e.target.closest("iframe,video,button,a,input,select,textarea"))return;
    start={x:e.changedTouches[0].clientX,y:e.changedTouches[0].clientY};
  },{passive:true});
  gestureArea?.addEventListener("touchend",e=>{
    if(!start)return;
    const dx=e.changedTouches[0].clientX-start.x,dy=e.changedTouches[0].clientY-start.y;
    start=null;
    if(Math.abs(dy)<70||Math.abs(dy)<Math.abs(dx)*1.5)return;
    const a=dy<0?next:prev;
    if(a)location.assign(a.href);
  },{passive:true});
  const share=watch.querySelector("[data-ca-share]"),status=watch.querySelector("[data-ca-status]");
  share?.addEventListener("click",async()=>{
    try{
      if(navigator.share)await navigator.share({title:document.title,url:location.href});
      else if(navigator.clipboard){await navigator.clipboard.writeText(location.href);status.textContent="Reel link copied.";}
      else window.prompt("Copy this reel link",location.href);
    }catch(e){if(e.name!=="AbortError")window.prompt("Copy this reel link",location.href);}
  });
});
