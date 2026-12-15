import {Motion, type Feed} from "./Motion"
import {useEffect, useRef, useState, type ReactNode} from "react"
import {Camera, Check, Copy, MousePointer2, Radio, Smartphone, Square, Volume2, VolumeX} from "lucide-react"
import {Traces, Zone, tone, type Result} from "./Workcell"

type Source=Result & Feed & {input?: {device:number,x:number,y:number,reports:number,connected:boolean},
  stats:{tracked:number,near:number,entry:number,samples:number}}
type Live={acer?:Source,phone?:Source,mouse?:Source}
type Counters=Source["stats"] & {active:boolean,stale:number,forward:number,reverse:number,reports:number}
type Phase="off"|"pairing"|"live"|"error"

/** A pairing token is only served to pages of this loopback dashboard. Inputs stay advisory. */
async function pair(channel:string){
  const reply=await fetch("/api/v1/bench/pair/"+channel,{cache:"no-store"})
  if(!reply.ok)throw new Error("Pairing refused")
  return (await reply.json()).token as string
}

function connect(channel:string, token:string){
  const ws=new WebSocket("ws://"+location.host+"/api/v1/bench/input/"+channel)
  ws.onopen=()=>ws.send(token)
  return ws
}

const busy="The channel is busy or QNX refused it. Stop the other input and try again."

/** Browser camera → 320 × 240 RGBA frames → QNX fusion. Nothing is stored. */
function useCamera(){
  const [phase,setPhase]=useState<Phase>("off")
  const [note,setNote]=useState("")
  const [devices,list]=useState<MediaDeviceInfo[]>([])
  const halt=useRef(()=>{})
  useEffect(()=>()=>halt.current(),[])
  async function start(deviceId?:string){
    halt.current()
    let done=false, ready=false, stream:MediaStream|undefined, ws:WebSocket|undefined
    const video=document.createElement("video")
    video.muted=true;video.playsInline=true
    const stop=(message="")=>{
      if(done)return
      done=true
      stream?.getTracks().forEach(t=>t.stop())
      video.srcObject=null
      ws?.close()
      setPhase(message?"error":"off");setNote(message)
    }
    halt.current=()=>stop()
    setPhase("pairing");setNote("Allow camera access in the browser")
    try{
      stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{width:{ideal:640},height:{ideal:480},
        frameRate:{ideal:30},...(deviceId?{deviceId:{exact:deviceId}}:{facingMode:"user"})}})
      if(done){stream.getTracks().forEach(t=>t.stop());return}
      void navigator.mediaDevices.enumerateDevices().then(d=>list(d.filter(x=>x.kind==="videoinput"))).catch(()=>{})
      stream.getVideoTracks()[0].onended=()=>stop("Camera disconnected")
      video.srcObject=stream
      await video.play()
      setNote("Connecting to QNX…")
      const socket=ws=connect("acer",await pair("acer"))
      const canvas=document.createElement("canvas")
      canvas.width=320;canvas.height=240
      const ctx=canvas.getContext("2d",{willReadFrequently:true})!
      const packet=new Uint8Array(8+320*240*4), header=new DataView(packet.buffer)
      let id=0, first=-1, last=-1
      const next=()=>{
        if(done||socket.readyState!==1)return
        const send=(time:number)=>{
          if(done||socket.readyState!==1)return
          if(video.readyState<2||time<=last){next();return}
          if(first<0)first=time
          last=time;id++
          // Center-crop the same 4:3 window the model expects.
          const w=video.videoWidth,h=video.videoHeight,s=Math.min(w/320,h/240)
          ctx.drawImage(video,(w-320*s)/2,(h-240*s)/2,320*s,240*s,0,0,320,240)
          header.setUint32(0,id,true);header.setUint32(4,time-first,true)
          packet.set(ctx.getImageData(0,0,320,240).data,8)
          socket.send(packet)
        }
        if(typeof video.requestVideoFrameCallback==="function")
          video.requestVideoFrameCallback((_,m)=>send(Math.round(m.mediaTime*1000)))
        else requestAnimationFrame(()=>send(Math.round(video.currentTime*1000)))
      }
      socket.onmessage=e=>{
        if(done)return
        if(e.data==="READY"){ready=true;setPhase("live");setNote("")}
        next()
      }
      socket.onclose=()=>stop(ready?"QNX stream closed. Start again.":busy)
    }catch{
      stop("Camera unavailable. Check the browser permission or close other apps using the camera.")
    }
  }
  return {phase,note,devices,start,stop:()=>halt.current()}
}

