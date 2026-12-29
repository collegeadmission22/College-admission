// Load before unified-quick-enquiry.js. Only intercept the new CTA buttons.
window.addEventListener("click",event=>{
  const button=event.target.closest?.(".ca-reels button[data-open-apply],.ca-reel-strip button[data-open-apply]");
  if(!button || typeof window.caUnifiedEnquiry?.open!=="function")return;
  event.preventDefault();
  event.stopImmediatePropagation();
  const details={};
  if(button.dataset.course)details.course=button.dataset.course;
  if(button.dataset.college)details.preferred_college=button.dataset.college;
  window.caUnifiedEnquiry.open(button,details);
  document.querySelector("[data-ca-watch] video")?.pause();
  if(button.dataset.reelSlug)window.dataLayer?.push({event:"reel_enquiry_open",reel:button.dataset.reelSlug});
},true);
