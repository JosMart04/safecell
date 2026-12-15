import {lazy, Suspense, useEffect, useRef, useState} from "react"
import {IncidentMedia} from "./IncidentMedia"
import {responseKey} from "./responseEffects"
import {ZoneEditor, NumericZone, readZone, zoneKey} from "./ZoneEditor"
import type {Frame} from "./data"
import {Supervision} from "./Supervision"
const Table=lazy(()=>import("./Table"))
import {Camera, CameraOff, Focus, MoveHorizontal, ScanLine, SlidersHorizontal, Smartphone, Video, Volume2, VolumeX} from "lucide-react"

type Joint = [number, number]
type Hand = {points:Joint[], confidence?:number}
export type Prediction = {trend:string, reason:string, track:number, gap_ms:number,
  eta_ms:number|null, ray:[number,number,number,number]|null}
export type Result = {
  context?:{activity:string,views:string,dwell_ms:number,view_gap_ms:number,mouse_gap_ms:number,peer:number}|null
  band?:number, pattern?:string, predictive?:number
  prediction?:Prediction
  workpiece?:{direction:string,x:number,y:number,seq:number,receive_gap_ms:number}|null
  seq:number, session:number, step:number, length:number, origin:string, state:string, first:string,
  fault:string, action:string, image?:string, capture:number, hands:Hand[], zone:number[], vision:string,
  distance:number|null, reference:string, counts:number, position_um:number|null, motion:string,
  reverse:boolean, photo:number, skipped:number, processor:string, quality:string
}
const baseZone=[430,204,105,156]
const edges=[[0,1,2,3,4],[0,5,6,7,8],[5,9,10,11,12],[9,13,14,15,16],[13,17,18,19,20],[17,0]]
const address="ws://"+location.host+"/api/v1/workcell/"
const tint=(value?:string)=> value==="ZONE ENTRY" || value==="LOCKED" ? "red":
  value==="HAND TRACKED" || value==="RUNNING" ? "mint":"amber"

export function Traces({hands}:{hands:Hand[]}) {
  return <>{hands.map((hand,index)=><g key={index} fill="none" stroke={index?"#a4c3ff":"#61f4cb"}>
    {edges.map(ids=><polyline key={ids.join()} strokeWidth="3.5" strokeLinejoin="round"
      points={ids.map(id=>hand.points[id].join(",")).join(" ")}/>)}
    {hand.points.map(([x,y],i)=><circle key={i} cx={x} cy={y} r={i%4===0?5:3.3} fill="#112e30" strokeWidth="2.2"/>)}
  </g>)}</>
}

export function Projection({prediction}:{prediction?:Prediction}){
  if(!prediction?.ray)return null
  const [x,y,ex,ey]=prediction.ray
  return <g fill="none" stroke="#ffcf70" strokeWidth="4">
    <line x1={x} y1={y} x2={ex} y2={ey} strokeDasharray="7 6"/>
    <circle cx={ex} cy={ey} r="9"/>
  </g>
}

function Outlook({row}:{row:Result|null}){
  const p=row?.prediction
  const text=!p?"Waiting for frames":p.reason==="OBSERVED_ENTRY"?"Entry observed":
    p.trend==="UNCERTAIN"?"Uncertain":p.trend
  return <><div className="outlook">
    <div><small>QNX trajectory · Experimental</small>
      <b className={p?.eta_ms!=null?"amber":""}>{text}{p?.eta_ms!=null?" · "+p.eta_ms+" ms":""}</b></div>
    <span>{p?.track?"Track "+p.track:"Advisory"}<br/>{p && p.gap_ms>=0?p.gap_ms+" ms gap":"—"}</span>
  </div>
  {row?.workpiece && <p className="hint">Mouse · {row.workpiece.direction} · X {row.workpiece.x} / Y {row.workpiece.y} · {row.predictive?"Predictive demo":"Advisory"}</p>}</>
}

export function Zone({box,entry}:{box:number[],entry:boolean}) {
  const [x,y,w,h]=box
  return <g stroke="#ff887c">
    <rect x={x} y={y} width={w} height={h} rx="2" strokeDasharray="8 4" strokeWidth="2"
      fill="#ff6b5f" fillOpacity={entry ? .34 : .12}/>
    <path d={`M${x+13},${y}h-13v13 M${x+w-13},${y}h13v13 M${x},${y+h-13}v13h13 M${x+w-13},${y+h}h13v-13`} strokeWidth="4" fill="none"/>
  </g>
}

