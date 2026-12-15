/* VERSAL AI — concept 30: New Rodin v2.5 rigged Purple Intelligence, female photorealistic avatar.
 * Rodin v2.5 reference-generated character with Meshy Mixamo rig and idle animation.
 * Fully female proportions, long black hair, violet irises, natural skin, dark plum evening look.
 * Microphone access is not requested here; animation follows existing voice UI state only.
 */

(() => {
  'use strict';
  const stage = document.querySelector('.vu-avatar-stage');
  if (!stage || stage.dataset.vu3dInit) return;
  stage.dataset.vu3dInit = 'loading';
  const loadingNote = document.createElement('div');
  loadingNote.className = 'vu-avatar-loading';
  loadingNote.textContent = 'Загружаю выбранную 3D-модель VERSAL…';
  stage.append(loadingNote);

  const ASSETS = 'https://cdn.jsdelivr.net/gh/abdulrehman043/humanforge@b629cbc9106f0565c909c4fa15cd91e5c98b38cf/assets/human';
  const CONFIG = {
    gender: 0,
    age: 0.16,
    muscle: 0.36,
    weight: 0.44,
    height: 0.5,
    proportions: 0.5,
    cupSize: 0.62,
    firmness: 0.52,
    african: 0.05,
    asian: 0.05,
    caucasian: 0.9,
    detail: {
      headOval: 0.72,
      headWidth: -0.08,
      faceFat: -0.12,
      cheekBones: 0.16,
      eyeSize: 0.08,
      eyeOpening: 0.12,
      eyeTilt: 0.04,
      browHeight: 0.08,
      noseWidth: -0.08,
      noseTip: 0.06,
      upperLip: 0.08,
      lowerLip: 0.1,
      mouthCorners: 0.12
    },
    skin: 'young_caucasian_female',
    skinTint: '#fff7f1',
    eyes: 'deepblue',
    eyebrows: 'eyebrow001',
    eyebrowColor: '#17101f',
    eyelashes: 'eyelashes01',
    hair: 'culturalibre_hair_01',
    hairColor: '#100b18',
    clothes: ['gown01'],
    garmentColors: { outfit: '#191020' }
  };

  const withTimeout = (promise, label, ms = 45000) => Promise.race([promise, new Promise((_, reject) => setTimeout(() => reject(new Error(label + ' — превышено время ожидания (' + Math.round(ms / 1000) + ' сек). Проверь интернет и доступ к CDN.')), ms))]);

  let renderer, observer, raf = 0, avatar, scene, camera, head, neck, spine, chest, leftShoulder, rightShoulder, jawBone, leftEyeBone, rightEyeBone, customMixer = null, customMorphs = [], idleActions = [], walkAction = null, rightUpperArm = null, rightForeArm = null, leftUpperArm = null, leftForeArm = null;
  let cameraCenter = null, cameraBaseDistance = 1, cameraZoom = 1, cameraTargetZoom = 1;
  let disposed = false;
  const start = async () => {
    try {
      // Dynamic imports keep CDN/module failures inside this visible error handler.
      const THREE = await withTimeout(import('three'), 'Загрузка библиотеки Three.js');
      if (disposed || !stage.isConnected) return;

      // Load the reference-matched VERSAL character GLB from fal CDN; skeletal rig and facial morphs are checked at runtime.
      // A portrait is only a visual reference; this loader expects a real mesh + skeleton.
      let customScene = null;
      try {
        const { GLTFLoader } = await withTimeout(import('https://cdn.jsdelivr.net/npm/three@0.186.1/examples/jsm/loaders/GLTFLoader.js'), 'Загрузка GLTFLoader');
        const loader = new GLTFLoader();
        const modelUrl = "https://nexus-ai-api-5zcj.onrender.com/v1/avatar/model.glb?v=2";
        loadingNote.textContent = 'Соединяюсь с сервером 3D-модели VERSAL…';
        const gltf = await withTimeout(new Promise((resolve, reject) => {
          loader.load(modelUrl, resolve, progress => {
            const loaded = progress.loaded || 0;
            const total = progress.total || 0;
            const mb = (loaded / 1048576).toFixed(1);
            loadingNote.textContent = total > 0
              ? 'Загружаю 3D-модель VERSAL… ' + Math.round(loaded / total * 100) + '% (' + mb + ' МБ)'
              : 'Загружаю 3D-модель VERSAL… ' + mb + ' МБ';
          }, reject);
        }), 'Загрузка 3D-модели через VERSAL API', 180000);
        customScene = gltf.scene;
        let hasMesh = false;
        customScene.traverse(node => { if (node.isMesh) hasMesh = true; });
        if (!hasMesh) throw new Error('Файл открылся, но в нём не найдена геометрия 3D-модели.');
        if (gltf.animations?.length) {
          customMixer = new THREE.AnimationMixer(customScene);
          const playbackRate = 1.15;
          gltf.animations.forEach(clip => {
            const action = customMixer.clipAction(clip);
            action.setEffectiveTimeScale(playbackRate);
            action.setEffectiveWeight(1);
            action.play();
            idleActions.push(action);
            console.info('[VERSAL avatar] animation:', clip.name || 'unnamed',
              'duration:', Number(clip.duration.toFixed(2)), 's',
              'speed:', playbackRate + 'x');
          });
          stage.dataset.vu3dAnimationCount = String(gltf.animations.length);
          stage.dataset.vu3dPlaybackRate = String(playbackRate);
        } else {
          stage.dataset.vu3dAnimationCount = '0';
          console.warn('[VERSAL avatar] GLB has no embedded animation clips');
        }
      } catch (assetError) {
        throw new Error('Не удалось загрузить выбранную модель с fal CDN: ' + String(assetError?.message || assetError).slice(0, 180));
      }
      if (disposed || !stage.isConnected) return;

      // Load the matching walk cycle generated for this exact Mixamo-rigged character.
      // It is optional: if the CDN is unavailable, the character still moves physically with a subtle step cycle.
      try {
        const { GLTFLoader: WalkingGLTFLoader } = await withTimeout(import('https://cdn.jsdelivr.net/npm/three@0.186.1/examples/jsm/loaders/GLTFLoader.js'), 'Подключение загрузчика анимации ходьбы');
        const walkLoader = new WalkingGLTFLoader();
        const walkingUrl = 'https://v3b.fal.media/files/b/0ab685e1/1Xo1co51MFIsPb3OjbxG9_walking.glb';
        const walkingGltf = await withTimeout(new Promise((resolve, reject) => walkLoader.load(walkingUrl, resolve, undefined, reject)), 'Загрузка анимации ходьбы VERSAL', 60000);
        if (walkingGltf.animations?.length && customMixer) {
          walkAction = customMixer.clipAction(walkingGltf.animations[0]);
          walkAction.setLoop(THREE.LoopRepeat);
          walkAction.enabled = true;
          stage.dataset.vu3dWalking = 'ready';
        }
      } catch (walkError) {
        stage.dataset.vu3dWalking = 'procedural-fallback';
        console.warn('[VERSAL avatar] matching walk cycle unavailable; using procedural stepping:', walkError);
      }
      if (disposed || !stage.isConnected) return;

      if (customScene) {
        const bounds = new THREE.Box3().setFromObject(customScene);
        const size = bounds.getSize(new THREE.Vector3());
        const center = bounds.getCenter(new THREE.Vector3());
        const scale = 1.68 / Math.max(size.y, 0.001);
        customScene.scale.setScalar(scale);
        customScene.position.set(-center.x * scale, -bounds.min.y * scale, -center.z * scale);
        avatar = {
          group: customScene,
          bones: [],
          metrics: () => ({ headY: 1.43 }),
          setExpression: (name, value) => {
            // Accept common glTF, ARKit, Ready Player Me and Blender naming conventions.
            const aliases = {
              jawOpen: ['jawOpen', 'mouthOpen', 'viseme_aa', 'viseme_AA', 'jaw_open'],
              mouthSmile: ['mouthSmile', 'mouthSmileLeft', 'mouthSmileRight', 'mouth_smile', 'smile'],
              browInnerUp: ['browInnerUp', 'browsUp', 'brow_inner_up'],
              eyeBlinkLeft: ['eyeBlinkLeft', 'blinkLeft', 'EyeBlink_L', 'eye_blink_l', 'blink_left', 'eyesClosedLeft'],
              eyeBlinkRight: ['eyeBlinkRight', 'blinkRight', 'EyeBlink_R', 'eye_blink_r', 'blink_right', 'eyesClosedRight']
            };
            const normalize = key => String(key).toLowerCase().replace(/[^a-z0-9]/g, '');
            const wanted = new Set((aliases[name] || [name]).map(normalize));
            for (const mesh of customMorphs) {
              const dict = mesh.morphTargetDictionary || {};
              for (const [key, index] of Object.entries(dict)) {
                if (wanted.has(normalize(key)) && mesh.morphTargetInfluences && Number.isInteger(index)) {
                  mesh.morphTargetInfluences[index] = Math.max(0, Math.min(1, value));
                }
              }
            }
          },
          dispose: () => {
            customMixer?.stopAllAction();
            customScene.traverse(node => {
              if (node.isMesh) {
                node.geometry?.dispose();
                const materials = Array.isArray(node.material) ? node.material : [node.material];
                materials.forEach(material => material?.dispose());
              }
            });
          }
        };
        customScene.traverse(node => {
          if (node.isBone) avatar.bones.push(node);
          if (node.isMesh && node.morphTargetDictionary) customMorphs.push(node);
        });
        const availableFacialShapes = [...new Set(customMorphs.flatMap(mesh => Object.keys(mesh.morphTargetDictionary || {})))];
        stage.dataset.facialRig = availableFacialShapes.length ? 'blendshapes' : 'not-detected';
        stage.dataset.facialShapeCount = String(availableFacialShapes.length);
        console.info('[VERSAL avatar] Facial blendshapes:', availableFacialShapes.length, availableFacialShapes);
      }
      if (disposed || !stage.isConnected) { avatar.dispose(); return; }

      scene = new THREE.Scene();
      camera = new THREE.PerspectiveCamera(26, 1, 0.05, 40);
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: false, powerPreference: 'high-performance' });
      // Keep GPU work bounded on laptops and phones; the avatar remains sharp enough at this scale.
      const isTouchDevice = window.matchMedia?.('(pointer: coarse)').matches;
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isTouchDevice ? 0.85 : 1.0));
      renderer.setClearColor(0x000000, 0);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.12;
      renderer.domElement.className = 'vu-avatar-3d-canvas';
      renderer.domElement.setAttribute('role', 'img');
      renderer.domElement.setAttribute('aria-label', 'Реалистичный женский 3D-аватар VERSAL: длинные чёрные волосы, фиолетовые глаза и живая мимика');
      renderer.domElement.style.touchAction = 'pan-y';
      stage.append(renderer.domElement);

      scene.add(avatar.group);
      scene.add(new THREE.HemisphereLight(0xfff1e8, 0x211329, 1.8));
      const key = new THREE.DirectionalLight(0xffe6d9, 2.6);
      key.position.set(-2.8, 3.8, 4.5);
      scene.add(key);
      const fill = new THREE.DirectionalLight(0xc9a7ff, 1.05);
      fill.position.set(3.2, 1.4, 3.2);
      scene.add(fill);
      const rim = new THREE.DirectionalLight(0x8e4cff, 1.7);
      rim.position.set(-2, 2.4, -3);
      scene.add(rim);

      // Preserve the eye whites and tint only the cool blue iris pixels toward violet.
      // The base eye texture stays photorealistic; this is a shader tint, not a flat purple eyeball.
      const eyeMesh = avatar.group.getObjectByName('eyes-high-poly');
      const eyeMaterials = eyeMesh ? (Array.isArray(eyeMesh.material) ? eyeMesh.material : [eyeMesh.material]) : [];
      eyeMaterials.forEach(material => {
        material.color?.set('#ffffff');
        material.onBeforeCompile = shader => {
          shader.fragmentShader = shader.fragmentShader.replace(
            '#include <map_fragment>',
            `#include <map_fragment>
             float irisBlue = smoothstep(0.015, 0.11, diffuseColor.b - diffuseColor.r)
                            * smoothstep(0.0, 0.10, diffuseColor.b - diffuseColor.g * 0.96);
             vec3 violetIris = vec3(diffuseColor.r * 1.55, diffuseColor.g * 0.78, diffuseColor.b * 1.28);
             diffuseColor.rgb = mix(diffuseColor.rgb, violetIris, clamp(irisBlue, 0.0, 0.82));`
          );
        };
        material.customProgramCacheKey = () => 'versal-concept-28-violet-irises';
        material.needsUpdate = true;
      });

      head = avatar.bones.find(b => b.name.endsWith(':Head')) || avatar.bones.find(b => b.name.endsWith('Head'));
      neck = avatar.bones.find(b => b.name.endsWith(':Neck')) || avatar.bones.find(b => b.name.endsWith('Neck'));
      spine = avatar.bones.find(b => /(?:^|:)Spine$/.test(b.name)) || avatar.bones.find(b => /Spine$/.test(b.name));
      chest = avatar.bones.find(b => /(?:^|:)Spine2$/.test(b.name) || /Chest$/.test(b.name)) || avatar.bones.find(b => /Spine2$/.test(b.name));
      leftShoulder = avatar.bones.find(b => /LeftShoulder$/.test(b.name));
      rightShoulder = avatar.bones.find(b => /RightShoulder$/.test(b.name));
      const boneKey = bone => String(bone?.name || '').toLowerCase().replace(/[^a-z0-9]/g, '');
      const rightArmCandidates = avatar.bones.filter(b => /right|arm|forearm|upperarm|lowerarm/i.test(b.name));
      rightUpperArm = avatar.bones.find(b => {
        const n = boneKey(b);
        return n.endsWith('rightarm') || n.endsWith('rightupperarm') || n.endsWith('upperarmr') || n.endsWith('rupperarm');
      });
      rightForeArm = avatar.bones.find(b => {
        const n = boneKey(b);
        return n.endsWith('rightforearm') || n.endsWith('rightlowerarm') || n.endsWith('forearmr') || n.endsWith('lowerarmr') || n.endsWith('rforearm');
      });
      leftUpperArm = avatar.bones.find(b => {
        const n = boneKey(b);
        return n.endsWith('leftarm') || n.endsWith('leftupperarm') || n.endsWith('upperarml') || n.endsWith('lupperarm');
      });
      leftForeArm = avatar.bones.find(b => {
        const n = boneKey(b);
        return n.endsWith('leftforearm') || n.endsWith('leftlowerarm') || n.endsWith('forearml') || n.endsWith('lowerarml') || n.endsWith('lforearm');
      });
      stage.dataset.vu3dArmBones = [rightUpperArm?.name || 'upper-arm-not-found', rightForeArm?.name || 'forearm-not-found', leftUpperArm?.name || 'left-upper-arm-not-found', leftForeArm?.name || 'left-forearm-not-found'].join('|');
      console.info('[VERSAL avatar] Right arm rig:', stage.dataset.vu3dArmBones, rightArmCandidates.map(b => b.name));
      // Lock a calm, forward-facing head baseline; suppress large turns from the idle clip.
      const calmHeadRotation = head?.rotation.clone();
      const calmNeckRotation = neck?.rotation.clone();
      const findFaceBone = patterns => avatar.bones.find(b => patterns.some(pattern => pattern.test(b.name)));
      jawBone = findFaceBone([/(?:^|[:_])jaw(?:$|[_:.])/i, /jawbone/i, /mandible/i]);
      leftEyeBone = findFaceBone([/(?:^|[:_])lefteye(?:$|[_:.])/i, /eyeleft/i, /eyeball_l/i]);
      rightEyeBone = findFaceBone([/(?:^|[:_])righteye(?:$|[_:.])/i, /eyeright/i, /eyeball_r/i]);
      const facialBoneNames = avatar.bones.filter(b => /jaw|eye|lid|eyelid|brow|mouth|lip/i.test(b.name)).map(b => b.name);
      stage.dataset.facialBones = facialBoneNames.length ? facialBoneNames.join(',') : 'not-detected';
      console.info('[VERSAL avatar] Facial bones:', facialBoneNames);

      const resize = () => {
        if (!renderer || !stage.isConnected) return;
        const width = Math.max(1, stage.clientWidth);
        const height = Math.max(1, stage.clientHeight);
        renderer.setSize(width, height, false);
        camera.aspect = width / height;
        camera.updateProjectionMatrix();
        frameCamera();
      };
      const frameCamera = () => {
        if (!avatar || !camera || !renderer) return;
        // Fit the complete character, not only the head/shoulders, on narrow iPhone screens.
        avatar.group.updateMatrixWorld(true);
        const bounds = new THREE.Box3().setFromObject(avatar.group);
        const sphere = bounds.getBoundingSphere(new THREE.Sphere());
        const center = sphere.center;
        const radius = Math.max(sphere.radius, 0.25);
        const verticalFov = camera.fov * Math.PI / 180;
        const horizontalFov = 2 * Math.atan(Math.tan(verticalFov / 2) * Math.max(camera.aspect, 0.35));
        const limitingFov = Math.max(0.2, Math.min(verticalFov, horizontalFov));
        const distance = (radius / Math.sin(limitingFov / 2)) * 0.66;
        cameraCenter = center.clone();
        cameraBaseDistance = distance;
        camera.position.set(center.x, center.y, center.z + distance * cameraZoom);
        camera.near = Math.max(0.01, distance / 180);
        camera.far = Math.max(40, distance * 10);
        camera.updateProjectionMatrix();
        camera.lookAt(center);
      };
      observer = new ResizeObserver(resize);
      observer.observe(stage);
      resize();

      let pointerX = 0, targetX = 0, pointerY = 0, targetY = 0;
      stage.addEventListener('pointermove', event => {
        if (event.pointerType === 'touch') return;
        const rect = stage.getBoundingClientRect();
        targetX = ((event.clientX - rect.left) / rect.width - 0.5) * 0.12;
        targetY = ((event.clientY - rect.top) / rect.height - 0.5) * 0.055;
      }, { passive: true });
      stage.addEventListener('pointerleave', () => { targetX = 0; targetY = 0; }, { passive: true });

      // Procedural idle motion remains visible even when the generated GLB has no embedded animation clips.
      // Voice-controlled camera distance: closer = zoom toward the avatar; farther = return to full-body view.
      let moveTargetZ = 0, handHip = true, handHipBlend = 0, walkBlend = 0;
      const baseAvatarZ = avatar.group.position.z;
      const baseRightArmRot = rightUpperArm?.rotation.clone();
      const baseRightForeArmRot = rightForeArm?.rotation.clone();
      const baseLeftArmRot = leftUpperArm?.rotation.clone();
      const baseLeftForeArmRot = leftForeArm?.rotation.clone();
      window.__versalAvatarMove = direction => {
        if (direction === 'closer') moveTargetZ = Math.min(0.72, moveTargetZ + 0.42);
        else if (direction === 'farther') moveTargetZ = Math.max(0, moveTargetZ - 0.42);
        else if (direction === 'reset') { moveTargetZ = 0; cameraTargetZoom = 1; }
        else if (direction === 'hand-hip') handHip = true;
        else if (direction === 'relax') handHip = false;
        return true;
      };
      stage.dataset.vu3dPose = 'hand-hip-transition';
      const baseAvatarY = avatar.group.position.y;
      const baseAvatarRotY = avatar.group.rotation.y;
      const baseAvatarRotZ = avatar.group.rotation.z;
      const baseSpineRotX = spine?.rotation.x || 0;
      const baseChestRotX = chest?.rotation.x || 0;
      const baseLeftShoulderRotZ = leftShoulder?.rotation.z || 0;
      const baseRightShoulderRotZ = rightShoulder?.rotation.z || 0;
      let nextBlink = 2.3 + Math.random() * 1.5;
      let blinkStart = -1;
      const clock = new THREE.Clock();
      const frameInterval = 1000 / (isTouchDevice ? 30 : 60);
      let lastFrameTime = 0;
      const animate = (now = 0) => {
        if (disposed || !stage.isConnected) {
          observer?.disconnect();
          avatar?.dispose();
          renderer?.dispose();
          return;
        }
        raf = requestAnimationFrame(animate);
        if (document.hidden || stage.closest('.versal-universe')?.hidden) { lastFrameTime = now; return; }
        if (now - lastFrameTime < frameInterval) return;
        lastFrameTime = now;
        const delta = Math.min(clock.getDelta(), 0.05);
        const t = clock.elapsedTime;
        customMixer?.update(delta);
        const moving = Math.abs(moveTargetZ - (avatar.group.position.z - baseAvatarZ)) > 0.012;
        const currentOffsetZ = avatar.group.position.z - baseAvatarZ;
        const nextOffsetZ = currentOffsetZ + (moveTargetZ - currentOffsetZ) * Math.min(1, delta * (moving ? 1.15 : 2.2));
        avatar.group.position.z = baseAvatarZ + nextOffsetZ;
        walkBlend += ((moving ? 1 : 0) - walkBlend) * Math.min(1, delta * 4.5);
        if (walkAction) {
          if (moving && !walkAction.isRunning()) {
            walkAction.reset().fadeIn(0.22).play();
            idleActions.forEach(action => action.fadeOut(0.22));
          } else if (!moving && walkAction.isRunning()) {
            walkAction.fadeOut(0.24);
            idleActions.forEach(action => action.reset().fadeIn(0.24).play());
          }
        }
        if (moving && !walkAction) {
          avatar.group.position.y += Math.abs(Math.sin(t * 9.5)) * 0.008;
        }
        // Signature pose: right hand rests on the hip; left arm stays relaxed at her side.
        handHipBlend += ((handHip ? 1 : 0) - handHipBlend) * Math.min(1, delta * 0.65);
        // Keep the left arm gently lowered at her side, mirrored from the right-arm shoulder direction.
        // Apply after the animation mixer so the pose remains stable on rigs with or without idle clips.
        if (leftUpperArm && baseLeftArmRot) {
          leftUpperArm.rotation.x = baseLeftArmRot.x + 0.06;
          leftUpperArm.rotation.y = baseLeftArmRot.y;
          leftUpperArm.rotation.z = baseLeftArmRot.z - 0.82;
        }
        if (leftForeArm && baseLeftForeArmRot) {
          leftForeArm.rotation.x = baseLeftForeArmRot.x + 0.10;
          leftForeArm.rotation.y = baseLeftForeArmRot.y - 0.08;
          leftForeArm.rotation.z = baseLeftForeArmRot.z - 0.12;
        }
        stage.dataset.vu3dLeftArmPose = leftUpperArm ? 'lowered' : 'bone-not-found';
        if (rightUpperArm && rightForeArm && baseRightArmRot && baseRightForeArmRot) {
          const blend = handHipBlend;
          rightUpperArm.rotation.x = baseRightArmRot.x - 0.12 * blend;
          rightUpperArm.rotation.y = baseRightArmRot.y;
          rightUpperArm.rotation.z = baseRightArmRot.z + 0.95 * blend;
          rightForeArm.rotation.x = baseRightForeArmRot.x + 0.12 * blend;
          rightForeArm.rotation.y = baseRightForeArmRot.y + 0.22 * blend;
          // Keep the forearm bend in the same rotational direction as the upper arm.
          // The previous opposite-sign offsets almost cancelled each other in the T-pose rig.
          rightForeArm.rotation.z = baseRightForeArmRot.z + 0.78 * blend;
          stage.dataset.vu3dPose = handHip ? (blend > 0.92 ? 'hand-hip' : 'hand-hip-transition') : (blend < 0.08 ? 'relaxed' : 'lowering');
        }
        // Keep her gaze naturally toward the viewer; only allow tiny breathing-like motion.
        if (head && calmHeadRotation) {
          head.rotation.x = calmHeadRotation.x + Math.sin(t * 0.22) * 0.003;
          head.rotation.y = calmHeadRotation.y + Math.sin(t * 0.34) * 0.12 + Math.sin(t * 0.16) * 0.018;
          head.rotation.z = calmHeadRotation.z + Math.sin(t * 0.16) * 0.002;
        }
        if (neck && calmNeckRotation) {
          neck.rotation.x = calmNeckRotation.x + Math.sin(t * 0.2) * 0.002;
          neck.rotation.y = calmNeckRotation.y + Math.sin(t * 0.34 - 0.22) * 0.045;
          neck.rotation.z = calmNeckRotation.z;
        }
        // Drive real facial rig bones only when the imported GLB actually contains them.
        // Mixamo body rigs commonly omit these bones, so never invent face motion on the head mesh.
        const faceSpeaking = stage.classList.contains('is-speaking');
        if (jawBone) jawBone.rotation.x += faceSpeaking ? 0.035 + Math.abs(Math.sin(t * 9.5)) * 0.085 : 0;
        if (leftEyeBone) {
          leftEyeBone.rotation.y += pointerX * 0.055;
          leftEyeBone.rotation.x += pointerY * 0.035;
        }
        if (rightEyeBone) {
          rightEyeBone.rotation.y += pointerX * 0.055;
          rightEyeBone.rotation.x += pointerY * 0.035;
        }
        // The calm head/neck baseline above includes gentle, slow side glances.
        // Do not add a second idle rotation after damping the imported animation.
        cameraZoom += (cameraTargetZoom - cameraZoom) * Math.min(1, delta * 2.4);
        if (camera && cameraCenter) {
          camera.position.z = cameraCenter.z + cameraBaseDistance * cameraZoom + nextOffsetZ * 0.42;
          const lookTarget = cameraCenter.clone();
          if (Math.abs(nextOffsetZ) > 0.04) lookTarget.y += 0.16;
          camera.lookAt(lookTarget);
        }
        // Avoid adding a second procedural sway on top of the imported rig animation.
        // Procedural idle motion is reserved for static/unrigged fallback models.
        if (!customMixer) {
          avatar.group.position.y = baseAvatarY + Math.sin(t * 1.65) * 0.006;
          avatar.group.rotation.y = baseAvatarRotY + Math.sin(t * 0.32) * 0.022;
          avatar.group.rotation.z = baseAvatarRotZ + Math.sin(t * 0.78) * 0.004;
        }
        pointerX += (targetX - pointerX) * 0.035;
        pointerY += (targetY - pointerY) * 0.035;
        // Do not overwrite bones driven by the imported skeletal idle clip.
        // Procedural head/torso motion is only used when the GLB has no animation tracks.
        if (!customMixer) {
          if (head) {
            head.rotation.y = Math.sin(t * 0.31) * 0.035 + pointerX;
            head.rotation.x = Math.sin(t * 0.43) * 0.012 + pointerY;
            head.rotation.z = Math.sin(t * 0.22) * 0.008;
          }
          if (neck) neck.rotation.y = Math.sin(t * 0.28) * 0.018 + pointerX * 0.22;
          if (spine) spine.rotation.x = baseSpineRotX + Math.sin(t * 1.65) * 0.0025;
          if (chest) chest.rotation.x = baseChestRotX + Math.sin(t * 1.65 + 0.35) * 0.0035;
          if (leftShoulder) leftShoulder.rotation.z = baseLeftShoulderRotZ + Math.sin(t * 0.82) * 0.002;
          if (rightShoulder) rightShoulder.rotation.z = baseRightShoulderRotZ - Math.sin(t * 0.82) * 0.002;
        }

        if (t >= nextBlink && blinkStart < 0) blinkStart = t;
        let blink = 0;
        if (blinkStart >= 0) {
          const p = (t - blinkStart) / 0.16;
          blink = p < 0.5 ? p * 2 : Math.max(0, (1 - p) * 2);
          if (p >= 1) {
            blinkStart = -1;
            nextBlink = t + 2.8 + Math.random() * 2.4;
          }
        }
        avatar.setExpression('eyeBlinkLeft', blink);
        avatar.setExpression('eyeBlinkRight', blink);

        const speaking = stage.classList.contains('is-speaking');
        const listening = stage.classList.contains('is-listening');
        avatar.setExpression('jawOpen', speaking ? 0.055 + Math.abs(Math.sin(t * 10.5)) * 0.24 : 0);
        avatar.setExpression('mouthSmile', speaking ? 0.09 : (listening ? 0.14 : 0.1));
        avatar.setExpression('browInnerUp', listening ? 0.12 : 0.035);
        renderer.render(scene, camera);
      };
      loadingNote.remove();
      stage.dataset.vu3dInit = 'ready';
      stage.removeAttribute('data-vu3d-error');
      stage.classList.add('vu-avatar-3d-ready');
      stage.dataset.vu3dWalking = walkAction ? 'ready' : (stage.dataset.vu3dWalking || 'procedural-fallback');
      stage.querySelector('.vu-avatar-inline-fallback')?.setAttribute('aria-hidden', 'true');
      animate();
    } catch (error) {
      loadingNote.remove();
      stage.dataset.vu3dInit = 'error';
      stage.classList.remove('vu-avatar-3d-ready');
      stage.setAttribute('data-vu3d-error', String(error?.message || error).slice(0,180));
      console.error('VERSAL 3D avatar initialization failed:', error);
      stage.querySelector('.vu-avatar-3d-canvas')?.remove();
      let panel = stage.querySelector('.vu-avatar-load-error');
      if (!panel) {
        panel = document.createElement('div');
        panel.className = 'vu-avatar-load-error';
        panel.setAttribute('role', 'alert');
        stage.append(panel);
      }
      const message = document.createElement('p');
      message.textContent = 'Не удалось загрузить 3D-аватар: ' + String(error?.message || error).slice(0, 220);
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.textContent = 'Повторить загрузку';
      retry.addEventListener('click', () => { panel.remove(); stage.dataset.vu3dInit = ''; start(); }, { once: true });
      panel.replaceChildren(message, retry);
    }
  };

  const cleanup = () => {
    disposed = true;
    if (raf) cancelAnimationFrame(raf);
    observer?.disconnect();
    if (window.__versalAvatarMove) delete window.__versalAvatarMove;
    avatar?.dispose();
    renderer?.dispose();
  };
  window.addEventListener('pagehide', event => { if (!event.persisted) cleanup(); }, { once: true });
  const panel = stage.closest('.versal-universe');
  if (panel && panel.hidden) {
    const openObserver = new MutationObserver(() => {
      if (!panel.hidden) { openObserver.disconnect(); start(); }
    });
    openObserver.observe(panel, { attributes: true, attributeFilter: ['hidden'] });
  } else {
    start();
  }
})();
