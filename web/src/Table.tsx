import {useEffect,useRef,useState,type KeyboardEvent} from "react"
import * as T from "three"
import {OrbitControls} from "three/examples/jsm/controls/OrbitControls.js"
import type {Result} from "./Workcell"

type Point=[number,number]
const links=[[0,1,2,3,4],[0,5,6,7,8],[5,9,10,11,12],[9,13,14,15,16],[13,17,18,19,20],[17,0]]
const up=new T.Vector3(0,1,0)
const V=(x:number,y:number,z:number)=>new T.Vector3(x,y,z)

// This is a side projection. Z is a display lane and never a measured depth.
function makeScene(canvas:HTMLCanvasElement){
  const engine=new T.WebGLRenderer({canvas,antialias:true,alpha:false})
  engine.setPixelRatio(Math.min(1.6,devicePixelRatio))
  const scene=new T.Scene()
  scene.background=new T.Color(0x0c151c)
  scene.fog=new T.Fog(0x0c151c,1300,2500)
  const camera=new T.PerspectiveCamera(33,1,1,4000)
  const controls=new OrbitControls(camera,canvas)
  controls.enablePan=false
  controls.minDistance=450
  controls.maxDistance=1700
  controls.minPolarAngle=.18
  controls.maxPolarAngle=1.57
  const home=()=>{
    camera.position.set(430,390,990)
    controls.target.set(-12,-36,0)
    controls.update()
  }
  home()
  const draw=()=>engine.render(scene,camera)
  controls.addEventListener("change",draw)
  const fill=new T.HemisphereLight(0xe4f2ff,0x798999,1.65)
  const key=new T.DirectionalLight(0xfff0df,2.35)
  const rim=new T.DirectionalLight(0x7ac9ff,1.1)
  key.position.set(-200,440,260)
  rim.position.set(240,180,-300)
  scene.add(fill,key,rim)
  const material=(color:number,metalness=.12)=>new T.MeshStandardMaterial({color,metalness,roughness:.58})
  const steel=material(0x8397a6,.55),edge=material(0x536978,.45),dark=material(0x20303e)
  const cabinet=material(0x20695f),accent=material(0x5adbbe),black=material(0x0c151c)
  const brass=material(0xffb55d),red=material(0xe35b55)
  function mesh(g:T.BufferGeometry,m:T.Material,x:number,y:number,z:number){
    const object=new T.Mesh(g,m)
    object.position.set(x,y,z)
    scene.add(object)
    return object
  }
  const box=(x:number,y:number,z:number,w:number,h:number,d:number,m:T.Material)=>
    mesh(new T.BoxGeometry(w,h,d),m,x,y,z)
  function disk(x:number,y:number,z:number,r:number,d:number,m:T.Material){
    const object=mesh(new T.CylinderGeometry(r,r,d,48),m,x,y,z)
    object.rotation.x=Math.PI/2
    return object
  }
  const grid=new T.GridHelper(2200,44,0x365466,0x1b303d)
  grid.position.y=-250
  scene.add(grid)
  box(0,-249,0,480,1,260,black)
  for(const x of [-190,190])for(const z of [-103,103]){
    box(x,-179,z,24,123,24,edge)
    box(x,-241,z,40,15,40,black)
    box(x,-233,z,31,5,31,cabinet)
  }
  box(0,-204,-105,380,20,14,edge)
  box(0,-100,0,410,145,235,cabinet)
  box(0,-169,0,428,16,248,dark)
  box(0,-80,119,198,80,5,dark)
  for(let i=0;i<9;i++)box(-77+i*19,-80,123,7,54,3,black)
  box(-153,-88,126,64,74,24,edge)
  disk(-153,-77,145,16,18,brass)
  disk(-153,-77,157,12,12,red)
  const lamp=material(0x62edc3)
  box(-153,-109,140,31,7,4,lamp)
  disk(151,-90,127,42,18,dark)
  disk(151,-90,140,29,10,steel)
  disk(151,-90,149,11,12,edge)
  disk(172,-83,157,5,28,dark)
  box(0,-16,0,660,26,316,edge)
  box(0,-2,0,660,4,316,steel)
  for(const x of [-248,248])box(x,-1,0,1,4,316,dark)
  for(const z of [-111,98])box(0,0,z,655,2,7,dark)
  box(0,-14,161,667,25,10,dark)
  box(0,-9,167,650,9,2,steel)
  for(let x=-315;x<=315;x+=9)box(x,-9,169,1,x%45===0?9:4,1,dark)
  box(0,18,-69,660,36,15,edge)
  box(0,38,-69,660,4,19,accent)
  // Optical gate, roller and a fixed, non-rotating illustrative saw guard.
  box(-215,20,75,21,40,22,dark)
  const gate=box(-215,35,87,13,7,2,accent)
  box(-215,1,0,2,1,140,accent)
  box(-50,6,78,46,11,28,dark)
  disk(-50,19,78,17,18,edge)
  disk(-50,19,90,7,4,accent)
  box(162,1,0,150,3,42,dark)
  disk(162,-13,0,64,6,steel)
  for(let i=0;i<13;i++){
    const theta=i*Math.PI/12
    const tooth=box(162+Math.cos(theta)*63,-13+Math.sin(theta)*63,0,8,7,7,edge)
    tooth.rotation.z=theta+.35
  }
  box(214,35,-12,10,70,8,edge)
  box(162,72,0,126,9,32,brass)
  const visor=new T.MeshStandardMaterial({color:0xffbb62,transparent:true,opacity:.29,depthWrite:false})
  box(162,50,0,124,40,31,visor)
  const wood=material(0xc5894a)
  const board=new T.Group()
  scene.add(board)
  const slab=box(-230,21,0,460,42,101,wood)
  board.add(slab)
  const grain=material(0xa56a3e)
  for(let i=0;i<16;i++){
    const line=box(-70-(i*37)%310,42.35,-45+i*6,40+(i*13)%80,.5,1,grain)
    line.rotation.y=.018*Math.cos(i)
    board.add(line)
  }
  for(let i=0;i<4;i++)board.add(box(-230,7+i*9,50.6,448,.85,.5,grain))
  const tint=new T.MeshBasicMaterial({color:0xff685f,transparent:true,opacity:.09,depthWrite:false})
  const zone=box(0,0,0,1,1,1,tint)
  const outline=new T.LineSegments(new T.EdgesGeometry(zone.geometry),new T.LineBasicMaterial({color:0xff8379}))
  zone.add(outline)
  function skeleton(lane:number){
    const group=new T.Group()
    scene.add(group)
    const color=new T.MeshBasicMaterial({color:0x5cf1ce})
    const joints=Array.from({length:21},()=>new T.Mesh(new T.SphereGeometry(4.6,10,8),color))
    const bones=links.flatMap(chain=>chain.slice(1).map((b,i)=>({
      a:chain[i],b,shape:new T.Mesh(new T.CylinderGeometry(2.3,2.3,1,8),color)
    })))
    group.add(...joints,...bones.map(b=>b.shape))
    return (points:Point[]|undefined,look:"ok"|"warn"|"stale")=>{
      group.visible=!!points
      if(!points)return
      // A frozen capture keeps its last landmarks, greyed, so old data stays visible as old.
      color.color.setHex(look==="stale"?0x6f808d:look==="warn"?0xffbf60:0x5cf1ce)
      color.transparent=look==="stale"
      color.opacity=look==="stale"?.55:1
      points.forEach(([x,y],i)=>joints[i].position.set(x-320,355-y,lane))
      for(const {a,b,shape} of bones){
        const start=joints[a].position,end=joints[b].position
        const diff=end.clone().sub(start)
        shape.position.lerpVectors(start,end,.5)
        shape.scale.y=diff.length()
        shape.quaternion.setFromUnitVectors(up,diff.normalize())
      }
    }
  }
  const hands=[skeleton(48),skeleton(-42)]
  const size=new ResizeObserver(()=>{
    const w=canvas.clientWidth,h=canvas.clientHeight
    if(w&&h){engine.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();draw()}
  })
  size.observe(canvas)
  // Keyboard and button equivalents of drag and wheel. Distance limits match the controls.
  function orbit(angle:number){
    const offset=camera.position.clone().sub(controls.target).applyAxisAngle(up,angle)
    camera.position.copy(controls.target).add(offset)
    controls.update();draw()
  }
  function zoom(factor:number){
    const offset=camera.position.clone().sub(controls.target)
    offset.setLength(T.MathUtils.clamp(offset.length()*factor,controls.minDistance,controls.maxDistance))
    camera.position.copy(controls.target).add(offset)
    controls.update();draw()
  }
  return {
    home(){home();draw()},
    orbit,
    zoom,
    update(r:Result){
      const [x,y,w,h]=r.zone
      zone.position.set(x+w/2-320,355-y-h/2,0)
      zone.scale.set(w,h,120)
      const warning=r.vision==="ZONE ENTRY"||r.vision==="PROXIMITY WARNING"
      tint.opacity=warning ? .29 : .08
      tint.color.setHex(r.vision==="PROXIMITY WARNING"?0xffb844:0xff5348)
      gate.material=r.reference==="VALID"?accent:brass
      lamp.color.setHex(r.state==="RUNNING"?0x56f3ba:r.state==="READY"?0xffbc49:0xff6257)
      board.position.x=105+r.counts*.28-320
      const look=r.vision==="VISION STALE"?"stale":warning?"warn":"ok"
      hands.forEach((show,i)=>show(r.hands[i]?.points,look))
      draw()
    },
    dispose(){
      size.disconnect()
      controls.dispose()
      scene.traverse(obj=>{
        if(obj instanceof T.Mesh || obj instanceof T.LineSegments){
          obj.geometry.dispose()
          const materials=Array.isArray(obj.material)?obj.material:[obj.material]
          materials.forEach(m=>m.dispose())
        }
      })
      engine.dispose()
      // Release the context now instead of waiting for garbage collection.
      engine.forceContextLoss()
    }
  }
}

