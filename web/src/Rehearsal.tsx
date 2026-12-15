import {useEffect,useRef,useState} from "react"
import {ArrowLeft, Box, Pause, Play, RotateCcw, SkipBack, SkipForward} from "lucide-react"
import {draw,type Lesson,type View} from "./lessonScene"
import "./rehearsal.css"

const scenes={
  control:["Steady pass","Both hands travel with the box. No new lock."],
  pause:["Pause & reach","The box stops. Only the right hand slides forward."],
  reverse:["Reverse & reach","The box moves back while the right hand continues forward."],
  entry:["Zone entry","Direct entry with prediction off. A separate trigger."]
}
type Key=keyof typeof scenes
const angles:Record<string,View>={Angled:{yaw:-18,tilt:48},Overhead:{yaw:0,tilt:90},Side:{yaw:0,tilt:16}}
function cues(key:Key,t:number){
  if(t<1200)return ["Set the starting pose","Rest on the far edge, fingers pointing right.","Rest near the mouse side, fingers pointing right.","Keep the side against the fixed mouse. Reset at 0.50 s, start at 1 s."]
  if(t>=5000)return ["Withdraw together","Draw back to the left.","Follow without touching the red area again.","Keep the box still. The lesson ends here. Replay to start over."]
  if(key==="reverse" && t>=3050)return ["Two opposite movements","Guide the box gently back to the left.","Keep sliding right independently. Stop short of red.","Move back 22 mm over 0.25 s. Keep the box flat on the desk."]
  if(t<3200)return ["Move as one","Guide the box steadily right.","Stay on the near half. Keep both hands visible.","Slide 60 mm to the right in 2 seconds. Do not lift or twist."]
  if(key==="control")return ["Pause together","Stay still.","Stay still. Notice there is no projected crossing.","Hold at 60 mm. A pause alone does not trigger a stop."]
  if(t<3700)return ["Hold for half a second","Keep the box still.","Wait before sliding forward.","Hold at 60 mm. Watch the feed settle."]
  return key==="entry"
    ? ["Cross the virtual boundary","Hold the box still.","Slide into the red overlay on an empty desk.","Do not move the box. Predictive stops are off in this example."]
    : ["Move only the right hand","Keep holding the box still.","Slide about 46 mm to the right, stopping short of red.","Hold at 60 mm. The white ray is a projection, not a measured crossing."]
}

