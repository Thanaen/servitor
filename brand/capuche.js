// La capuche en 3D, pour Baku (https://github.com/anomalyco/baku). `OUT` est le dossier des images.
//   ba --session capuche session.reset --width 480 --height 480
//   ba --session capuche script.run --path brand/capuche.js --params '{"out":"<dossier>"}'
// Puis brand/build.py trame ces images. Unités : le dessin 2D divisé par 72, centre du cercle à l'origine.
const OUT=params.out;
const mat=(n,c,r,e)=>{const m=D.materials.new(n);m.use_nodes=true;const b=m.node_tree.nodes.get('Principled BSDF');b.inputs.get('Base Color').default_value=[...c,1];b.inputs.get('Roughness').default_value=r;if(e){b.inputs.get('Emission Color').default_value=[...c,1];b.inputs.get('Emission Strength').default_value=e}return m};
const red=mat('red',[0.62,0.012,0.035],0.28),blk=mat('blk',[0.006,0.006,0.007],0.5),ring=mat('ring',[0.03,0.03,0.032],0.25),glow=mat('glow',[1,0.015,0.045],0.4,0.95),off=mat('off',[0.05,0.004,0.008],0.12);
// profile of the 2D drop: apex cap r10, straight flank, circle r72 (units /72), centre at origin
const pts=[];const R=1,y=v=>(140-v)/72;
const N=96;
// flank tangent: from (162,104) up to (108.6,13); circle centre (100,140) r72
for(let i=0;i<=60;i++){const a=-Math.PI/2+(i/60)*(Math.PI/2+Math.asin(36/72));pts.push([Math.cos(a)*R,Math.sin(a)*R])}
for(let i=1;i<=14;i++){const t=i/14;pts.push([(162+(108.6-162)*t-100)/72,y(104+(13-104)*t)])}
for(let i=1;i<=10;i++){const a=(30+60*i/10)*Math.PI/180;pts.push([Math.cos(a)*10/72,y(18)+Math.sin(a)*10/72])}
const V=[],F=[];const M=pts.length;
pts.forEach(([r,z])=>{for(let k=0;k<N;k++){const a=2*Math.PI*k/N;V.push([r*Math.cos(a),r*Math.sin(a),z])}});
for(let i=0;i<M-1;i++)for(let k=0;k<N;k++){const k2=(k+1)%N;F.push([i*N+k,i*N+k2,(i+1)*N+k2,(i+1)*N+k])}
const me=D.meshes.new('drop');me.from_pydata(V,[],F);me.update();
const root=D.objects.new('Root',null);C.scene.collection.objects.link(root);
const add=(n,m,ma)=>{const o=D.objects.new(n,m);C.scene.collection.objects.link(o);o.parent=root;m.materials.append(ma);return o};
const drop=add('Drop',me,red);me.materials.append(blk);
// face opening prism, extruded along -Y
const face=[];const q=(a,b,c,d,n)=>{for(let i=0;i<n;i++){const t=i/n,u=1-t;face.push([0,1].map(j=>u*u*u*a[j]+3*u*u*t*b[j]+3*u*t*t*c[j]+t*t*t*d[j]))}};
q([103,78],[128,98],[146,116],[146,146],16);q([146,146],[146,172],[126,190],[100,190],14);q([100,190],[74,190],[54,172],[54,146],14);q([54,146],[54,116],[72,98],[97,78],16);q([97,78],[99,76.4],[101,76.4],[103,78],4);
const fv=[],n=face.length;for(const d of [-2,-0.42])for(const p of face)fv.push([(p[0]-100)/72,d,y(p[1])]);
const ff=[[...Array(n).keys()].reverse(),[...Array(n).keys()].map(i=>i+n)];for(let i=0;i<n;i++){const j=(i+1)%n;ff.push([i,j,j+n,i+n])}
const cm=D.meshes.new('cut');cm.from_pydata(fv,[],ff);cm.update();const cut=add('Cut',cm,blk);cut.hide_render=true;cut.hide_viewport=false;cut.display_type='WIRE';
bpy.context.view_layer.objects.active=cut;cut.select_set(true);bpy.ops.object.mode_set({mode:'EDIT'});bpy.ops.mesh.select_all({action:'SELECT'});bpy.ops.mesh.normals_make_consistent({inside:false});bpy.ops.object.mode_set({mode:'OBJECT'});
const bo=drop.modifiers.new('b','BOOLEAN');bo.object=cut;bo.operation='DIFFERENCE';bo.solver='EXACT';bo.material_mode='TRANSFER';
const bv=drop.modifiers.new('bv','BEVEL');bv.width=0.035;bv.segments=4;bv.limit_method='ANGLE';bv.angle_limit=0.7;
for(const p of me.polygons)p.use_smooth=true;
const cyl=(nm,r,d,x,yy,z,ma)=>{bpy.ops.mesh.primitive_cylinder_add({vertices:64,radius:r,depth:d,location:[x,yy,z],rotation:[Math.PI/2,0,0]});const o=C.active_object;o.name=nm;o.parent=root;o.data.materials.append(ma);const b=o.modifiers.new('b','BEVEL');b.width=0.03;b.segments=4;for(const p of o.data.polygons)p.use_smooth=true;return o};
const ez=y(140);cyl('Barrel',0.30,0.42,0.26,-0.60,ez,ring);cyl('Lens',0.195,0.06,0.26,-0.82,ez,glow);
bpy.ops.mesh.primitive_cube_add({size:1,location:[-0.30,-0.62,ez]});const e=C.active_object;e.name='Slit';e.scale=[0.34,0.1,0.12];e.parent=root;e.data.materials.append(glow);
// lights, camera
const L=(n,loc,en,sz,col)=>{const l=D.lights.new(n,'AREA');l.energy=en;l.size=sz;l.color=col;const o=D.objects.new(n,l);o.location=loc;C.scene.collection.objects.link(o);o.rotation_euler=Vector([0,0,0.3]).sub(o.location).to_track_quat('-Z','Y').to_euler()};
L('key',[-3.5,-4,4.5],420,2.2,[1,0.95,0.9]);L('rim',[4,2.5,2.5],600,1.5,[1,0.75,0.75]);L('fill',[3,-5,-1],50,4,[1,0.8,0.8]);
const c=D.cameras.new('cam');c.lens=92;const co=D.objects.new('cam',c);co.location=[0,-9.2,0.75];C.scene.collection.objects.link(co);co.rotation_euler=Vector([0,0,0.36]).sub(co.location).to_track_quat('-Z','Y').to_euler();C.scene.camera=co;
const w=D.worlds.new('w');C.scene.world=w;w.use_nodes=true;const bg=w.node_tree.nodes.get('Background');if(bg){bg.inputs.get('Color').default_value=[0.01,0.01,0.012,1]}
C.scene.render.film_transparent=true;C.scene.view_settings.view_transform='Standard';C.scene.render.engine='CYCLES';C.scene.cycles.samples=64;


const lens=D.objects.get('Lens'),slit=D.objects.get('Slit');
const shot=async(name,rot,asleep)=>{root.rotation_euler=rot;for(const o of [lens,slit])o.data.materials[0]=asleep?off:glow;slit.scale=[0.34,0.1,asleep?0.05:0.12];C.view_layer.update();await ba.render.frame({path:OUT+'/'+name+'.png',attach:'none',device:'GPU'})};
await shot('repond',[0,0,0.42]);await shot('travaille',[0.30,0.10,-0.5]);await shot('demande',[-0.16,0,0]);await shot('tait',[0.34,-0.16,0.25],true);
// Grid followed by the cursor: 5 pitches (up to down) by 11 yaws (left to right).
for(let p=0;p<5;p++)for(let y=0;y<11;y++)await shot(`g${p}_${String(y).padStart(2,'0')}`,[-0.32+p*0.16,0,-1+y*0.2]);
