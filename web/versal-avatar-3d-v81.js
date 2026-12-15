/* VERSAL AVATAR 8.2 — resilient Three.js bust with always-visible CSS female fallback.
 * Graceful CSS fallback remains active if WebGL or the CDN is unavailable.
 * No external model files, trackers, or backend changes. */
(()=> {
 const stage=document.querySelector('.vu-avatar-stage');
 // The inline SVG is the single source of truth for the visible avatar; do not stack a second 3D face over it.
 if(!stage||stage.querySelector('.vu-avatar-inline-fallback')||stage.dataset.vu3dInit)return;
 stage.dataset.vu3dInit='loading';
 const loadThree=()=>new Promise((resolve,reject)=>{
  if(window.THREE){resolve(window.THREE);return;}
  const s=document.createElement('script');
  s.src='https://cdn.jsdelivr.net/npm/three@0.159.0/build/three.min.js';
  s.onload=()=>window.THREE?resolve(window.THREE):reject(new Error('Three.js did not initialize'));
  s.onerror=()=>reject(new Error('3D library unavailable'));
  document.head.append(s);
 });
 const start=T=>{
  const scene=new T.Scene();
  scene.background=null;
  const camera=new T.PerspectiveCamera(29,1,.1,100);
  camera.position.set(0,.35,5.7);
  const renderer=new T.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));
  renderer.setSize(stage.clientWidth||320,stage.clientHeight||290,false);
  renderer.setClearColor(0x000000,0);
  renderer.outputColorSpace=T.SRGBColorSpace;
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.15;
  renderer.domElement.className='vu-avatar-3d-canvas';
  renderer.domElement.setAttribute('aria-label','Объёмная 3D-модель женского аватара VERSAL с чёрными волосами и фиолетовыми глазами');
  stage.append(renderer.domElement);
  stage.classList.add('vu-avatar-3d-ready');
  const root=new T.Group();scene.add(root);
  const mat=(color,roughness=.55,metalness=0)=>new T.MeshStandardMaterial({color,roughness,metalness});
  const skin=mat(0xe4ad91,.72),skinLight=mat(0xf0c1a6,.65),skinShade=mat(0x9d665b,.8);
  const hair=mat(0x100d19,.28,.12),hairHi=mat(0x342344,.32,.18);
  const cloth=mat(0x21132f,.42,.18),clothTrim=mat(0x9560c5,.3,.35);
  const white=mat(0xfff4f4,.22),iris=mat(0x9b48ed,.2,.2),irisGlow=new T.MeshBasicMaterial({color:0xc783ff});
  const dark=mat(0x21131b,.38),lip=mat(0x9f4f68,.5);
  const add=(geo,material,parent=root,pos=[0,0,0],scale=[1,1,1])=>{
   const m=new T.Mesh(geo,material);m.position.set(...pos);m.scale.set(...scale);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;
  };
  scene.add(new T.HemisphereLight(0xe9d9ff,0x21152c,2.0));
  const key=new T.DirectionalLight(0xffe2d3,3.0);key.position.set(-3,4,5);scene.add(key);
  const fill=new T.PointLight(0x9a4cff,32,8);fill.position.set(2,1.4,2.5);scene.add(fill);
  const rim=new T.PointLight(0x6d42ff,42,7);rim.position.set(-2,1, -1.5);scene.add(rim);
  const torso=add(new T.SphereGeometry(1,48,32),cloth,[0,-1.13,0],[1.04,.62,.48]);
  const neck=add(new T.CylinderGeometry(.29,.34,.72,40),skin,[0,-.55,.02],[1,1,1]);
  const collar=add(new T.TorusGeometry(.36,.035,12,64),clothTrim,[0,-.83,.04],[1,.55,1]);
  collar.rotation.x=Math.PI/2;
  const head=new T.Group();head.position.set(0,.43,0);root.add(head);
  const skull=add(new T.SphereGeometry(1,64,48),skin,head,[0,0,0],[.73,1.02,.64]);
  const chin=add(new T.SphereGeometry(1,40,28),skinLight,head,[0,-.53,.17],[.48,.35,.48]);
  // ears
  for(const side of [-1,1]){
   add(new T.SphereGeometry(1,28,20),skin,head,[side*.72,-.06,-.01],[.14,.24,.13]);
   add(new T.SphereGeometry(1,24,16),skinShade,head,[side*.77,-.06,.08],[.055,.13,.045]);
  }
  // hair cap and long side locks
  const cap=add(new T.SphereGeometry(1,64,40,0,Math.PI*2,0,Math.PI*.61),hair,head,[0,.28,-.04],[.79,.93,.69]);
  const makeLock=(side,offset=0)=>{
   const curve=new T.CatmullRomCurve3([
    new T.Vector3(side*.57,.58,-.02),
    new T.Vector3(side*.72,.15,.02),
    new T.Vector3(side*.76,-.38,.0),
    new T.Vector3(side*.68,-.88,-.03),
    new T.Vector3(side*(.55+offset),-1.23,.02)
   ]);
   const lock=add(new T.TubeGeometry(curve,48,.105,12,false),hair,head);
   lock.material=hair;
   return lock;
  };
  makeLock(-1);makeLock(1);makeLock(-1,.08);makeLock(1,-.08);
  const fringeCurve=new T.CatmullRomCurve3([
   new T.Vector3(-.62,.72,.34),new T.Vector3(-.35,.96,.48),
   new T.Vector3(.05,.91,.58),new T.Vector3(.42,.82,.43),
   new T.Vector3(.62,.56,.27)
  ]);
  add(new T.TubeGeometry(fringeCurve,48,.105,16,false),hairHi,head);
  // Face features grouped for subtle expression movement
  const eyes=[];
  for(const side of [-1,1]){
   const eyeGroup=new T.Group();eyeGroup.position.set(side*.29,.12,.535);head.add(eyeGroup);eyes.push(eyeGroup);
   add(new T.SphereGeometry(1,40,28),white,eyeGroup,[0,0,0],[.19,.105,.07]);
   add(new T.SphereGeometry(1,36,28),iris,eyeGroup,[side*.005,0,.058],[.066,.071,.025]);
   add(new T.SphereGeometry(1,28,20),dark,eyeGroup,[side*.005,0,.079],[.031,.045,.014]);
   add(new T.SphereGeometry(1,16,12),irisGlow,eyeGroup,[-.018,.027,.093],[.015,.015,.008]);
   const brow=add(new T.SphereGeometry(1,32,16),hair,head,[side*.29,.31,.54],[.22,.045,.045]);
   brow.rotation.z=side*.09;
  }
  // nose bridge and soft tip
  add(new T.SphereGeometry(1,32,24),skinLight,head,[0,-.02,.59],[.105,.25,.105]);
  add(new T.SphereGeometry(1,32,24),skin,head,[0,-.19,.66],[.12,.09,.11]);
  for(const side of [-1,1])add(new T.SphereGeometry(1,20,16),skinShade,head,[side*.085,-.205,.65],[.035,.025,.025]);
  // lips and mouth: animate opening on TTS
  const mouth=new T.Group();mouth.position.set(0,-.39,.602);head.add(mouth);
  const mouthBase=add(new T.SphereGeometry(1,32,20),lip,mouth,[0,0,0],[.16,.038,.025]);
  const mouthInner=add(new T.SphereGeometry(1,24,16),dark,mouth,[0,-.006,.018],[.105,.008,.009]);
  add(new T.SphereGeometry(1,24,16),skinLight,head,[-.31,-.23,.49],[.15,.09,.035]);
  add(new T.SphereGeometry(1,24,16),skinLight,head,[.31,-.23,.49],[.15,.09,.035]);
  // Subtle violet ear/temple accents, not embedded in skin
  const halo=new T.Mesh(new T.TorusGeometry(1.17,.012,8,100),new T.MeshBasicMaterial({color:0x9e5aff,transparent:true,opacity:.48}));
  halo.position.set(0,.12,-.58);halo.scale.set(1,1.08,1);head.add(halo);
  const resize=()=>{
   const w=Math.max(220,stage.clientWidth||320),h=Math.max(230,stage.clientHeight||290);
   renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
  };
  const observer=new ResizeObserver(resize);observer.observe(stage);resize();
  const clock=new T.Clock();let raf=0;
  const render=()=>{
   raf=requestAnimationFrame(render);
   if(panelHidden())return;
   const t=clock.getElapsedTime();
   root.rotation.y=Math.sin(t*.38)*.075;
   root.position.y=Math.sin(t*.8)*.025;
   head.rotation.x=Math.sin(t*.45)*.025;
   head.rotation.y=Math.sin(t*.34)*.055;
   const talking=stage.classList.contains('is-speaking');
   const listening=stage.classList.contains('is-listening');
   mouth.scale.y=talking?(0.9+Math.abs(Math.sin(t*13))*.95):.72;
   eyes.forEach((eye,i)=>{
    const blink=(Math.sin(t*1.17+(i*.05))>.985)?0.12:1;
    eye.scale.y=blink;
    eye.position.y=.12+(listening?.015:0);
   });
   halo.rotation.z=t*.08;
   renderer.render(scene,camera);
  };
  function panelHidden(){return !!stage.closest('.versal-universe')?.hidden||document.hidden}
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)renderer.render(scene,camera)});
  render();
  stage.dataset.vu3dInit='ready';
 };
 loadThree().then(start).catch(error=>{
  stage.dataset.vu3dInit='fallback';
  stage.classList.add('vu-avatar-fallback-visible');
  stage.querySelector('.vu-avatar-3d-canvas')?.remove();
  console.warn('VERSAL 3D avatar fallback:',error);
 });
})();