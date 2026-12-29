import * as THREE from "three";
import {GLTFLoader} from "three/addons/loaders/GLTFLoader.js";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";

const container=document.getElementById("engine-view");
const status=document.getElementById("engine-status");
if(!container)throw new Error('Missing "#engine-view" container.');

const scene=new THREE.Scene();scene.background=new THREE.Color(0x081426);
const camera=new THREE.PerspectiveCamera(45,Math.max(container.clientWidth,1)/Math.max(container.clientHeight,1),.1,1000);
camera.position.set(4,3,5);
const renderer=new THREE.WebGLRenderer({antialias:true});
renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));renderer.setSize(container.clientWidth,container.clientHeight);renderer.outputColorSpace=THREE.SRGBColorSpace;container.appendChild(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.dampingFactor=.06;
scene.add(new THREE.AmbientLight(0xffffff,1.5));
const key=new THREE.DirectionalLight(0xffffff,2);key.position.set(5,8,6);scene.add(key);
const fill=new THREE.DirectionalLight(0x6ba8ff,.7);fill.position.set(-5,2,-4);scene.add(fill);

let engine=null,gestureEnabled=true,telemetry=null,targetX=0,targetY=0;
const partNodes=new Map(),originalMaterials=new Map();
const aliases={hp_turbine:["Turbina 1"],turbocharger:["Turbina 1"],lubrication_system:["Korpus maslo","Filtr"],oil_system:["Korpus maslo","Filtr"],combustion_chamber:["Cylindr 1","Cylindr 2","Cylindr 001","Cylindr 002"],cylinders:["Cylindr 1","Cylindr 2","Cylindr 001","Cylindr 002"],exhaust_system:["Truba vyhlopnaya","Summator vyhlopa","Koleno1","Koleno2","Koleno3","Koleno4"],intake_system:["Vhodnoy kollektor","Patrubok vhodnoy"]};

function setPartStatus(name,state="ok"){
  if(!engine||!name)return false;
  let matched=false;
  for(const alias of aliases[String(name).toLowerCase()]||[String(name)]){
    for(const node of partNodes.get(alias)||[]){
      node.traverse(child=>{
        if(!child.isMesh)return;
        if(!originalMaterials.has(child))originalMaterials.set(child,child.material);
        const original=originalMaterials.get(child);
        if(["ok","normal","clear"].includes(String(state).toLowerCase())){child.material=original;return;}
        const tint=String(state).toLowerCase()==="alert"?0xff3030:0xffc247;
        const source=Array.isArray(original)?original:[original];
        const changed=source.map(mat=>{const m=mat.clone();if(m.color)m.color.lerp(new THREE.Color(tint),.48);if(m.emissive){m.emissive.setHex(tint);m.emissiveIntensity=state==="alert"?.65:.3;}return m;});
        child.material=Array.isArray(original)?changed:changed[0];
      });
      matched=true;
    }
  }
  if(!matched)console.info(`[MALE UAV AR] No GLB mapping for ${name}`);
  return matched;
}
function setTelemetry(data={}){telemetry={...data};window.dispatchEvent(new CustomEvent("male-uav-ar-telemetry",{detail:{telemetry:{...telemetry}}}));}
function setGestureControl(c={}){
  if(!engine||!c.detected)return;
  if(c.gesture==="fist"){gestureEnabled=false;return;}
  if(["open_palm","point","two_fingers","pinch"].includes(c.gesture))gestureEnabled=true;
  if(!gestureEnabled)return;
  targetY=((THREE.MathUtils.clamp(Number(c.x)||.5,0,1))-.5)*Math.PI*1.5;
  targetX=(.5-THREE.MathUtils.clamp(Number(c.y)||.5,0,1))*.9;
}
window.MALE_UAV_AR_ENGINE3D={setTelemetry,setPartStatus,setGestureControl,getTelemetry:()=>telemetry?{...telemetry}:null,isLoaded:()=>Boolean(engine),getNodeNames:()=>[...partNodes.keys()].sort()};

new GLTFLoader().load("../models/Rotax_914_Engine.glb",gltf=>{
  engine=gltf.scene;scene.add(engine);
  engine.traverse(node=>{if(node.name){if(!partNodes.has(node.name))partNodes.set(node.name,[]);partNodes.get(node.name).push(node);}});
  const bounds=new THREE.Box3().setFromObject(engine),center=bounds.getCenter(new THREE.Vector3()),size=bounds.getSize(new THREE.Vector3());
  engine.position.sub(center);const max=Math.max(size.x,size.y,size.z)||1,d=max*2.2;
  camera.position.set(d,d*.65,d);camera.lookAt(0,0,0);controls.target.set(0,0,0);controls.minDistance=max*.5;controls.maxDistance=max*8;controls.update();
  status.textContent="MODEL LOADED";status.classList.add("good");
  window.dispatchEvent(new CustomEvent("male-uav-ar-engine-ready",{detail:{nodeCount:partNodes.size}}));
},undefined,error=>{console.error("3D engine load failed:",error);status.textContent="MODEL LOAD FAILED";status.classList.add("bad");});

function animate(){requestAnimationFrame(animate);if(engine&&gestureEnabled){engine.rotation.x+=(targetX-engine.rotation.x)*.08;engine.rotation.y+=(targetY-engine.rotation.y)*.08;}controls.update();renderer.render(scene,camera);}
animate();
window.addEventListener("resize",()=>{const w=container.clientWidth,h=container.clientHeight;if(!w||!h)return;camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h);});