export default function Table({row,fallback}:{row:Result|null,fallback:()=>void}){
  const canvas=useRef<HTMLCanvasElement>(null)
  const model=useRef<ReturnType<typeof makeScene>|null>(null)
  const [failed,fail]=useState(false)
  useEffect(()=>{
    const surface=canvas.current!
    const lost=(e:Event)=>{e.preventDefault();fail(true)}
    surface.addEventListener("webglcontextlost",lost)
    try{model.current=makeScene(surface)}catch{fail(true)}
    return ()=>{
      surface.removeEventListener("webglcontextlost",lost)
      model.current?.dispose();model.current=null
    }
  },[])
  useEffect(()=>{if(row)model.current?.update(row)},[row])
  function key(e:KeyboardEvent){
    const m=model.current, actions:Record<string,()=>void>={
      ArrowLeft:()=>m?.orbit(-.16),ArrowRight:()=>m?.orbit(.16),
      ArrowUp:()=>m?.zoom(.88),ArrowDown:()=>m?.zoom(1.14),"+":()=>m?.zoom(.88),"-":()=>m?.zoom(1.14),
      Home:()=>m?.home(),"0":()=>m?.home()}
    if(actions[e.key]){e.preventDefault();actions[e.key]()}
  }
  if(failed)return <div className="empty table-fallback">
    <p>WebGL 2 is unavailable in this browser. The side view shows the same QNX replay.</p>
    <button className="secondary" onClick={fallback}>Open side view</button>
  </div>
  const stale=row?.vision==="VISION STALE"
  return <div className="table-model">
    <canvas ref={canvas} tabIndex={0} onKeyDown={key} role="img"
      aria-label="Virtual training table. Arrow keys orbit and zoom, Home resets the view"/>
    <small>3D · QNX REPLAY</small>
    <div className="table-tools">
      <button className="secondary" aria-label="Orbit left" onClick={()=>model.current?.orbit(-.16)}>◀</button>
      <button className="secondary" aria-label="Orbit right" onClick={()=>model.current?.orbit(.16)}>▶</button>
      <button className="secondary" aria-label="Zoom in" onClick={()=>model.current?.zoom(.88)}>+</button>
      <button className="secondary" aria-label="Zoom out" onClick={()=>model.current?.zoom(1.14)}>−</button>
      <button className="secondary" onClick={()=>model.current?.home()}>Reset view</button>
    </div>
    {row?<div className={"table-hud "+(row.state==="LOCKED"?"red":row.state==="RUNNING"?"mint":"amber")}>
      <b>{row.state}</b><span>{row.vision}</span>
      {row.first!=="NONE" && <span>First cause {row.first}</span>}
      {stale && <span>Frozen capture · last landmarks greyed</span>}
    </div>:<div className="table-hud amber"><b>NO DATA</b><span>Waiting for QNX fusion…</span></div>}
  </div>
}