/** Pointer Lock gives relative counts from the bench mouse. Esc releases it. */
function useMouse(){
  const [phase,setPhase]=useState<Phase>("off")
  const [note,setNote]=useState("")
  const halt=useRef(()=>{})
  useEffect(()=>()=>halt.current(),[])
  function start(pad:HTMLElement){
    halt.current()
    let done=false, ws:WebSocket|undefined, timer=0, sent=0, locked=false, unlocked=false
    const total={x:0,y:0,n:0}
    const move=(e:MouseEvent)=>{
      if(!(document.pointerLockElement===pad || unlocked) || (!e.movementX && !e.movementY))return
      total.x+=Math.round(e.movementX);total.y+=Math.round(e.movementY);total.n++
    }
    const released=()=>{
      if(document.pointerLockElement===pad)locked=true
      else if(locked)stop()
    }
    const escape=(e:KeyboardEvent)=>{if(e.key==="Escape")stop()}
    const guide=()=>unlocked?"Pointer lock is unavailable here, so motion counts only while the cursor is over this page. Press Esc to stop."
      :"Move the bench mouse. Press Esc to release."
    const stop=(message="")=>{
      if(done)return
      done=true
      clearTimeout(timer)
      document.removeEventListener("mousemove",move)
      document.removeEventListener("pointerlockchange",released)
      document.removeEventListener("keydown",escape)
      if(document.pointerLockElement===pad)document.exitPointerLock()
      ws?.close()
      setPhase(message?"error":"off");setNote(message)
    }
    halt.current=()=>stop()
    // Pointer lock must be requested inside the click. Prefer raw counts without acceleration.
    const lock=pad as HTMLElement & {requestPointerLock(o?:{unadjustedMovement?:boolean}):Promise<void>|void}
    Promise.resolve().then(()=>lock.requestPointerLock({unadjustedMovement:true}))
      .catch(()=>lock.requestPointerLock()).catch(()=>{
        // Some embedded or automated windows refuse the lock. Keep counting over the page instead.
        unlocked=true
        if(!done)setNote(guide())
      })
    document.addEventListener("mousemove",move)
    document.addEventListener("pointerlockchange",released)
    document.addEventListener("keydown",escape)
    setPhase("pairing");setNote("Connecting to QNX…")
    pair("mouse").then(token=>{
      if(done)return
      const socket=ws=connect("mouse",token)
      const send=()=>{
        if(done||socket.readyState!==1)return
        sent=performance.now()
        socket.send(JSON.stringify({device:0,x:total.x,y:total.y,reports:total.n,connected:true}))
      }
      socket.onmessage=e=>{
        if(done)return
        if(e.data==="READY"){setPhase("live");setNote(guide())}
        // One observation in flight. Pace at about 20 per second.
        timer=window.setTimeout(send,Math.max(0,50-(performance.now()-sent)))
      }
      socket.onclose=()=>stop(done?"":busy)
    }).catch(()=>stop("Pairing refused. Reload the page from 127.0.0.1."))
  }
  return {phase,note,start,stop:()=>halt.current()}
}

function Copyable({text}:{text:string}){
  const [copied,mark]=useState(false)
  return <div className="command"><code>{text}</code>
    <button className="link" aria-label={"Copy "+text} onClick={()=>void navigator.clipboard?.writeText(text)
      .then(()=>{mark(true);window.setTimeout(()=>mark(false),1500)})}>{copied?<Check/>:<Copy/>}</button></div>
}

function Status({phase,live}:{phase:Phase,live:boolean}){
  const [label,tint]=live?["Live","mint"]:phase==="pairing"?["Connecting","amber"]:phase==="error"?["Stopped","red"]:["Off","muted"]
  return <span className={"chip "+tint}><i className="dot"/>{label}</span>
}

