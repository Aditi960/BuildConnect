const canvas = document.querySelector('#material-house');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
let visible = false;
let disposeScene;
let loading = false;
let useStill = false;

async function syncScene() {
    if (!visible || reduced.matches || loading || disposeScene || useStill) return;
    loading = true;
    try {
        const THREE = await import('../vendor/three.module.min.js');
        if (visible && !reduced.matches) disposeScene = buildPavilion(THREE);
    } catch {
        canvas.hidden = true;
    } finally {
        loading = false;
    }
}

function buildPavilion(T) {
    const small = canvas.clientWidth < 550;
    const renderer = new T.WebGLRenderer({canvas, antialias:!small, alpha:true});
    const gl = renderer.getContext();
    const debug = gl.getExtension('WEBGL_debug_renderer_info');
    const software = debug && /swiftshader|llvmpipe|software rasterizer/i.test(
        gl.getParameter(debug.UNMASKED_RENDERER_WEBGL)
    );
    // Software WebGL competes with scrolling on the CPU even at half resolution.
    if (software) {
        useStill = true;
        renderer.dispose();
        return null;
    }
    const lightweight = small;
    const minimumRatio = .65;
    renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.15 : 1.5));
    renderer.shadowMap.enabled = !lightweight;
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.needsUpdate = true;
    renderer.shadowMap.type = T.PCFSoftShadowMap;
    renderer.toneMapping = T.ACESFilmicToneMapping;
    const scene = new T.Scene();
    const camera = new T.OrthographicCamera(-5,5,5,-5,.1,80);
    const house = new T.Group();
    scene.add(house);
    const cube = new T.BoxGeometry(1,1,1);
    const palette = {};
    // A shared grain map runs the length of the timber; no texture download is needed.
    const grainCanvas=document.createElement('canvas');
    grainCanvas.width=256; grainCanvas.height=96;
    const brush=grainCanvas.getContext('2d');
    brush.fillStyle='#fffaf1';
    brush.fillRect(0,0,256,96);
    for(let row=0;row<64;row++){
        const y=row*1.5;
        brush.strokeStyle=row%3 ? 'rgba(118,80,41,.12)' : 'rgba(104,70,35,.22)';
        brush.beginPath();brush.moveTo(0,y);
        brush.bezierCurveTo(70,y+Math.sin(row)*3,176,y+Math.cos(row)*5,256,y);
        brush.stroke();
    }
    const grain=new T.CanvasTexture(grainCanvas);
    grain.colorSpace=T.SRGBColorSpace;
    const wood=new Set(['#bc9067','#c49465','#cd9d6a','#ae865f']);

    function material(color, metalness=0) {
        if (!palette[color]) {
            const options = {color, map:wood.has(color) ? grain : null};
            palette[color] = lightweight
                ? new T.MeshLambertMaterial(options)
                : new T.MeshStandardMaterial({...options, roughness:metalness ? .36 : .8, metalness});
        }
        return palette[color];
    }
    function part(geometry, surface, x,y,z, sx,sy,sz, parent=house) {
        const mesh = new T.Mesh(geometry,surface);
        mesh.position.set(x,y,z);
        mesh.scale.set(sx,sy,sz);
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        parent.add(mesh);
        return mesh;
    }
    function box(color,x,y,z,w,h,d) {
        return part(cube,material(color),x,y,z,w,h,d);
    }
    scene.add(new T.HemisphereLight(0xfffbeb,0xc8d9cb,2.6));
    const sun = new T.DirectionalLight(0xfff1d2,3.3);
    sun.position.set(-4,9,6);
    sun.castShadow = true;
    sun.shadow.mapSize.setScalar(small ? 512 : 1024);
    Object.assign(sun.shadow.camera,{left:-7,right:7,top:7,bottom:-7});
    sun.shadow.bias = -.0005;
    scene.add(sun);
    box('#d5d6c7',0,0,0,6.5,.25,4.6);
    box('#eae4d1',0,.18,0,6.35,.14,4.45);
    box('#b1b9a7',0,.32,0,4.9,.18,3.1);
    const brickColors=['#ae5f43','#bd7054','#ad5840','#ca8568'];
    for(let row=0;row<8;row++) {
        for(let i=0;i<7;i++) {
            box(brickColors[(row*3+i)%4],-2.1+i*.56+(row%2)*.12,.54+row*.23,-1.18,.55,.22,.28);
        }
    }
    for(const x of [-2.25,0,2.25]) {
        for(const z of [-1.28,1.28]) {
            part(cube,material('#374a41',.38),x,1.5,z,.13,2.22,.13);
        }
    }
    // Sliding glazed panels with dark mullions and a timber screen along the side.
    const glass = new T.MeshPhysicalMaterial({color:0xa8c6b4,transparent:true,opacity:.46,roughness:.18,metalness:.12});
    for(let i=0;i<3;i++) {
        part(cube,glass,-1.86+i*.76,1.48,1.24,.72,2.08,.04);
        box('#42574a',-2.22+i*.76,1.48,1.25,.045,2.13,.06);
    }
    for(let i=0;i<15;i++) box('#bc9067',2.24,1.48,-1.16+i*.17,.12,2.08,.092);
    box('#384a40',0,2.64,0,5.25,.16,3.55);
    box('#c49465',0,2.79,0,5.12,.14,3.44);
    box('#e7e5d8',-.92,2.88,0,3.18,.09,3.32);
    for(let i=0;i<12;i++) box('#cd9d6a',.74+i*.15,2.92,0,.09,.11,3.3);
    for(let i=0;i<3;i++) box('#c6c4b5',.8,.25-i*.06,1.6+i*.16,1.42,.13,.32);
    const crown = new T.IcosahedronGeometry(1,1);
    for(const [x,z,h] of [[-2.68,-.72,1.95],[-2.72,.48,1.58],[2.69,-1.62,1.82]]) {
        box('#977759',x,h*.52,z,.12,h,.12);
        part(crown,material('#609367'),x,h,z,.5,.72,.52);
        part(crown,material('#85ac74'),x-.19,h+.27,z+.08,.37,.47,.4);
    }
    const pieces=[];
    function flying(mesh,dx,dy,dz) {
        pieces.push({mesh,target:mesh.position.clone(),offset:new T.Vector3(dx,dy,dz)});
    }
    for(let i=0;i<3;i++) flying(box(brickColors[i],-.95+i*.56,2.27,-1.18,.55,.22,.28),-.2+i*.15,1.1+i*.21,.5);
    flying(box('#d0d0c3',1.24,.48,-.83,.85,.28,.45),2.2,1.75,-.5);
    flying(box('#ae865f',.97,2.98,.2,1.7,.09,.24),1.3,.85,.3);
    const beam = new T.Group();
    house.add(beam);
    beam.position.set(-.6,2.5,1.28);
    for(const y of [-.12,.12]) part(cube,material('#567068',.5),0,y,0,1.45,.055,.24,beam);
    part(cube,material('#567068',.5),0,0,0,1.45,.24,.06,beam);
    flying(beam,-1.6,1.1,.9);
    const orbit = new T.Group();
    orbit.position.set(0,.31,0);
    house.add(orbit);
    for(let i=0;i<3;i++) {
        const arc = new T.Mesh(new T.TorusGeometry(3.67,.033,6,36,1.28),material('#429765'));
        arc.rotation.x=-Math.PI/2;
        const segment=new T.Group();
        segment.rotation.y=i*2*Math.PI/3;
        segment.add(arc);
        const tip=new T.Mesh(new T.ConeGeometry(.14,.33,5),material('#429765'));
        tip.position.set(3.67*Math.cos(1.28),0,-3.67*Math.sin(1.28));
        tip.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),new T.Vector3(-Math.sin(1.28),0,-Math.cos(1.28)));
        segment.add(tip);
        orbit.add(segment);
    }
    const leaves=[];
    for(let i=0;i<(small?3:7);i++) {
        const angle=i*2.4;
        const leaf=part(crown,material('#76ae62'),3.3*Math.cos(angle),1+i%3*.7,2.1*Math.sin(angle),.075,.035,.19);
        leaves.push(leaf);
    }
    // The pavilion is stationary. Draw repeated pieces together and cache its shadow.
    const moving = new Set([...leaves, ...pieces.map(piece => piece.mesh)]);
    for (const object of moving) object.traverse(child => { child.castShadow = false; });
    const batches = new Map();
    for (const mesh of house.children) {
        if (!mesh.isMesh || moving.has(mesh) || mesh.material.transparent) continue;
        const key = mesh.geometry.uuid + mesh.material.uuid;
        if (!batches.has(key)) batches.set(key, []);
        batches.get(key).push(mesh);
    }
    for (const meshes of batches.values()) {
        if (meshes.length < 2) continue;
        const first = meshes[0];
        const batch = new T.InstancedMesh(first.geometry, first.material, meshes.length);
        batch.castShadow = batch.receiveShadow = true;
        meshes.forEach((mesh, index) => {
            mesh.updateMatrix();
            batch.setMatrixAt(index, mesh.matrix);
            house.remove(mesh);
        });
        house.add(batch);
    }

    const shadow=new T.Mesh(new T.PlaneGeometry(40,40),new T.ShadowMaterial({opacity:.13}));
    shadow.rotation.x=-Math.PI/2;
    shadow.position.y=-.14;
    shadow.receiveShadow=true;
    shadow.visible = !lightweight;
    scene.add(shadow);
    const pointer={x:0,y:0};
    const events=new AbortController();
    canvas.addEventListener('webglcontextlost',event=>{
        event.preventDefault();
        canvas.classList.remove('ready');
        cancelAnimationFrame(id);
        id=0;
    },{signal:events.signal});
    canvas.addEventListener('webglcontextrestored',()=>resume(),{signal:events.signal});
    const frame=canvas.parentElement;
    frame.addEventListener('pointermove',e=>{
        const bounds=frame.getBoundingClientRect();
        pointer.x=(e.clientX-bounds.left)/bounds.width-.5;
        pointer.y=(e.clientY-bounds.top)/bounds.height-.5;
    },{signal:events.signal});
    frame.addEventListener('pointerleave',()=>{pointer.x=pointer.y=0;},{signal:events.signal});
    let frameHeight = 1;
    function resize(){
        const w=canvas.clientWidth,h=canvas.clientHeight;
        if(!w || !h) return;
        frameHeight = h;
        const size=Math.max(3.45,4.55*h/w);
        Object.assign(camera,{left:-size*w/h,right:size*w/h,top:size,bottom:-size});
        camera.updateProjectionMatrix();
        renderer.setSize(w,h,false);
    }
    const ro=new ResizeObserver(resize);
    ro.observe(frame);
    resize();
    let id=0;
    const cameraTarget = new T.Vector3();
    let previousFrame = 0;
    let slowFrames = 0;
    let overBudgetAtMinimum = 0;
    function render(time){
        id=0;
        if(!visible || document.hidden) return;
        // Reduce the drawing buffer if the device consistently misses its frame budget.
        const interval = time - previousFrame;
        previousFrame = time;
        slowFrames = interval > 28 && interval < 500 ? slowFrames + 1 : 0;
        if (slowFrames >= 8 && renderer.getPixelRatio() > minimumRatio) {
            renderer.setPixelRatio(Math.max(minimumRatio, renderer.getPixelRatio() * .8));
            slowFrames = 0;
        }
        if (renderer.getPixelRatio() <= minimumRatio && interval > 50 && interval < 1000) {
            overBudgetAtMinimum++;
        } else {
            overBudgetAtMinimum = Math.max(0, overBudgetAtMinimum - 2);
        }
        if (overBudgetAtMinimum >= 45) {
            useStill = true;
            disposeScene();
            disposeScene = null;
            return;
        }
        const t=time*.001;
        const spread=Math.max(0,1-window.scrollY/frameHeight);
        pieces.forEach(({mesh,target,offset},i)=>{
            mesh.position.copy(target).addScaledVector(offset,spread);
            mesh.position.y+=Math.sin(t+i)*.08*spread;
        });
        leaves.forEach((leaf,i)=>{leaf.rotation.y=t*.36+i;leaf.position.y=1+i%3*.7+Math.sin(t+i)*.1;});
        orbit.rotation.y=t*.065;
        cameraTarget.set(7.3+pointer.x*.65,6.1+pointer.y*.3,8.9);
        if (!camera.position.z) camera.position.copy(cameraTarget);
        camera.position.lerp(cameraTarget, 1 - Math.exp(-interval / 90));
        camera.lookAt(0,1.48,0);
        renderer.render(scene,camera);
        if (!canvas.classList.contains('ready')) canvas.classList.add('ready');
        id=requestAnimationFrame(render);
    }
    function resume(){if(!id) id=requestAnimationFrame(render);}
    document.addEventListener('visibilitychange',resume,{signal:events.signal});
    frame.addEventListener('scene-visible',resume,{signal:events.signal});
    resume();
    return ()=>{
        cancelAnimationFrame(id);
        events.abort();ro.disconnect();
        const resources=new Set();
        scene.traverse(obj=>{if(obj.isMesh){if(obj.isInstancedMesh) resources.add(obj);resources.add(obj.geometry);resources.add(obj.material);}});
        resources.forEach(resource=>resource.dispose());
        grain.dispose();sun.shadow.dispose();renderer.dispose();
        canvas.classList.remove('ready');
    };
}
if(canvas){
    const observer=new IntersectionObserver(entries=>{
        visible=entries[0].isIntersecting;
        if(visible){syncScene();canvas.parentElement.dispatchEvent(new Event('scene-visible'));}
    });
    observer.observe(canvas.parentElement);
    reduced.addEventListener('change',()=>{
        if(reduced.matches){disposeScene?.();disposeScene=null;}
        else syncScene();
    });
    window.addEventListener('pagehide',()=>{visible=false;disposeScene?.();disposeScene=null;observer.disconnect();});
    window.addEventListener('pageshow',()=>observer.observe(canvas.parentElement));
}