export function tone(ctx:AudioContext, entry:boolean) {
  const start=ctx.currentTime
  for(const dt of entry?[0,.16]:[0]){
    const beep=ctx.createOscillator(), level=ctx.createGain()
    beep.frequency.value=entry?880:590
    level.gain.setValueAtTime(.001,start+dt)
    level.gain.exponentialRampToValueAtTime(.09,start+dt+.012)
    level.gain.exponentialRampToValueAtTime(.001,start+dt+.135)
    beep.connect(level).connect(ctx.destination)
    beep.start(start+dt);beep.stop(start+dt+.14)
  }
}

/** Hidden tabs release their observation streams and inference load. Live camera use is exempt. */
export function useVisible() {
  const [visible,setVisible]=useState(!document.hidden)
  useEffect(()=>{
    const update=()=>setVisible(!document.hidden)
    document.addEventListener("visibilitychange",update)
    return ()=>document.removeEventListener("visibilitychange",update)
  },[])
  return visible
}

function PhoneView({primary}:{primary:Frame["primary_camera"]}) {
  const [row,show]=useState<Result|null>(null)
  const visible=useVisible()
  useEffect(()=>{
    if(!visible){show(null);return}
    let closed=false, ws:WebSocket, retry:number, expiry:number
    function open(){
      ws=new WebSocket("ws://"+location.host+"/api/v1/supervised/phone-view")
      ws.onopen=()=>{if(!closed)ws.send("NEXT")}
      ws.onmessage=e=>{
        if(closed)return
        const data=JSON.parse(e.data)
        if(!data.online)show(null)
        else if(data.frame){
          show(data.frame)
          clearTimeout(expiry)
          expiry=window.setTimeout(()=>show(null),400)
        }
        if(ws.readyState===1)ws.send("NEXT")
      }
      ws.onclose=()=>{if(!closed){show(null);retry=window.setTimeout(open,1800)}}
    }
    open()
    return ()=>{closed=true;clearTimeout(retry);clearTimeout(expiry);ws.close()}
  },[visible])
  const entry=row?.vision==="ZONE ENTRY"
  const near=row?.vision==="PROXIMITY WARNING"
  return <section className={"panel phone-view"+(row?" receiving":"")+(entry?" entered":near?" near":"")}>
    <div className="heading"><h2><Smartphone/>USB phone</h2>
      <span className={"origin "+(row?"mint":"")}><i className="dot"/>
        {!row?"Waiting":primary==="phone"?"Supervised":"Advisory"}</span></div>
    {row?<><div className="view">
      <img src={"data:image/jpeg;base64,"+row.image} alt="USB phone camera preview"/>
      <svg viewBox="0 0 640 480" aria-label="Phone zone and hand landmarks">
        <rect x={row.zone[0]-(row.band??55)} y={row.zone[1]-(row.band??55)} width={row.zone[2]+2*(row.band??55)} height={row.zone[3]+2*(row.band??55)}
          rx={row.band??55} stroke="#ffcd66" strokeWidth="2" strokeDasharray="6 6" fill="#ffbd60" fillOpacity=".035"/>
        <Zone box={row.zone} entry={entry}/><Traces hands={row.hands}/><Projection prediction={row.prediction}/>
      </svg>
      <small>USB · {row.hands.length} {row.hands.length===1?"HAND":"HANDS"}</small>
    </div>
    <div className="reading"><strong className={tint(row.vision)}>{row.vision}</strong>
      <span>{row.distance==null?"—":row.distance+" px"}</span></div>
    <Outlook row={row}/>
    <p className="hint">{primary==="phone"?"Use Reset and Start on the phone.":"This view is advisory only."}</p></>:
      <div className="phone-help">
        <p>Open <b>127.0.0.1:8139</b> on the phone and tap <b>Enable camera</b>. Keep Chrome visible.</p>
        <details><summary>USB setup</summary><code>adb -d reverse tcp:8139 tcp:{location.port}</code>
          <p>Run in Windows with the phone connected. Start the camera you want to supervise first.</p></details>
      </div>}
  </section>
}

