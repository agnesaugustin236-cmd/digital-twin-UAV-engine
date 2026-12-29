class MALEUAVARController {
  constructor(){this.handTracker=null;this.started=false;}
  async initialize(){
    const container=document.getElementById("camera-view");
    if(!container)throw new Error("Camera panel was not found.");
    if(!window.MALEUAVHandTracking)throw new Error("Hand-tracking module has not loaded.");
    this.handTracker=new window.MALEUAVHandTracking({container});
    await this.handTracker.initialize();
    this.handTracker.onUpdate(hand=>this.handleHandUpdate(hand));
    return true;
  }
  async start(){if(!this.handTracker)await this.initialize();await this.handTracker.start();this.started=true;}
  handleHandUpdate(hand){
    const control={detected:Boolean(hand.detected),gesture:hand.detected?hand.gesture:"none",x:hand.x,y:hand.y,z:hand.z};
    window.MALE_UAV_AR_ENGINE3D?.setGestureControl(control);
    window.dispatchEvent(new CustomEvent("male-uav-ar-gesture",{detail:control}));
  }
  stop(){this.handTracker?.stop();this.started=false;}
  dispose(){this.handTracker?.dispose();this.handTracker=null;this.started=false;}
}
window.MALEUAVARController=MALEUAVARController;