function Player({lesson,source}:{lesson:Lesson,source:string}){
  const [key,scene]=useState<Key>("pause")
  const [t,time]=useState(0),[playing,play]=useState(false),[speed,rate]=useState(1)
  const [freeze,hold]=useState(true)
  const [view,move]=useState(angles.Angled)
  const canvas=useRef<HTMLCanvasElement>(null)
  const drag=useRef<{x:number;y:number;view:View}|null>(null)
  const rows=lesson.scenes[key],end=rows.at(-1)!.ms
  const stop=rows.find((r,i)=>!r.permit && rows[i-1]?.permit===1)
  const index=Math.floor(t/50),r=rows[index],next=rows[index+1]||r
  const stopped=!!stop&&t>=stop.ms
  const [title,left,right,piece]=cues(key,t)
  function jump(ms:number){play(false);time(Math.max(0,Math.min(ms,end)))}
  const stamp=(ms:number)=>(ms/1000).toFixed(2)+" s"
  useEffect(()=>{
    if(!playing)return
    let handle=0
    const origin=performance.now(),start=t
    const limit=freeze && stop && stop.ms>start?stop.ms:end
    function step(now:number){
      const at=Math.max(start,Math.min(limit,start+(now-origin)*speed))
      time(at)
      if(at>=limit)play(false)
      else handle=requestAnimationFrame(step)
    }
    handle=requestAnimationFrame(step)
    return ()=>cancelAnimationFrame(handle)
  },[playing,freeze,speed,stop,end,key])
  useEffect(()=>{
    const el=canvas.current!
    const paint=()=>draw(el,lesson,r,next,(t-r.ms)/50,view)
    paint()
    if(playing)return
    const resize=new ResizeObserver(paint)
    resize.observe(el)
    return ()=>resize.disconnect()
  },[lesson,r,next,view,t,playing])

  return <>
    <div className="lesson-options" role="group" aria-label="Choose a rehearsal">
      {(Object.keys(scenes) as Key[]).map((k,i)=>
        <button key={k} aria-pressed={k===key} onClick={()=>{jump(0);scene(k)}}>
          <span>0{i+1}</span>{scenes[k][0]}</button>)}
    </div>
    <div className="lesson-grid">
      <div className="lesson-view">
        <div className="lesson-toolbar">
          <b><Box/> {source}</b>
          <div>{Object.keys(angles).map(k=><button key={k} aria-pressed={view===angles[k]} onClick={()=>move(angles[k])}>{k}</button>)}</div>
        </div>
        <canvas ref={canvas} aria-label="3D exercise with two hands on a box moving across a stationary mouse. Drag to orbit."
          onPointerDown={e=>{drag.current={x:e.clientX,y:e.clientY,view};e.currentTarget.setPointerCapture(e.pointerId)}}
          onPointerMove={e=>{
            const d=drag.current
            if(d)move({yaw:Math.max(-52,Math.min(52,d.view.yaw+(e.clientX-d.x)*.35)),
              tilt:Math.max(13,Math.min(90,d.view.tilt+(e.clientY-d.y)*.32))})
          }}
          onLostPointerCapture={()=>drag.current=null}/>
        <div className="lesson-caption">
          <span><b className="mint">L</b> Left hand</span><span><b className="amber">R</b> Right hand</span>
          <span>White dash · projected path</span><span>Drag to orbit</span>
        </div>
        <div className="lesson-controls">
          <div className="lesson-buttons">
            <button className="lesson-play" onClick={()=>{if(t>=end)time(0);play(!playing)}}>
              {playing?<Pause/>:t>=end?<RotateCcw/>:<Play/>}{playing?"Pause":t>=end?"Replay":"Play"}</button>
            <button title="Back 50 ms" aria-label="Back 50 ms" onClick={()=>jump(r.ms-50)}><SkipBack/></button>
            <button title="Forward 50 ms" aria-label="Forward 50 ms" onClick={()=>jump(r.ms+50)}><SkipForward/></button>
            <b>{stamp(t)} <em>/ {stamp(end)}</em></b>
            <select value={speed} aria-label="Playback speed" onChange={e=>rate(+e.target.value)}>
              {[.25,.5,1].map(x=><option key={x} value={x}>{x}×</option>)}</select>
            <label><input type="checkbox" checked={freeze} onChange={()=>hold(!freeze)}/>Pause at lock</label>
          </div>
          <input type="range" min="0" max={end} step="50" value={r.ms} aria-label="Exercise time in milliseconds"
            onChange={e=>jump(+e.target.value)}/>
          <div className="lesson-beats">
            <button onClick={()=>jump(0)}>Setup</button><button onClick={()=>jump(1200)}>Advance</button>
            <button onClick={()=>jump(key==="reverse"?3050:3200)}>{key==="reverse"?"Reverse":"Hold"}</button>
            {stop&&<button className="red" onClick={()=>jump(stop.ms)}>Lock · {stamp(stop.ms)}</button>}
            <button onClick={()=>jump(5000)}>Withdraw</button>
          </div>
        </div>
      </div>
      <div className="lesson-side">
        <section>
          <small>REHEARSAL CUE</small><h2>{title}</h2>
          <div className="lesson-instruction"><b className="mint">Left</b><p>{left}</p></div>
          <div className="lesson-instruction"><b className="amber">Right</b><p>{right}</p></div>
          <div className="lesson-instruction"><b>Box</b><p>{piece}</p></div>
        </section>
        <section className={stopped?"lesson-lock":""}>
          <small>REPLAY ONLY · {key==="entry"?"DIRECT ENTRY":"PREDICTION ON"}</small>
          <h2 className={stopped?"red":r.permit?"mint":"amber"}>{stopped?stop.first.replaceAll("_"," "):r.b}</h2>
          <p>{stopped?(stop.distance>0?"Permit withdrawn with "+stop.distance+" px remaining. No observed entry.":"A finger reached the virtual boundary.") : scenes[key][1]}</p>
          <div className="lesson-values">
            <div>Policy A<b>{r.a}</b></div><div>Policy B<b>{r.b}</b></div>
            <div>Permit<b className={r.permit?"mint":"red"}>{r.permit}</b></div>
            <div>Travel<b>{(r.counts/4).toFixed(1)} mm</b></div><div>Feed<b>{r.speed==null?"—":Math.round(r.speed)+" mm/s"}</b></div>
            <div>Gap<b>{r.distance} px</b></div>
          </div>
          <p className="lesson-motion">{r.motion} · {r.vision}</p>
        </section>
      </div>
    </div>
    <details className="lesson-help"><summary>Recreate this on an empty desk</summary>
      <p>Use a light box, tape and two marks 60 mm apart. Face the optical window of a stationary USB mouse toward the side of the box. Verify counts through the whole pass. Calibrate with Mark start, Mark end and Confirm return in Workcell.</p>
      <p>Use a fixed overhead view as the supervising camera. Place the red rectangle to the right of the lower fingertips with room for the normal pass. Keep both hands clear of yellow at the start. Enable predictive stops while locked for the two reach exercises.</p>
      <p>These dimensions describe a synthetic view. Your lens and tracking change the projected distances. Use a steady pass as the negative control first. Never rehearse on powered machinery. This model has no blade or actuator.</p>
    </details>
  </>
}

export function Rehearsal({back}:{back:()=>void}){
  const [data,set]=useState<{lesson:Lesson;source:string}>(),[failed,fail]=useState(false)
  useEffect(()=>{
    const gate=new AbortController()
    async function load(){
      for(const [url,source] of [["/api/v1/rehearsal","QNX 8 replay"],["/lesson-host.json","Host replay"]]){
        if(gate.signal.aborted)return
        const request=new AbortController()
        const cancel=()=>request.abort()
        const timer=setTimeout(cancel,12000)
        gate.signal.addEventListener("abort",cancel)
        try{
          const res=await fetch(url,{signal:request.signal})
          if(!res.ok)continue
          const lesson=await res.json()
          if(!Object.keys(scenes).every(k=>lesson.scenes[k]?.length===137))continue
          set({lesson,source});return
        }catch{continue}finally{clearTimeout(timer);gate.signal.removeEventListener("abort",cancel)}
      }
      if(!gate.signal.aborted)fail(true)
    }
    void load()
    return ()=>gate.abort()
  },[])
  return <div className="lesson">
    <div className="lesson-title"><div><h1>3D rehearsal</h1>
      <p>Synthetic inputs · Replay only · The workcell and phone stay separate. Live supervision continues.</p></div>
      <button className="secondary" onClick={back}><ArrowLeft/>Workcell</button></div>
    {data?<Player {...data}/>:<p role="status">{failed?"Exercise unavailable. Refresh to retry.":"Loading four exercises from QNX…"}</p>}
  </div>
}