export function Preview({expanded,guard}:{expanded:boolean,guard?:Frame}) {
  const guarded=!!guard
  const phone=guarded && location.port==="8139"
  const viewOnly=useRef(false)
  const [attempt,reattach]=useState(0)
  const [observer,observe]=useState(false)
  const [owner,setOwner]=useState("")
  const visible=useVisible()
  const video=useRef<HTMLVideoElement>(null)
  const [source,change]=useState<"camera"|"clip">("clip")
  const [example,playExample]=useState(false)
  const [data,set]=useState<Result|null>(null)
  const [stream,assign]=useState<MediaStream|null>(null)
  const [message,note]=useState("")
  const [pending,busy]=useState(false)
  const [zone,move]=useState(baseZone)
  const [band,setBand]=useState(55)
  const [predictive,prevent]=useState(false)
  const [draft,adjust]=useState([...baseZone,55])
  const [undo,save]=useState<number[][]>([])
  const [draw,setDraw]=useState(false)
  const remember=(a:number[])=>save(old=>[...old.slice(-19),a])
  function apply(){
    move(draft.slice(0,4));setBand(draft[4]);edit(false)
    if(stream)try{localStorage.setItem(zoneKey(stream),JSON.stringify(draft))}
    catch{note("Zone applied for this session only.")}
  }
  const [devices,list]=useState<MediaDeviceInfo[]>([])
  const response=responseKey(guard)
  const [sound,enableSound]=useState(false)
  const audio=useRef<AudioContext|null>(null)
  const [latency,measure]=useState(0)
  const [alert,announce]=useState("")
  const lastTone=useRef({at:-Infinity,entry:false})
  function soundOn(){
    try {
      const ctx=audio.current??=new AudioContext()
      void ctx.resume().then(()=>enableSound(ctx.state==="running")).catch(()=>enableSound(false))
    } catch {enableSound(false)}
  }
  useEffect(()=>()=>{void audio.current?.close()},[])
  useEffect(()=>{
    if(!stream){announce("");return}
    const entry=data?.vision==="ZONE ENTRY"
    if(!entry && data?.vision!=="PROXIMITY WARNING") {
      const id=window.setTimeout(()=>announce(""),700)
      return ()=>clearTimeout(id)
    }
    announce(entry?"Zone entry":"Hand near zone")
  },[stream,data?.vision])
  useEffect(()=>{
    if(response || !stream || !sound || !data || audio.current?.state!=="running")return
    const entry=data.vision==="ZONE ENTRY"
    if(!entry && data.vision!=="PROXIMITY WARNING" && (!data.pattern || data.pattern==="NONE"))return
    const at=performance.now()
    if(at-lastTone.current.at >= (entry?1200:2000) || (entry && !lastTone.current.entry)){
      tone(audio.current,entry)
      lastTone.current={at,entry}
    }
  },[stream,data,sound,response])
  const [tuning,edit]=useState(false)
  useEffect(()=>{
    if(!stream)return
    const rotate=()=>{
      stream.getTracks().forEach(t=>t.stop());assign(null);edit(false);change("clip")
      note("Orientation changed. Reopen the camera and review its zone.")
    }
    screen.orientation?.addEventListener("change",rotate)
    return ()=>screen.orientation?.removeEventListener("change",rotate)
  },[stream])
  useEffect(()=>{
    if(tuning)video.current?.parentElement?.scrollIntoView({block:"center",behavior:"instant"})
  },[tuning,draw])
  const [compact,shrink]=useState(false)
  const [stalled,stale]=useState(false)
  useEffect(()=>{
    const scroll=()=>shrink(window.scrollY>260 && window.innerWidth<(guarded?620:891))
    scroll()
    window.addEventListener("scroll",scroll)
    window.addEventListener("resize",scroll)
    return ()=>{window.removeEventListener("scroll",scroll);window.removeEventListener("resize",scroll)}
  },[guarded])
  async function toggle(device?:string) {
    note("")
    if(source==="camera" && !device) {
      stream?.getTracks().forEach(t=>t.stop())
      assign(null);change("clip");move(baseZone);edit(false);enableSound(false)
      return
    }
    busy(true)
    if(!device)viewOnly.current=false
    if(!device)soundOn()
    try {
      const next=await navigator.mediaDevices.getUserMedia({
        video:{width:{ideal:640},height:{ideal:480},frameRate:{ideal:30},
          ...(device?{deviceId:{exact:device}}:{facingMode:phone?"environment":"user"})},audio:false})
      next.getVideoTracks()[0].onended=()=>{
        note(guarded?"Camera disconnected. Reconnect to reset the simulator.":"Camera disconnected. Showing the example clip.")
        assign(null);change("clip");move(baseZone);edit(false);enableSound(false)
      }
      const area=readZone(next,baseZone)
      set(null);playExample(false);assign(next);change("camera");move(area.slice(0,4));edit(false);measure(0)
      setBand(area[4]);prevent(false)
      void navigator.mediaDevices.enumerateDevices().then(items=>list(items.filter(d=>d.kind==="videoinput"))).catch(()=>list([]))
    } catch {
      note("Camera unavailable. Check browser permissions or use Edge on localhost.")
    } finally {busy(false)}
  }
  useEffect(()=>{
    const player=video.current!
    player.srcObject=stream
    return ()=>{stream?.getTracks().forEach(track=>track.stop());player.srcObject=null}
  },[stream])
  // Away from Workcell the example clip sleeps. Only a live camera keeps a monitor on other pages.
  const supervisingSocket=guarded && !!stream
  // Keep local tracks open but do not reuse a retired QNX camera session.
  const row=guard?.current
  const paused=!!guard?.relinking || (!!row && ["IDLE","CLOSED"].includes(row.response??"") &&
    (!!row.lost || (row.reason==="SESSION" && row.sample===null)))
  const active=!paused && ((visible && expanded && (!guarded || example)) || !!stream)
  useEffect(()=>{
    setOwner("")
    observe(false)
    if(!active){set(null);stale(false);return}
    let disposed=false, connection:WebSocket, retry:number, callback=0, watchdog:number
    const player=video.current!
    const canvas=document.createElement("canvas")
    canvas.width=320;canvas.height=240
    const ctx=canvas.getContext("2d",{willReadFrequently:true})!
    let sent=0, pendingId=0, lastTime=-1, origin=-1
    const packet=new Uint8Array(320*240*4+8)
    const header=new DataView(packet.buffer)
    function request() {
      if(!stream || disposed || connection.readyState!==1) return
      const frame=(id:number,ms:number)=>{
        if(disposed || connection.readyState!==1) return
        if(player.readyState<2 || id<=pendingId || ms<=lastTime) {request();return}
        lastTime=ms
        // Center-crop the same 4:3 window used by object-fit: cover.
        const w=player.videoWidth,h=player.videoHeight, scale=Math.min(w/640,h/480)
        ctx.drawImage(player,(w-640*scale)/2,(h-480*scale)/2,640*scale,480*scale,0,0,320,240)
        pendingId=id
        header.setUint32(0,pendingId,true)
        if(origin<0)origin=ms
        header.setUint32(4,ms-origin,true)
        packet.set(ctx.getImageData(0,0,320,240).data,8)
        sent=performance.now()
        connection.send(packet)
      }
      if(typeof player.requestVideoFrameCallback==="function"){
        callback=player.requestVideoFrameCallback((_,meta)=>frame(meta.presentedFrames,Math.round(meta.mediaTime*1000)))
      }else{
        callback=requestAnimationFrame(()=>frame(player.getVideoPlaybackQuality().totalVideoFrames,Math.round(player.currentTime*1000)))
      }
    }
    function cancel(){
      if(typeof player.cancelVideoFrameCallback==="function")player.cancelVideoFrameCallback(callback)
      else cancelAnimationFrame(callback)
    }
    function timeout() {
      clearTimeout(watchdog)
      watchdog=window.setTimeout(()=>{set(null);stale(true)},stream?350:650)
    }
    function connect() {
      set(null);stale(false)
      const url=(supervisingSocket?"ws://"+location.host+"/api/v1/supervised/camera":address+"vision")+
        "?source="+source+"&zone="+zone.join(",")+(stream?"&band="+band+"&predictive="+Number(predictive):"")+(supervisingSocket?"&exercise=workcell":"")+(supervisingSocket && viewOnly.current?"&role=view":"")
      connection=new WebSocket(url)
      connection.onopen=()=>{if(!disposed && !supervisingSocket){timeout();request()}}
      connection.onmessage=e=>{
        if(disposed)return
        const row=JSON.parse(e.data)
        if(supervisingSocket && row.ready){
          viewOnly.current=!row.owner
          observe(!row.owner);setOwner(row.owner);note("");timeout();request();return
        }
        if(stream)measure(Math.round(performance.now()-sent))
        if(stream && (row.capture!==pendingId || performance.now()-sent>=350)){
          set(null);stale(true)
        } else {set(row);stale(false)}
        timeout();request()
      }
      connection.onclose=e=>{
        if(disposed)return
        setOwner("")
        if(supervisingSocket)note(e.code===1008?"Camera in use. Stop it in the other SafeCell tab.":"Reconnecting to QNX…")
        set(null);stale(true)
        cancel()
        retry=window.setTimeout(connect,2000)
      }
    }
    connect()
    return ()=>{
      disposed=true
      clearTimeout(watchdog);clearTimeout(retry)
      cancel()
      connection.close()
    }
  },[stream,source,zone,band,predictive,active,supervisingSocket,attempt])

  // Only a live camera keeps a compact monitor pinned while scrolling. The example clip scrolls away.
  const mini=!expanded || (compact && !tuning && !!stream)
  const idle=guarded && !stream && !example
  const label=idle?"CAMERA OFF":data?.vision || (stalled?"VISION STALE":"CONNECTING")
  return <><aside className={"preview panel"+(mini?" mini":"")+(!expanded && !stream?" dormant":"")+(alert?(alert==="Zone entry"?" entered":" near"):"")}>
    <div className="heading"><h2><Video/>{example?"OpenCV Zoo":guarded?(phone?"USB phone":"Laptop"):"Camera"}</h2>
      <span className={"origin "+(stream?"mint":"")}><i className="dot"/>{stream?(guarded?(owner?"Supervised":observer?"Advisory":"Connecting"):"Local video"):idle?"Standby":"Example clip"}</span>
    </div>
    <div className="view" style={tuning?{scrollMarginTop:"110px"}:undefined}>
      <video hidden={!stream} autoPlay muted playsInline ref={video} aria-label={phone?"USB camera preview":"Laptop camera preview"}/>
      {!stream && data?.image && <img src={"data:image/jpeg;base64,"+data.image} alt="OpenCV Zoo sample video"/>}
      {idle?<div className="guard-idle"><CameraOff/><span>Camera is off</span>
        <button className="primary" disabled={pending||guard?.lab_running} onClick={()=>void toggle()}><Camera/>{guard?.lab_running?"Fault lab running":pending?"Requesting…":"Enable camera"}</button>
        <button className="secondary" disabled={pending} onClick={()=>{note("");playExample(true)}}>Play example clip</button></div>:
        !stream && !data?.image && <span>{stalled?"No feed":"Connecting to QNX…"}</span>}
      <svg viewBox="0 0 640 480" aria-label="Projected camera zone and hand landmarks">
        {stream && <rect x={zone[0]-band} y={zone[1]-band} width={zone[2]+band*2} height={zone[3]+band*2}
          rx={band} stroke="#ffcd66" strokeWidth="2" strokeDasharray="6 6" fill="#ffbd60" fillOpacity={alert ? .12 : .035}/>}
        <Zone box={zone} entry={label==="ZONE ENTRY"}/>
        <Traces hands={data?.hands||[]}/><Projection prediction={data?.prediction}/>
      </svg>
      {tuning&&!mini && <ZoneEditor key={String(draw)} value={draft} change={adjust} remember={remember} draw={draw}/>}
      <small>{stream?"CAMERA":idle?"LOCAL VIDEO":"PRERECORDED"} · {data?.hands.length??0} {data?.hands.length===1?"HAND":"HANDS"}
        {data?.quality==="UNCERTAIN"?" · UNCERTAIN":""}</small>
    </div>
    <div className="reading"><div><strong className={tint(label)}>{label}</strong>
      <div role="alert" className="hand-alert">{alert && (alert+" · Move back")}</div></div>
      <span>{data?.distance!=null?data.distance+" px":"— px"}</span></div>
    {!idle && !mini && <Outlook row={data}/>}
    {!idle && <div className="preview-actions">
      {example && <button className="secondary" onClick={()=>{playExample(false);set(null);move(baseZone);edit(false)}}>Stop clip</button>}
      <button className="secondary" disabled={pending||(!stream && guard?.lab_running)} onClick={()=>void toggle()}>
        {stream?<CameraOff/>:<Camera/>}{stream?"Stop camera":pending?"Requesting…":"Enable camera"}</button>
      {stream && !mini && <button className="secondary" aria-pressed={sound}
        onClick={()=>sound?enableSound(false):soundOn()}>{sound?<Volume2/>:<VolumeX/>}{sound?"Mute":"Sound"}</button>}
      {!mini && <button className="secondary" onClick={()=>{adjust([...zone,stream?band:55]);save([]);setDraw(false);edit(!tuning)}}><Focus/>{tuning?"Close editor":"Zone"}</button>}
    </div>}
    {guard && <IncidentMedia frame={guard} stream={stream} phone={phone}/>}
    {owner && !mini && <label className="predict-mode"><input type="checkbox" checked={predictive}
      disabled={guard?.current?.b!=="LOCKED"} onChange={e=>prevent(e.target.checked)}/>
      Predictive stop · simulator only</label>}
    {owner && !mini && <p className="hint">{predictive?"Paired reach patterns can also lock the exercise. Requires fixed mouse calibration.":"Reach patterns are advisory. Enable while locked to test an early stop."}</p>}
    {message && <p className="warning">{message}</p>}
    {stream && observer && !mini && !guard?.primary_camera && <button className="primary promote"
      onClick={()=>{viewOnly.current=false;reattach(n=>n+1)}}>Use for supervision</button>}
    {phone && !mini && <p className="hint">USB video is shared with the local laptop dashboard while this camera is active.</p>}
    {stream && !mini && devices.length>1 && <select className="device" aria-label="Camera source"
      value={stream.getVideoTracks()[0].getSettings().deviceId} disabled={pending}
      onChange={e=>void toggle(e.target.value)}>{devices.map((d,i)=><option value={d.deviceId} key={d.deviceId}>{d.label||"Camera "+(i+1)}</option>)}</select>}
    {!mini && tuning && <div className="calibration">
      <p>Red stays active. White is your draft. {draw?"Tap two opposite corners.":"Drag the box or its corners. Use arrow keys for fine movement."}</p>
      <button className="secondary" onClick={()=>setDraw(!draw)} aria-pressed={draw}>{draw?"Move / resize":"Set with two taps"}</button>
      <button className="link" disabled={!undo.length} onClick={()=>{adjust(undo[undo.length-1]);save(undo.slice(0,-1))}}>Undo</button>
      <NumericZone band={!!stream} value={draft} change={a=>{remember(draft);adjust(a)}}/>
      <button className="primary" onClick={apply}>Apply zone</button>
      <button className="link" onClick={()=>{remember(draft);adjust([...baseZone,55])}}>Restore defaults</button>
      <button className="link" onClick={()=>edit(false)}>Cancel</button>
    </div>}
    {!mini && <p className="hint">{idle?"OpenCV Zoo example · Advisory only. No camera or audio capture.":stream?
      <>{zone.join()===baseZone.join()?"Default":"Custom"} zone · {band} px warning band · {latency && data?latency+" ms round trip":"Waiting for results"}<br/>
      {guarded && !observer?"Changing the zone or camera interrupts supervision.":"Advisory only."} No detection does not mean clear.</>:
      <><a href="https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/palm_detection_mediapipe" target="_blank" rel="noreferrer">OpenCV Zoo · Apache 2.0</a> · Prerecorded annotations. Mint landmarks are local. Camera and sounds are off.</>}</p>}
  </aside>
  {guard && !phone && expanded && <PhoneView primary={guard.primary_camera}/>}
  {guard && expanded && <Supervision frame={guard} owner={owner} camera={!!stream} result={data}/>}</>
}

