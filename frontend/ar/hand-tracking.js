import { FilesetResolver, HandLandmarker } from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/+esm";

class MALEUAVHandTracking {
  constructor({container}={}) {
    this.container=container; this.video=null; this.canvas=null; this.ctx=null;
    this.landmarker=null; this.stream=null; this.rafId=null; this.running=false;
    this.lastVideoTime=-1; this.callbacks=[];
    this.state={detected:false,gesture:"none",x:.5,y:.5,z:0,handedness:"unknown",confidence:0};
  }
  async initialize() {
    if(!this.container) throw new Error("Camera container #camera-view was not found.");
    this.container.replaceChildren();
    this.video=document.createElement("video");
    this.video.autoplay=true; this.video.muted=true; this.video.playsInline=true;
    this.canvas=document.createElement("canvas"); this.ctx=this.canvas.getContext("2d");
    this.container.append(this.video,this.canvas);
    const vision=await FilesetResolver.forVisionTasks("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm");
    this.landmarker=await HandLandmarker.createFromOptions(vision,{
      baseOptions:{modelAssetPath:"https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",delegate:"GPU"},
      runningMode:"VIDEO",numHands:1,minHandDetectionConfidence:.6,minHandPresenceConfidence:.6,minTrackingConfidence:.6
    });
    return true;
  }
  async start() {
    if(!this.landmarker) await this.initialize();
    if(!navigator.mediaDevices?.getUserMedia) throw new Error("Camera access requires localhost or HTTPS.");
    this.stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:"user",width:{ideal:1280},height:{ideal:720}}});
    this.video.srcObject=this.stream; await this.video.play();
    this.canvas.width=this.video.videoWidth; this.canvas.height=this.video.videoHeight;
    this.running=true; this.loop();
  }
  loop=()=>{
    if(!this.running)return;
    if(this.video.readyState>=2&&this.video.currentTime!==this.lastVideoTime){
      this.lastVideoTime=this.video.currentTime;
      this.process(this.landmarker.detectForVideo(this.video,performance.now()));
    }
    this.rafId=requestAnimationFrame(this.loop);
  };
  process(results) {
    this.ctx.clearRect(0,0,this.canvas.width,this.canvas.height);
    const p=results.landmarks?.[0];
    if(!p){this.state={...this.state,detected:false,gesture:"none"};this.notify();return;}
    this.draw(p);
    const hand=results.handedness?.[0]?.[0];
    this.state={detected:true,gesture:this.recognize(p),x:1-p[9].x,y:p[9].y,z:p[9].z,handedness:hand?.categoryName||"unknown",confidence:hand?.score||0};
    this.notify();
  }
  recognize(p) {
    const pairs=[[8,6],[12,10],[16,14],[20,18]]; let count=0;
    for(const [tip,joint] of pairs) if(this.distance(p[tip],p[0])>this.distance(p[joint],p[0]))count++;
    if(this.distance(p[4],p[8])<.055)return "pinch";
    if(count===0)return "fist";
    if(count===4)return "open_palm";
    if(p[8].y<p[6].y&&p[12].y>p[10].y&&p[16].y>p[14].y&&p[20].y>p[18].y)return "point";
    if(count===2)return "two_fingers";
    return "unknown";
  }
  distance(a,b){return Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);}
  draw(p) {
    const links=[[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];
    this.ctx.lineWidth=3;this.ctx.strokeStyle="#00ff99";this.ctx.fillStyle="#b8ffdf";
    for(const [a,b] of links){this.ctx.beginPath();this.ctx.moveTo(p[a].x*this.canvas.width,p[a].y*this.canvas.height);this.ctx.lineTo(p[b].x*this.canvas.width,p[b].y*this.canvas.height);this.ctx.stroke();}
    for(const q of p){this.ctx.beginPath();this.ctx.arc(q.x*this.canvas.width,q.y*this.canvas.height,4,0,Math.PI*2);this.ctx.fill();}
  }
  onUpdate(fn){if(typeof fn==="function")this.callbacks.push(fn);}
  notify(){const snapshot={...this.state};this.callbacks.forEach(fn=>fn(snapshot));window.dispatchEvent(new CustomEvent("male-uav-hand-update",{detail:snapshot}));}
  getState(){return {...this.state};}
  stop(){this.running=false;if(this.rafId!==null)cancelAnimationFrame(this.rafId);this.rafId=null;this.stream?.getTracks().forEach(t=>t.stop());this.stream=null;if(this.video)this.video.srcObject=null;this.ctx?.clearRect(0,0,this.canvas.width,this.canvas.height);this.state.detected=false;this.state.gesture="none";this.notify();}
  dispose(){this.stop();this.landmarker?.close();this.landmarker=null;this.callbacks=[];}
}
window.MALEUAVHandTracking=MALEUAVHandTracking;
