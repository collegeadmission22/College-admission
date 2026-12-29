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
  const cleanLink=document.querySelector('link[rel="canonical"]')?.href||location.origin+location.pathname;
  const share=watch.querySelector("[data-ca-share]"),status=watch.querySelector("[data-ca-status]");
  share?.addEventListener("click",async()=>{
    try{
      if(navigator.share)await navigator.share({title:document.title,url:cleanLink});
      else if(navigator.clipboard){await navigator.clipboard.writeText(cleanLink);status.textContent="Reel link copied.";}
      else window.prompt("Copy this reel link",cleanLink);
    }catch(e){if(e.name!=="AbortError")window.prompt("Copy this reel link",cleanLink);}
  });
});

function annualComparison(a,b) {
  const money = n => "₹" + n.toLocaleString("en-IN");
  if(a < 0 || b < 0) return "Check the scholarship amount. It exceeds the listed costs.";
  return "A: " + money(a) + " · B: " + money(b) + " · " +
    (a === b ? "Same annual cost" : "College " + (a < b ? "A" : "B") + " costs " + money(Math.abs(a-b)) + " less per year.");
}
document.addEventListener("DOMContentLoaded",()=>{
  const known=["instagram","facebook","youtube","linkedin","blogger","google"];
  const src=(new URLSearchParams(location.search).get("utm_source")||"").toLowerCase();
  const channel=known.includes(src)?src:"website";
  document.querySelectorAll("[data-ca-cost]").forEach(form=>{
    form.querySelector("button").disabled=false;
    const out=form.querySelector("output");
    form.addEventListener("input",()=>{out.value="";});
    form.addEventListener("submit",e=>{
      e.preventDefault();
      const field=k=>form.elements.namedItem(k).valueAsNumber;
      const total=k=>field("fees"+k)+field("other"+k)-field("aid"+k);
      out.value=annualComparison(total("A"),total("B"));
    });
  });
  const track=(event,label)=>window.dataLayer?.push({event,channel,label,page:location.pathname});
  document.querySelectorAll(".ca-reels .ca-answer").forEach(el=>{
    el.addEventListener("toggle",()=>{if(el.open)track("admission_question",el.querySelector("summary").textContent.slice(0,100));});
  });
  document.querySelectorAll(".ca-reels .ca-reel-chat,.ca-share-row a").forEach(el=>{
    el.addEventListener("click",()=>track(el.closest(".ca-share-row")?"admission_share_click":"whatsapp_click",el.dataset.network||"whatsapp"));
  });
});

document.addEventListener("DOMContentLoaded",()=>{
  const page=document.querySelector(".ca-reels");
  if(!page)return;
  // Move the existing controls, preserving the portal's event handlers.
  const help=document.createElement("aside");
  help.className="ca-help-row";
  help.setAttribute("aria-label","More counselling options");
  for(const el of document.querySelectorAll("body > .whatsapp-float,body > .chat-launcher,body > .messenger-leads"))help.append(el);
  if(help.childElementCount)page.after(help);
  const video=page.querySelector(".ca-reel-stage video[poster]");
  if(!video)return;
  const play=document.createElement("button");
  play.type="button";
  play.className="ca-reel-start";
  play.setAttribute("aria-label","Play "+video.getAttribute("aria-label"));
  play.style.backgroundImage="url("+JSON.stringify(video.poster)+")";
  play.innerHTML='<span aria-hidden="true">▶</span>';
  function reveal(){play.remove();video.controls=true;}
  play.addEventListener("click",()=>{
    reveal();
    video.focus();
    video.play().catch(()=>{const status=page.querySelector("[data-ca-status]");
      if(status)status.textContent="Use the video controls to retry playback.";});
  });
  video.addEventListener("play",reveal,{once:true});
  video.controls=false;
  video.after(play);
});