function Schematic({row}:{row:Result}) {
  const front=105+row.counts*.28
  const track=row.reference==="VALID"
  const warning=row.vision==="ZONE ENTRY" || row.vision==="PROXIMITY WARNING"
  return <svg className="side" viewBox="0 100 640 355" role="img" aria-label="Side view of hand, stock, optical origin, guide and projected exclusion zone">
    <defs>
      <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
        <path d="M32 0H0V32" stroke="#25323e" strokeWidth="1" fill="none"/>
      </pattern>
      <linearGradient id="timber" x1="0" x2="0" y1="0" y2="1">
        <stop stopColor="#f2c485"/><stop offset="1" stopColor="#b88554"/>
      </linearGradient>
    </defs>
    <rect width="640" height="480" fill="#0b131b"/>
    <rect width="640" height="480" fill="url(#grid)"/>
    <g fontFamily="monospace" fontSize="13">
      <rect x="8" y="354" width="624" height="16" rx="3" fill="#3a4a57"/>
      <path d="M8 355H632" stroke="#8397a8" strokeWidth="2"/>
      {Array.from({length:13},(_,i)=><g key={i}><circle cx={32+i*48} cy="363" r="5" fill="#17222d"/></g>)}
      <rect x={front-460} y="311" width="460" height="42" fill="url(#timber)" rx="2"/>
      {[0,1,2].map(i=><path key={i} transform={`translate(${front-455} ${322+i*11})`}
        d="M0 0q80 -5 155 0t150 0t145 -1" fill="none" stroke="#815431" opacity=".5"/>)}
      <path d="M105 240V385" stroke={track?"#68e3be":"#98adc3"} strokeWidth="2" strokeDasharray="5 4"/>
      <rect x="92" y="379" width="26" height="18" rx="4" fill={track?"#5ce1bc":"#607386"}/>
      <text x="105" y="419" fill="#a8bccd" textAnchor="middle">PHOTOEYE</text>
      <g transform="translate(304 370)"><rect x="-24" width="48" height="24" rx="8" fill="#445e75"/>
        <circle cy="12" r="5" fill="#91bfff"/><text y="49" fill="#a8bccd" textAnchor="middle">MOUSE</text></g>
      <Zone box={row.zone} entry={warning}/>
      <text x="482" y="191" fontWeight="bold" textAnchor="middle" fill="#ff998a">EXCLUSION</text>
      {row.vision!=="VISION STALE" && <Traces hands={row.hands}/>}
      {row.vision==="VISION STALE" && <text x="225" y="191" textAnchor="middle" fill="#ffbd60">VISION STALE</text>}
      <text x="22" y="128" fill="#9cb0c4">SIDE VIEW · REPLAY</text>
      <path d="M531 126h78l-9 -6m9 6-9 6" fill="none" stroke="#90a3b5" strokeWidth="2"/>
      {track && <path d={`M105 300H${front}M105 294V306M${front} 294V306`} stroke="#5ce1bc" strokeWidth="2"/>}
    </g>
  </svg>
}

