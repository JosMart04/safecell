import {useEffect, useRef, useState} from "react"
import {Camera, CameraOff, Focus, MoveHorizontal, ScanLine, SlidersHorizontal, Video} from "lucide-react"

type Joint = [number, number]
type Hand = {points:Joint[], confidence?:number}
type Result = {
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

function Traces({hands}:{hands:Hand[]}) {
  return <>{hands.map((hand,index)=><g key={index} fill="none" stroke={index?"#a4c3ff":"#61f4cb"}>
    {edges.map(ids=><polyline key={ids.join()} strokeWidth="3.5" strokeLinejoin="round"
      points={ids.map(id=>hand.points[id].join(",")).join(" ")}/>)}
    {hand.points.map(([x,y],i)=><circle key={i} cx={x} cy={y} r={i%4===0?5:3.3} fill="#112e30" strokeWidth="2.2"/>)}
  </g>)}</>
}

function Zone({box,entry}:{box:number[],entry:boolean}) {
  const [x,y,w,h]=box
  return <g stroke="#ff887c">
    <rect x={x} y={y} width={w} height={h} rx="2" strokeDasharray="8 4" strokeWidth="2"
      fill="#ff6b5f" fillOpacity={entry ? .34 : .12}/>
    <path d={`M${x+13},${y}h-13v13 M${x+w-13},${y}h13v13 M${x},${y+h-13}v13h13 M${x+w-13},${y+h}h13v-13`} strokeWidth="4" fill="none"/>
  </g>
}

export function Preview({expanded}:{expanded:boolean}) {
  const video=useRef<HTMLVideoElement>(null)
  const [source,change]=useState<"camera"|"clip">("clip")
  const [data,set]=useState<Result|null>(null)
  const [stream,assign]=useState<MediaStream|null>(null)
  const [message,note]=useState("")
  const [pending,busy]=useState(false)
  const [zone,move]=useState(baseZone)
  const [draft,adjust]=useState(baseZone)
  const [calibrated,confirm]=useState(false)
  const [tuning,edit]=useState(false)
  const [compact,shrink]=useState(false)
  const [stalled,stale]=useState(false)
  useEffect(()=>{
    const scroll=()=>shrink(window.scrollY>260 && window.innerWidth<891)
    window.addEventListener("scroll",scroll)
    return ()=>window.removeEventListener("scroll",scroll)
  },[])
  async function toggle() {
    note("")
    if(source==="camera") {
      stream?.getTracks().forEach(t=>t.stop())
      assign(null);change("clip");move(baseZone);confirm(false);edit(false)
      return
    }
    busy(true)
    try {
      const next=await navigator.mediaDevices.getUserMedia({
        video:{width:{ideal:640},height:{ideal:480},frameRate:{ideal:30},facingMode:"user"},audio:false})
      next.getVideoTracks()[0].onended=()=>{
        note("Camera disconnected. Showing the example clip.")
        assign(null);change("clip");confirm(false);move(baseZone);edit(false)
      }
      assign(next);change("camera");confirm(false);move(baseZone)
    } catch {
      note("Camera unavailable. Check browser permissions or use Edge on localhost.")
    } finally {busy(false)}
  }
  useEffect(()=>{
    const player=video.current!
    player.srcObject=stream
    return ()=>{stream?.getTracks().forEach(track=>track.stop());player.srcObject=null}
  },[stream])
  useEffect(()=>{
    let disposed=false, connection:WebSocket, retry:number, callback=0, watchdog:number
    const player=video.current!
    const canvas=document.createElement("canvas")
    canvas.width=640;canvas.height=480
    const ctx=canvas.getContext("2d",{willReadFrequently:true})!
    let sent=0, pendingId=0, lastSent=0
    function request() {
      if(!stream || disposed || connection.readyState!==1) return
      callback=player.requestVideoFrameCallback((now,meta)=>{
        if(disposed || connection.readyState!==1) return
        if(now-lastSent<85 || meta.presentedFrames<=pendingId) {request();return}
        lastSent=now
        // Center-crop the same 4:3 window used by object-fit: cover.
        const w=player.videoWidth,h=player.videoHeight, scale=Math.min(w/640,h/480)
        ctx.drawImage(player,(w-640*scale)/2,(h-480*scale)/2,640*scale,480*scale,0,0,640,480)
        const packet=new Uint8Array(640*480*4+8)
        const header=new DataView(packet.buffer)
        pendingId=meta.presentedFrames
        header.setUint32(0,pendingId,true)
        header.setUint32(4,Math.round(meta.mediaTime*1000),true)
        packet.set(ctx.getImageData(0,0,640,480).data,8)
        sent=performance.now()
        connection.send(packet)
      })
    }
    function timeout() {
      clearTimeout(watchdog)
      watchdog=window.setTimeout(()=>{set(null);stale(true)},650)
    }
    function connect() {
      set(null);stale(false)
      const url=address+"vision?source="+source+"&zone="+zone.join(",")+"&calibrated="+Number(calibrated)
      connection=new WebSocket(url)
      connection.onopen=()=>{timeout();request()}
      connection.onmessage=e=>{
        if(disposed)return
        const row:Result=JSON.parse(e.data)
        if(stream && (row.capture!==pendingId || performance.now()-sent>=350)){
          set(null);stale(true)
        } else {set(row);stale(false)}
        timeout();request()
      }
      connection.onclose=()=>{
        if(disposed)return
        set(null);stale(true)
        if(callback)player.cancelVideoFrameCallback(callback)
        retry=window.setTimeout(connect,2000)
      }
    }
    connect()
    return ()=>{
      disposed=true
      clearTimeout(watchdog);clearTimeout(retry)
      if(callback)player.cancelVideoFrameCallback(callback)
      connection.close()
    }
  },[stream,source,zone,calibrated])

  const mini=!expanded || (compact && !tuning)
  const label=data?.vision || (stalled?"VISION STALE":"CONNECTING")
  return <aside className={"preview panel"+(mini?" mini":"")}>
    <div className="heading"><h2><Video/>Camera</h2>
      <span className={"origin "+(stream?"mint":"")}><i className="dot"/>{stream?"Laptop":"Example clip"}</span>
    </div>
    <div className="view">
      <video hidden={!stream} autoPlay muted playsInline ref={video} aria-label="Laptop camera preview"/>
      {!stream && data?.image && <img src={"data:image/jpeg;base64,"+data.image} alt="OpenCV Zoo sample video"/>}
      {!stream && !data?.image && <span>{stalled?"No feed":"Connecting to QNX…"}</span>}
      <svg viewBox="0 0 640 480" aria-label="Projected camera zone and hand landmarks">
        <Zone box={tuning&&!mini?draft:zone} entry={!tuning && label==="ZONE ENTRY"}/>
        <Traces hands={data?.hands||[]}/>
      </svg>
      <small>{stream?"LAPTOP CAMERA":"PRERECORDED"} · {data?.hands.length??0} {data?.hands.length===1?"HAND":"HANDS"}
        {data?.quality==="UNCERTAIN"?" · UNCERTAIN":""}</small>
    </div>
    <div className="reading"><strong className={tint(label)}>{tuning && !mini?"ZONE PREVIEW":label}</strong>
      <span>{data?.distance!=null && (!tuning || mini)?data.distance+" px":"— px"}</span></div>
    <div className="preview-actions">
      <button className="secondary" disabled={pending} onClick={toggle}>
        {stream?<CameraOff/>:<Camera/>}{stream?"Stop camera":pending?"Requesting…":"Enable camera"}</button>
      {!mini && <button className="secondary" onClick={()=>{adjust(zone);edit(!tuning)}}><Focus/>{tuning?"Cancel":"Zone"}</button>}
    </div>
    {message && <p className="warning">{message}</p>}
    {!mini && tuning && <div className="calibration">
      <p>Place the training zone in the camera plane. Distances are projected pixels.</p>
      {["Left","Top","Width","Height"].map((label,i)=><label key={label}>{label}
        <input type="range" min={i>1?20:0} max={[640-draft[2],480-draft[3],640-draft[0],480-draft[1]][i]}
          value={draft[i]} onChange={e=>{const next=draft.slice();next[i]=Number(e.target.value);adjust(next)}}/>
        {draft[i]}</label>)}
      <button className="secondary" onClick={()=>{move(draft);confirm(true);edit(false)}}>Apply zone</button>
      <button className="link" onClick={()=>adjust(baseZone)}>Restore</button>
    </div>}
    {!mini && <p className="hint">{stream?
      "Local preview and inference only. No audio or recordings. "+(calibrated?"Camera alerts are advisory.":"Set the projected zone to enable alerts."):
      "OpenCV Zoo sample with built-in annotations. Mint landmarks are computed locally. Camera access is off."}</p>}
  </aside>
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

export function Workcell() {
  const [row,show]=useState<Result|null>(null)
  const [scale,calibrate]=useState(250)
  const [config,tune]=useState(false)
  useEffect(()=>{
    let closed=false, retry:number, expiry:number, ws:WebSocket
    function open(){
      ws=new WebSocket(address+"replay?scale="+scale)
      ws.onmessage=e=>{
        if(closed)return
        show(JSON.parse(e.data));clearTimeout(expiry)
        expiry=window.setTimeout(()=>show(null),850)
      }
      ws.onclose=()=>{if(!closed){show(null);retry=window.setTimeout(open,1800)}}
    }
    open()
    return ()=>{closed=true;clearTimeout(expiry);clearTimeout(retry);ws.close()}
  },[scale])
  const pos=row?.position_um
  return <div className="work-right">
    <section className="panel work">
      <div className="heading"><h2><MoveHorizontal/>Sensor fusion</h2>
        <button aria-label="Replay calibration" className="link" onClick={()=>tune(!config)}><SlidersHorizontal/>Calibrate</button></div>
      {config && <form className="calibration" onSubmit={e=>{
        e.preventDefault();calibrate(Number(new FormData(e.currentTarget).get("scale")));tune(false)
      }}>
        <label>µm per count <input name="scale" type="number" required min="1" max="1000" defaultValue={scale}/></label>
        <p>Divide known travel in millimeters by mouse counts and multiply by 1,000. Changing scale restarts replay.</p>
        <button className="secondary">Apply scale</button>
      </form>}
      {row?<Schematic row={row}/>:<div className="empty">Waiting for QNX fusion…</div>}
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
