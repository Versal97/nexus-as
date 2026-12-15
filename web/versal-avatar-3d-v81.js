/* VERSAL AVATAR 9.0 — procedural female 3D bust for iPhone Safari.
 * Uses Three.js from CDN; SVG remains as an accessible fallback if WebGL is unavailable.
 * No external avatar model, tracking, or microphone activation. */
(()=> {
 'use strict';
 const stage=document.querySelector('.vu-avatar-stage');
 if(!stage||stage.dataset.vu3dInit)return;
 stage.dataset.vu3dInit='loading';
 const loadThree=()=>new Promise((resolve,reject)=>{
  if(window.THREE){resolve(window.THREE);return;}
  const urls=[
   'https://cdn.jsdelivr.net/npm/three@0.159.0/build/three.min.js',
   'https://unpkg.com/three@0.159.0/build/three.min.js'
  ];
  const attempt=i=>{
   if(i>=urls.length){reject(new Error('Three.js CDN недоступен'));return;}
   const script=document.createElement('script');
   script.src=urls[i];script.async=true;
   script.onload=()=>window.THREE?resolve(window.THREE):attempt(i+1);
   script.onerror=()=>{script.remove();attempt(i+1);};
   document.head.append(script);
  };
  attempt(0);
 });
 const start=T=>{
  const scene=new T.Scene();
  const camera=new T.PerspectiveCamera(28,1,.1,100);
  camera.position.set(0,.12,6.15);
  const renderer=new T.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));
  renderer.setClearColor(0x000000,0);
  renderer.outputColorSpace=T.SRGBColorSpace;
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.12;
  renderer.domElement.className='vu-avatar-3d-canvas';
  renderer.domElement.setAttribute('role','img');
  renderer.domElement.setAttribute('aria-label','Анимированная объёмная 3D-девушка VERSAL с длинными чёрными волосами и фиолетовыми глазами');
  stage.append(renderer.domElement);
  const root=new T.Group();scene.add(root);
  const mat=(color,roughness=.55,metalness=0,extra={})=>new T.MeshStandardMaterial({color,roughness,metalness,...extra});
  const skin=mat(0xe9b89f,.72),skinLight=mat(0xf4cbb4,.68),skinShade=mat(0x9e665c,.8);
  const hair=mat(0x090811,.3,.08),hairMid=mat(0x171124,.32,.12),hairGlow=mat(0x39234d,.34,.18);
  const cloth=mat(0x21132f,.42,.18),clothLight=mat(0x49305e,.38,.2),trim=mat(0xb47aff,.3,.35,{emissive:0x32104c,emissiveIntensity:.3});
  const sclera=mat(0xfff5f7,.25),iris=mat(0x9a42e8,.22,.15,{emissive:0x45106e,emissiveIntensity:.55}),pupil=mat(0x160d22,.18);
  const lip=mat(0xa94e70,.42),dark=mat(0x24131e,.5);
  const sphere=new T.SphereGeometry(1,48,36);
  const add=(geometry,material,parent=root,pos=[0,0,0],scale=[1,1,1])=>{
   const mesh=new T.Mesh(geometry,material);
   mesh.position.set(...pos);mesh.scale.set(...scale);mesh.castShadow=true;mesh.receiveShadow=true;parent.add(mesh);return mesh;
  };
  const curveTube=(points,radius,material,parent=root,segments=56,tubular=12)=>{
   const curve=new T.CatmullRomCurve3(points.map(p=>new T.Vector3(...p)));
   return add(new T.TubeGeometry(curve,segments,radius,tubular,false),material,parent);
  };
  scene.add(new T.HemisphereLight(0xf1e6ff,0x211329,2.1));
  const key=new T.DirectionalLight(0xffdfd1,3.2);key.position.set(-3.2,4.2,5);scene.add(key);
  const fill=new T.PointLight(0x9c4cff,34,8);fill.position.set(2,1.1,2.8);scene.add(fill);
  const rim=new T.PointLight(0x713bff,42,8);rim.position.set(-2.2,1.6,-2);scene.add(rim);
  const backHair=add(sphere,hair,root,[0,.02,-.29],[.92,1.2,.48]);
  // Shoulders and tailored purple jacket
  add(new T.SphereGeometry(1,56,36),cloth,root,[0,-1.13,-.02],[1.22,.67,.55]);
  add(new T.SphereGeometry(1,48,32),clothLight,root,[-.48,-1.12,.31],[.43,.57,.17]);
  add(new T.SphereGeometry(1,48,32),cloth,root,[.48,-1.12,.31],[.43,.57,.17]);
  curveTube([[-.72,-.88,.43],[-.42,-1.15,.49],[-.16,-1.48,.43]],.025,trim);
  curveTube([[.72,-.88,.43],[.42,-1.15,.49],[.16,-1.48,.43]],.025,trim);
  // Neck and collar
  add(new T.CylinderGeometry(.27,.34,.72,40),skin,root,[0,-.55,.02]);
  const collar=add(new T.TorusGeometry(.35,.035,12,64),trim,root,[0,-.84,.04],[1,.55,1]);collar.rotation.x=Math.PI/2;
  const head=new T.Group();head.position.set(0,.43,.02);root.add(head);
  add(sphere,skin,head,[0,0,0],[.73,1.02,.64]);
  add(sphere,skinLight,head,[0,-.52,.17],[.48,.34,.47]);
  // Long back hair and side curtains
  add(sphere,hair,head,[0,.25,-.22],[.81,.96,.58]);
  const sideLocks=[-.78,-.62,-.48,.48,.62,.78];
  sideLocks.forEach((x,i)=>{
   const side=Math.sign(x),depth=(i%2)*.09;
   curveTube([[side*.52,.55,-.02-depth],[side*.76,.18,-.02-depth],[side*.79,-.35,-.04-depth],[side*.73,-.88,-.03-depth],[side*(.66+(i%2)*.08),-1.42,.02-depth]],.105-(i%3)*.012,i%2?hairMid:hair,head,64,14);
  });
  // Crown cap, swept fringe and fine highlights
  add(new T.SphereGeometry(1,64,44,0,Math.PI*2,0,Math.PI*.61),hair,head,[0,.31,-.04],[.79,.93,.69]);
  curveTube([[-.65,.62,.34],[-.42,.91,.49],[-.1,.95,.56],[.28,.86,.49],[.62,.55,.3]],.115,hairMid,head,64,16);
  curveTube([[-.48,.79,.43],[-.2,.9,.55],[.13,.88,.55],[.42,.72,.43]],.018,hairGlow,head,48,8);
  curveTube([[-.69,.2,.17],[-.72,-.32,.15],[-.68,-.92,.1]],.014,hairGlow,head,48,8);
  curveTube([[.69,.2,.17],[.72,-.32,.15],[.68,-.92,.1]],.014,hairGlow,head,48,8);
  // Ears
  for(const side of [-1,1]){
   add(sphere,skin,head,[side*.72,-.06,-.01],[.14,.23,.13]);
   add(sphere,skinShade,head,[side*.77,-.06,.08],[.052,.12,.04]);
  }
  // Eyes, violet irises, pupils, catchlights and brows
  const eyes=[],irises=[];
  for(const side of [-1,1]){
   const eye=new T.Group();eye.position.set(side*.29,.12,.535);head.add(eye);eyes.push(eye);
   add(sphere,sclera,eye,[0,0,0],[.19,.105,.07]);
   const irisMesh=add(sphere,iris,eye,[side*.005,0,.058],[.068,.073,.027]);irises.push(irisMesh);
   add(sphere,pupil,eye,[side*.005,0,.081],[.031,.045,.016]);
   add(sphere,mat(0xffffff,.15,0,{emissive:0xffffff,emissiveIntensity:.2}),eye,[-.018,.027,.096],[.016,.018,.009]);
   curveTube([[-.19,.035,.025],[-.1,.105,.045],[0,.12,.05],[.1,.105,.045],[.19,.035,.025]],.018,hair,eye,28,8);
   const brow=add(sphere,hairMid,head,[side*.29,.31,.54],[.22,.045,.045]);brow.rotation.z=side*.09;
  }
  // Nose bridge, tip and subtle nostrils
  add(sphere,skinLight,head,[0,-.02,.59],[.095,.24,.1]);
  add(sphere,skin,head,[0,-.19,.66],[.12,.085,.105]);
  for(const side of [-1,1])add(sphere,skinShade,head,[side*.082,-.205,.65],[.03,.018,.02]);
  // Soft cheeks and lips with animated jaw
  add(sphere,skinLight,head,[-.31,-.23,.49],[.15,.09,.035]);
  add(sphere,skinLight,head,[.31,-.23,.49],[.15,.09,.035]);
  const mouth=new T.Group();mouth.position.set(0,-.39,.602);head.add(mouth);
  add(sphere,lip,mouth,[0,0,0],[.155,.036,.025]);
  const mouthOpen=add(sphere,dark,mouth,[0,-.012,.02],[.105,.008,.01]);
  curveTube([[-.14,.018,.018],[0,.045,.022],[.14,.018,.018]],.012,skinLight,mouth,24,8);
  // Violet halo behind head
  const halo=new T.Mesh(new T.TorusGeometry(1.18,.012,8,120),new T.MeshBasicMaterial({color:0x9e5aff,transparent:true,opacity:.5}));
  halo.position.set(0,.13,-.62);halo.scale.set(1,1.08,1);head.add(halo);
  const resize=()=>{
   const w=Math.max(240,stage.clientWidth||340),h=Math.max(250,stage.clientHeight||310);
   renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
  };
  const resizeObserver=new ResizeObserver(resize);resizeObserver.observe(stage);resize();
  let pointerX=0,pointerY=0,targetX=0,targetY=0;
  stage.addEventListener('pointermove',event=>{
   const rect=stage.getBoundingClientRect();
   targetX=((event.clientX-rect.left)/rect.width-.5)*.24;
   targetY=((event.clientY-rect.top)/rect.height-.5)*.12;
  },{passive:true});
  stage.addEventListener('pointerleave',()=>{targetX=0;targetY=0;},{passive:true});
  const clock=new T.Clock();
  const render=()=>{
   if(!stage.isConnected){resizeObserver.disconnect();renderer.dispose();return;}
   requestAnimationFrame(render);
   if(stage.closest('.versal-universe')?.hidden||document.hidden)return;
   const t=clock.getElapsedTime();
   pointerX+=(targetX-pointerX)*.035;pointerY+=(targetY-pointerY)*.035;
   root.rotation.y=Math.sin(t*.32)*.045+pointerX;
   root.position.y=Math.sin(t*.75)*.025;
   head.rotation.x=Math.sin(t*.42)*.018+pointerY;
   head.rotation.y=Math.sin(t*.3)*.035+pointerX*.35;
   const talking=stage.classList.contains('is-speaking');
   const listening=stage.classList.contains('is-listening');
   mouth.scale.y=talking?(1.05+Math.abs(Math.sin(t*12))*.95):.72;
   mouthOpen.scale.y=talking?(0.028+Math.abs(Math.sin(t*12))*.022):.006;
   eyes.forEach((eye,i)=>{
    const phase=Math.sin(t*.95+i*.07);
    const blink=(Math.sin(t*1.13+i*2.7)>.986)?.08:1;
    eye.scale.y=blink;
    eye.position.y=.12+(listening?.012:0)+phase*.002;
   });
   irises.forEach((irisMesh,i)=>{irisMesh.position.x=(i===0?-.005:.005)+Math.sin(t*.48)*.008;});
   halo.rotation.z=t*.07;
   renderer.render(scene,camera);
  };
  render();
  stage.dataset.vu3dInit='ready';
  stage.classList.add('vu-avatar-3d-ready');
  stage.querySelector('.vu-avatar-inline-fallback')?.setAttribute('aria-hidden','true');
 };
 loadThree().then(start).catch(error=>{
  stage.dataset.vu3dInit='fallback';
  stage.classList.remove('vu-avatar-3d-ready');
  stage.querySelector('.vu-avatar-3d-canvas')?.remove();
  console.warn('VERSAL 3D avatar fallback:',error);
 });
})();