export function Comparison(){
  const [rows,setRows]=useState<Result[]>([])
  const [choice,select]=useState<number|null>(null)
  const [run,restart]=useState(0)
  const [error,fail]=useState(false)
  useEffect(()=>{
    const ws=new WebSocket(address+"comparison")
    let next=0
    ws.onmessage=e=>{
      const item:Result=JSON.parse(e.data)
      if(item.origin!=="REPLAY" || item.state!=="ADVISORY" || !item.context ||
         (item.session-1)*20+item.step!==next || next>=120){ws.close();return}
      next++
      setRows(old=>[...old,item])
    }
    ws.onclose=()=>{if(next!==120)fail(true)}
    return ()=>{ws.onclose=null;ws.onmessage=null;ws.close()}
  },[run])
  const row=rows[choice??rows.length-1], c=row?.context
  const x=row?.motion==="FORWARD"?row.step*6:row?.motion==="REVERSE"?114-row.step*6:57
  function play(){setRows([]);select(null);fail(false);restart(n=>n+1)}
  return <div className="comparison">
    <div className="comparison-scene">
      {row && <svg viewBox="0 115 640 310" role="img" aria-label="Synthetic projected hand and relative workpiece motion">
        <rect x="375" y="149" width="215" height="266" rx="55" fill="#ffbd6012" stroke="#ffbd60" strokeDasharray="6 6"/>
        <Zone box={row.zone} entry={false}/>
        <Traces hands={row.hands}/><Projection prediction={row.prediction}/>
        {row.motion!=="UNAVAILABLE" && <g transform={"translate("+x+" 0)"}>
          <rect x="20" y="325" width="360" height="45" fill="#634a36" stroke="#d2a179" rx="5"/>
          <path d="M40 336h210m-50 20h155m-250 0h60" stroke="#966b4a" strokeWidth="3"/>
        </g>}
        <path d="M0 375H640" stroke="#476176" strokeWidth="3"/>
      </svg>}
    </div>
    <div><small>QNX ADVISORY · SYNTHETIC INPUTS · {row?.session??"—"} / 6</small>
      <h2 className="mint">{error?"Replay interrupted":c?.activity??"Connecting to QNX…"}</h2>
      <p>{c?.views}</p>
      <p>Hand · {row?.vision??"—"}<br/>Mouse · {row?.motion??"—"}<br/>
        Peer · {c?["None","Lost","Uncertain","Tracked","Warning","Entry"][c.peer]:"—"}
        {c && c.view_gap_ms>=0?" · "+c.view_gap_ms+" ms gap":""}</p>
      <p>Same approach, different motion. The last three scenes test dwell, visibility and missing inputs.</p>
      <input aria-label="Review fusion frames" type="range" min={0} max={119} value={choice??Math.max(0,rows.length-1)}
        onChange={e=>select(Math.min(rows.length-1,Number(e.target.value)))} disabled={!rows.length}/>
      <button className="secondary" onClick={play}>Restart comparison</button>
      {choice!==null && <button className="secondary" onClick={()=>select(null)}>Latest frame</button>}
    </div>
  </div>
}