function Feed({title,icon,row,phase="off",idle,actions,note}:{title:string,icon:ReactNode,row?:Source,phase?:Phase,
    idle:ReactNode,actions?:ReactNode,note?:string}){
  const near=row?.vision==="PROXIMITY WARNING", entered=row?.vision==="ZONE ENTRY"
  return <section className={"panel preview sensor"+(entered?" entered":near?" near":"")}>
    <div className="heading"><h2>{icon}{title}</h2><Status phase={phase} live={!!row}/></div>
    <div className="view">
      {row?.image?<><img src={"data:image/jpeg;base64,"+row.image} alt={title+" live video"}/>
        <svg viewBox="0 0 640 480"><Zone box={row.zone} entry={entered}/><Traces hands={row.hands}/></svg>
        <small>QNX · {row.hands.length} HANDS · #{row.capture}</small></>:<div className="idle">{idle}</div>}
    </div>
    {actions && <div className="bench-actions">{actions}</div>}
    {note && <p className={phase==="error"?"red":"hint"} role="status">{note}</p>}
    <div className="reading"><strong className={entered?"red":near?"amber":row?"mint":"muted"}>{row?.vision??"NO INPUT"}</strong>
      <span>{row?.distance!=null?row.distance+" px":"—"}</span></div>
    <div className="hand-alert" role="alert">{(near||entered)?"Move your hand away from the red zone":""}</div>
    {row && <p className="hint">{row.stats.tracked} tracked frames · {row.stats.near} near · {row.stats.entry} in zone</p>}
  </section>
}

function MousePanel({mouse,live,configure=false}:{configure?:boolean,mouse:ReturnType<typeof useMouse>,live:Live}){
  const pad=useRef<HTMLDivElement>(null)
  const input=live.mouse?.input
  return (
    <section className={"panel mouse-panel"+(mouse.phase==="live"?" capturing":"")}>
      <div className="heading"><h2><MousePointer2/>Workpiece mouse</h2><Status phase={mouse.phase} live={!!input?.connected}/></div>
      <div className="mouse-layout">
        <div ref={pad} className="capture-pad" tabIndex={-1}>
          {mouse.phase==="live"?<><b>Capturing</b><span>Move the mouse. Press <kbd>Esc</kbd> to release.</span></>
            :mouse.phase==="pairing"?<><b>Connecting to QNX…</b><span>Press <kbd>Esc</kbd> to cancel.</span></>
            :<><b>Relative motion</b><span>Browser capture is advisory. Calibrate a fixed USB sensor below.</span></>}
        </div>
        <div className="mouse-side">
          <button className={mouse.phase==="off"||mouse.phase==="error"?"primary":"secondary"} onClick={()=>{
            if(mouse.phase==="off"||mouse.phase==="error")mouse.start(pad.current!);else mouse.stop()
          }}><MousePointer2/>{mouse.phase==="off"||mouse.phase==="error"?"Capture mouse":"Release mouse"}</button>
          {mouse.note && <p className={mouse.phase==="error"?"red":"hint"} role="status">{mouse.note}</p>}
          <details className="advanced"><summary>Read one specific USB mouse</summary>
            <p className="hint">The browser cannot tell mice apart. On Windows, from the repository folder, the Raw Input agent locks to the first mouse that moves.</p>
            <Copyable text="python tools/windows/bench.py mouse --seconds 300"/></details>
        </div>
      </div>
      <Motion row={live.mouse} configure={configure}/>
      <div className="board-stats">{[
        ["QNX direction",live.mouse?.motion],["X counts",input?.x],["Y counts",input?.y],["Motion reports",input?.reports],
        ["Photoelectric origin","Not connected"]].map(([title,value])=><div key={title}><small>{title}</small><b>{value??"—"}</b></div>)}</div>
    </section>
  )
}

export function SupervisedMouse(){
  const mouse=useMouse()
  const [live,update]=useState<Live>({})
  useEffect(()=>{
    let closed=false, ws:WebSocket, retry:number, expiry:number
    function connectView(){
      ws=new WebSocket("ws://"+location.host+"/api/v1/bench/view")
      ws.onmessage=e=>{
        if(closed)return
        update(JSON.parse(e.data))
        clearTimeout(expiry)
        expiry=window.setTimeout(()=>update({}),550)
      }
      ws.onclose=()=>{if(!closed){update({});retry=window.setTimeout(connectView,1800)}}
    }
    connectView()
    return ()=>{closed=true;clearTimeout(retry);clearTimeout(expiry);ws.close()}
  },[])
  return <MousePanel mouse={mouse} live={live} configure/>
}

export function Bench(){
  const [live,update]=useState<Live>({})
  const [summary,save]=useState<Record<string,Counters>>({})
  const camera=useCamera(), mouse=useMouse()
  const [device,choose]=useState("")
  useEffect(()=>{
    let cancelled=false
    const sample=()=>void fetch("/api/v1/bench/status",{cache:"no-store"})
      .then(r=>r.json()).then(s=>{if(!cancelled)save(s)}).catch(()=>{})
    sample()
    const timer=window.setInterval(sample,2500)
    return ()=>{cancelled=true;clearInterval(timer)}
  },[])
  const [enabled,sound]=useState(false)
  const audio=useRef<AudioContext|null>(null)
  const connection=useRef<WebSocket|null>(null)
  const last=useRef({at:-Infinity,entry:false})
  useEffect(()=>{
    let done=false,retry:number,timer:number
    function open(){
      const ws=connection.current=new WebSocket("ws://"+location.host+"/api/v1/bench/view")
      ws.onmessage=e=>{
        if(done)return
        update(JSON.parse(e.data))
        clearTimeout(timer)
        timer=window.setTimeout(()=>update({}),550)
      }
      ws.onclose=()=>{if(!done){update({});retry=window.setTimeout(open,3000)}}
    }
    open()
    return ()=>{done=true;clearTimeout(retry);clearTimeout(timer);connection.current?.close();void audio.current?.close()}
  },[])
  useEffect(()=>{
    const labels=[live.acer?.vision,live.phone?.vision],entry=labels.includes("ZONE ENTRY")
    if(!enabled || audio.current?.state!=="running" || (!entry&&!labels.includes("PROXIMITY WARNING")))return
    const at=performance.now()
    if(at-last.current.at>=1500 || (entry&&!last.current.entry)){
      tone(audio.current,entry);last.current={at,entry}
    }
  },[live,enabled])
  const port=location.port||"80"
  const stopAll=()=>{
    camera.stop();mouse.stop()
    if(connection.current?.readyState===1)connection.current.send("STOP")
  }
  return <>
    <section className="panel bench-control">
      <div className="heading"><h2><Radio/>Sensor bench</h2><span className="tag">Advisory only</span></div>
      <p className="explain">Connect real inputs to the same QNX fusion process as the simulation. Camera frames stay in memory and only numbers reach QNX. Nothing here can grant a permit or drive an output.</p>
      <div className="bench-actions">
        <button className="secondary" onClick={async()=>{
          if(enabled){sound(false);return}
          const ctx=audio.current??=new AudioContext()
          await ctx.resume();sound(ctx.state==="running")
        }}>{enabled?<VolumeX/>:<Volume2/>}{enabled?"Mute alerts":"Enable alert sound"}</button>
        <button className="secondary" onClick={stopAll}><Square/>Stop all inputs</button>
      </div>
    </section>

    <MousePanel mouse={mouse} live={live}/>

    <div className="bench-grid">
      <Feed title="Laptop camera" icon={<Camera/>} row={live.acer} phase={camera.phase} note={camera.note}
        idle={camera.phase==="pairing"?<span>{camera.note||"Starting…"}</span>:
          <><span>Use the camera built into this computer.</span><em>Point it at the side of the table, then press Start camera.</em></>}
        actions={<>
          {camera.phase==="live"||camera.phase==="pairing"
            ?<button className="secondary" onClick={camera.stop}><Square/>Stop camera</button>
            :<button className="primary" onClick={()=>void camera.start(device||undefined)}><Camera/>Start camera</button>}
          {camera.devices.length>1 && <select aria-label="Camera device" value={device} onChange={e=>{
            choose(e.target.value);if(camera.phase==="live")void camera.start(e.target.value||undefined)}}>
            <option value="">Default camera</option>
            {camera.devices.map((d,i)=><option key={d.deviceId} value={d.deviceId}>{d.label||"Camera "+(i+1)}</option>)}
          </select>}
        </>}/>
      <Feed title="Android phone · USB" icon={<Smartphone/>} row={live.phone}
        idle={<ol className="steps">
          <li>Connect the phone by USB with USB debugging on, and allow this computer.</li>
          <li>In Windows PowerShell, forward the phone's local port:<Copyable text={"adb reverse tcp:8139 tcp:"+port}/></li>
          <li>On the phone, open Chrome at <b>127.0.0.1:8139/usb.html</b> and tap <b>Start camera</b>.</li>
          <li>When done, remove the forward:<Copyable text="adb reverse --remove tcp:8139"/></li>
        </ol>}/>
    </div>
    <p className="hint">Both camera projections are independent and have no depth calibration. No detection does not mean clear. Mouse counts are relative until a photoelectric edge sets the origin.</p>
    {Object.keys(summary).length>0 && <section className="panel board">
      <div className="heading"><h2>Last sensor runs</h2><small>QNX · Counters only</small></div>
      {Object.entries(summary).map(([source,c])=><div key={source} className="board-stats">
        <div><small>{c.active?"Receiving":"Last run"}</small><b>{{mouse:"Mouse",acer:"Laptop",phone:"Android"}[source]}</b></div>
        {(source==="mouse"?[["Reports",c.reports],["Forward",c.forward],["Reverse",c.reverse]]:
          [["Frames",c.samples],["Tracked",c.tracked],["Near",c.near],["Inside",c.entry],["Stale",c.stale]])
          .map(([key,value])=><div key={key}><small>{key}</small><b>{value}</b></div>)}
      </div>)}
      <p className="hint">Near and Inside count frames, not distinct crossings. Totals reset when each input reconnects or the server restarts.</p>
    </section>}
  </>
}
