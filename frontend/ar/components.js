document.addEventListener("DOMContentLoaded",()=>{
  const start=document.getElementById("start-camera"),stop=document.getElementById("stop-camera");
  const gesture=document.getElementById("gesture-value"),x=document.getElementById("hand-x"),y=document.getElementById("hand-y");
  const cameraStatus=document.getElementById("camera-status"),arStatus=document.getElementById("ar-status"),placeholder=document.getElementById("camera-placeholder");
  let controller=null;
  function showHand(hand){
    if(!hand.detected){gesture.textContent="NONE";x.textContent="--";y.textContent="--";return;}
    gesture.textContent=hand.gesture.toUpperCase();x.textContent=hand.x.toFixed(2);y.textContent=hand.y.toFixed(2);
  }
  start.addEventListener("click",async()=>{
    start.disabled=true;start.textContent="STARTING...";arStatus.textContent="Requesting camera access...";
    try{
      controller=new window.MALEUAVARController();await controller.initialize();controller.handTracker.onUpdate(showHand);await controller.start();
      if(placeholder)placeholder.hidden=true;cameraStatus.textContent="CAMERA LIVE";cameraStatus.classList.add("good");arStatus.textContent="Camera and hand tracking active";stop.disabled=false;
    }catch(error){
      console.error("AR camera startup failed:",error);arStatus.textContent=error.message||"Camera start failed";cameraStatus.textContent="CAMERA ERROR";start.disabled=false;start.textContent="Try again";controller?.dispose();controller=null;
    }
  });
  stop.addEventListener("click",()=>{
    controller?.dispose();controller=null;start.disabled=false;start.textContent="Start camera";stop.disabled=true;
    cameraStatus.textContent="CAMERA OFF";arStatus.textContent="Camera stopped";gesture.textContent="NONE";x.textContent="--";y.textContent="--";if(placeholder)placeholder.hidden=false;
  });
  window.addEventListener("male-uav-ar-engine-ready",()=>{const s=document.getElementById("engine-status");if(s)s.textContent="MODEL LOADED";});
  window.addEventListener("male-uav-ar-gesture",event=>{
    const g=event.detail?.gesture;
    if(g==="fist")arStatus.textContent="Fist detected – gesture rotation paused";
    else if(g&&g!=="none")arStatus.textContent=`Tracking gesture: ${g}`;
    else arStatus.textContent="Camera active – waiting for hand";
  });
  window.addEventListener("beforeunload",()=>controller?.dispose());
});