export function Workcell() {
  const [live,show]=useState<Result|null>(null)
  const [space,setSpace]=useState(false)
  const history=useRef<Result[]>([])
  const [held,hold]=useState<Result[]>([])
  const [cursor,seek]=useState(0)
  const row=held[cursor]??live
  const [scale,calibrate]=useState(250)
  const [config,tune]=useState(false)
  const visible=useVisible()
  useEffect(()=>{
    if(!visible){show(null);return}
    let closed=false, retry:number, expiry:number, ws:WebSocket
    function open(){
      ws=new WebSocket(address+"replay?scale="+scale)
      ws.onmessage=e=>{
        if(closed)return
        const next=JSON.parse(e.data)
        history.current.push(next)
        if(history.current.length>next.length)history.current.shift()
        show(next);clearTimeout(expiry)
        expiry=window.setTimeout(()=>show(null),850)
      }
      ws.onclose=()=>{if(!closed){show(null);retry=window.setTimeout(open,1800)}}
    }
    open()
    return ()=>{closed=true;clearTimeout(expiry);clearTimeout(retry);ws.close();history.current=[]}
  },[scale,visible])
  const pos=row?.position_um
  return <div className="work-right">
    <section className="panel work">
      <div className="heading"><h2><MoveHorizontal/>Sensor fusion</h2>
        <button aria-label="Replay calibration" className="link" onClick={()=>tune(!config)}><SlidersHorizontal/>Calibrate</button></div>
      {config && <form className="calibration" onSubmit={e=>{
        e.preventDefault();hold([]);seek(0);calibrate(Number(new FormData(e.currentTarget).get("scale")));tune(false)
      }}>
        <label>µm per count <input name="scale" type="number" required min="1" max="1000" defaultValue={scale}/></label>
        <p>Divide known travel in millimeters by mouse counts and multiply by 1,000. Changing scale restarts replay.</p>
        <button className="secondary">Apply scale</button>
      </form>}
      <div className="perspective">
        <button className="secondary" aria-pressed={!space} onClick={()=>setSpace(false)}>Side view</button>
        <button className="secondary" aria-pressed={space} onClick={()=>setSpace(true)}>3D table</button>
        <button className="link" disabled={!row} onClick={()=>{
          if(held.length){hold([]);seek(0)}
          else{hold(history.current.slice());seek(Math.max(0,history.current.length-1))}
        }}>{held.length?"Resume":"Pause view"}</button>
      </div>
      {space?<Suspense fallback={<div className="empty">Preparing the 3D table…</div>}>
        <Table row={row} fallback={()=>setSpace(false)}/></Suspense>
        :row?<Schematic row={row}/>:<div className="empty">Waiting for QNX fusion…</div>}
      {held.length>0 && <div className="held">
        <div className="held-row">
          <button className="secondary" aria-label="Previous event" disabled={cursor===0} onClick={()=>seek(c=>Math.max(0,c-1))}>◀</button>
          <label>Paused · Event {row?.step!=null?row.step+1:"—"}/{row?.length??"—"} · {row?.state} · {row?.vision}
            <input aria-label="Recorded event" type="range" min={0} max={held.length-1} value={cursor}
              onChange={e=>seek(Number(e.target.value))}/></label>
          <button className="secondary" aria-label="Next event" disabled={cursor===held.length-1} onClick={()=>seek(c=>Math.min(held.length-1,c+1))}>▶</button>
        </div>
        <div className="timeline" aria-hidden="true">{held.map((r,i)=>
          <i key={i} className={tint(r.state)+(i===cursor?" at":"")} onClick={()=>seek(i)}/>)}</div>
      </div>}
      {space && <p className="hint">Drag or use the arrow keys to orbit and zoom. Depth, hand lanes and the static guard are illustrative. Every state comes from the QNX replay.</p>}
      <div className="replay-bar"><i style={{width:row?((row.step+1)*100/row.length)+"%":"0%"}}/></div>
      <div className="readouts">{[
        ["Position",pos==null?"Unknown":(pos/1000).toFixed(1)+" mm"],
        ["Motion",row?.motion],["Reference",row?.reference],["Hand gap",row?.distance==null?"Unknown":row.distance+" px"]
      ].map(([k,v])=><div key={k}><small>{k}</small><b>{v??"Unknown"}</b></div>)}</div>
      <div className="reading"><strong className={tint(row?.vision)}>{row?.vision||"UNKNOWN"}</strong>
        <span>{row?.reverse?"Sustained reversal":row?.counts!=null?row.counts+" counts":"—"}</span></div>
    </section>
    <section className="panel assessment">
      <div className="heading"><h2><ScanLine/>Supervised replay</h2><b className={"flag "+tint(row?.state)}>{row?.state||"UNKNOWN"}</b></div>
      <p>{!row?"Fusion stream unavailable.":row.state==="RUNNING"?"Fresh observations and a valid reference. The exercise is running.":
        row.state==="READY"?"Reset accepted. A separate start is required.":
        "First cause · "+row.first.replaceAll("_"," ")+"  /  Current fault · "+row.fault.replaceAll("_"," ")}</p>
    </section>
  </div>
}
