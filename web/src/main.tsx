import {Rehearsal} from "./Rehearsal"
import {ResponsePanel} from "./Response"
import {useEffect, useState} from "react"
import {createRoot} from "react-dom/client"
import {
  ArrowLeft, ArrowRight, ArrowUpRight, BookOpen, CheckCircle2, ChevronRight,
  CircleAlert, Cpu, Download, FlaskConical, HeartPulse, History, Info, LayoutDashboard,
  LockKeyhole, MonitorCheck, Pause, Play, Radio, RotateCcw, ShieldCheck, ShieldOff,
  SkipBack, SkipForward, SlidersHorizontal, SquareStack, Timer, Unplug, Scan
} from "lucide-react"
import {Chart} from "./Chart"
import {Preview, Workcell, Traces, Zone, Projection, Comparison} from "./Workcell"
import {Bench, SupervisedMouse} from "./Bench"
import {Assistance} from "./Assistance"
import {Guide} from "./Guide"
import {Mission, FaultLab} from "./Mission"
import {clock, count, useTelemetry, type Detail, type Frame, type Incident, type Point, type Row} from "./data"
import "./style.css"
import "./workcell.css"
import "./emergency.css"

const tabs = [
  ["Session", LayoutDashboard], ["Fault lab", FlaskConical], ["Incidents", History],
  ["Mission Control", Cpu], ["About", Info]
] as const
const tone = (s?: string) => s==="LOCKED" ? "red" : s==="READY" ? "amber" : s==="RUNNING" ? "mint" : "muted"
const status = (s?: string) => <b className={"flag "+tone(s)}><i className="dot"/>{s||"UNKNOWN"}</b>

function Decision({row:r}: {row: Row | null}) {
  const s = r?.b
  const Icon = !r ? ShieldOff : s==="LOCKED" ? LockKeyhole : s==="READY" ? Timer : ShieldCheck
  const explanation = !r ? "Telemetry lost. Treat the permit as withdrawn." :
    s==="RUNNING" ? "Fresh samples are arriving. Policy B permits the simulated session." :
    s==="READY" ? "Reset accepted. A separate START command is required." :
    r.reason==="ZONE_ENTRY" ? "A hand entered the red zone. Return to Workcell to reset and start." :
    r.reason==="VISION_LOST" ? "Tracking was lost. Show a hand outside the warning band before resetting." :
    r.reason==="BOOT" ? "Waiting for the first reset and start." :
    (r.sample ?? Infinity) >= r.limit ? "Sample expired. Restore acquisition, then reset and start." :
    "Acquisition restored. Reset and start are still required."
  return <section className="panel decision">
    <div className="heading"><h2><ShieldCheck/>Supervisor decision</h2></div>
    <div className={"verdict "+tone(s)}>
      <div className="large-icon"><Icon size={26}/></div>
      <div><small>POLICY B</small><strong>{s || "UNKNOWN"}</strong></div>
      <div className="permit"><small>QNX PERMIT</small><strong>{r?.permit ?? "–"}</strong></div>
    </div>
    <p className="explain">{explanation}</p>
    <div className="policies">
      {["A","B"].map((label,i)=><div className="policy" key={label}>
        <span className="letter">{label}</span><div><strong>{i?"Data freshness":"Heartbeat only"}</strong>
          <small>{i?"Permit authority":"Shadow comparison"}</small></div>{status(i?r?.b:r?.a)}
      </div>)}
    </div>
  </section>
}

function Controller({frame}:{frame:Frame|null}) {
  const b=frame?.controller
  const serial=b?.origin==="SERIAL"
  return <section className="panel board">
    <div className="heading"><h2><Cpu/>{serial?"ESP32 · USB serial":"ESP32 simulator"}</h2>
      <span className={"flag "+(b?.state==="ACTIVE"?"mint":b?.state==="EXPIRED"?"red":"amber")}>{b?.state??"UNKNOWN"}</span></div>
    <div className="board-stats">{[
      ["QNX permit",frame?.current?.permit],["Board ACK",b?.ack?"#"+b.ack:"—"],
      ["Logical output",b?b.logical_output?"ON":"OFF":null],["Expiries",b?.expiries],
      ["Relay contact",null],["Rotation",null]
    ].map(([name,value])=><div key={name}><small>{name}</small><b>{value??"Unknown"}</b></div>)}</div>
    <p className="hint">{serial
      ?"Physical serial link · The board expires its own lease. Board ACK shows the last grant relayed. Relay contact and rotation are not instrumented."
      :frame?.profile==="SUPERVISED"?"Virtual UART · The simulator expires its own lease. Reset and start from Workcell.":
      "Virtual UART · The simulator expires its own lease. The scripted operator opens a new session, resets and starts. No physical devices."}</p>
  </section>
}

function Sources({row:r,linked}: {row: Row | null, linked:boolean}) {
  return <section className="panel sources">
    <div className="heading"><h2><Radio/>Source health</h2><span className="sub">Simulated</span></div>
    {(["sample","heartbeat"] as const).map((name,i)=>{
      const age = r?.[name]
      const state = age==null ? "Unknown" : age>=r!.limit ? "Stale" : "Fresh"
      return <div className="source" key={name}>
        <span className="source-icon">{i?<HeartPulse/>:<SquareStack/>}</span>
        <div><strong>{i?"Heartbeat":"Acquisition"}</strong><small>{i?"sc-heartbeat":linked?"sc-link":"sc-acq"}</small></div>
        <b className={state==="Fresh"?"mint":state==="Stale"?"red":"muted"}>
          {state==="Fresh"?<CheckCircle2/>:<CircleAlert/>}{state}
        </b>
      </div>
    })}
    <div className="foot"><span>Accepted <b>{r ? count(r.accepted) : "—"}</b></span>
      <span>Rejected <b>{r ? count(r.rejected) : "—"}</b></span></div>
  </section>
}

type Open = (i:Incident)=>void
function Incidents({items,open,all}: {items:Incident[],open:Open,all?:()=>void}) {
  return <section className="panel incidents">
    <div className="heading"><h2><History/>{all?"Recent incidents":"Incident history"}</h2>
      {all && <button className="link" onClick={all}>View all <ArrowRight/></button>}</div>
    <div className="table-head"><span>QNX uptime</span><span>Incident</span><span>First cause</span><span>Recovery</span></div>
    {!items.length && <p className="empty">Waiting for the first captured lock.</p>}
    {items.slice(0,all ? 3 : 8).map(i=><button className="entry" key={i.id} onClick={()=>open(i)}>
      <time>{clock(i.ms)}</time>
      <span className="name">{i.name==="Frozen capture"?<SquareStack/>:<Unplug/>}{i.name}</span>
      <span className="cause">{i.first}</span>
      <span className={i.recovered?"recover":"pending"}>{i.recovered?"Recovered":"Pending"}</span>
      <ChevronRight/>
    </button>)}
  </section>
}

// Download the exact window on screen, even after the guest ring turns over.
function Export({item}:{item:Detail}) {
  function save(kind:"csv"|"jsonl") {
    const {rows,...incident}=item
    const csv=kind==="csv"
    const contents=csv
      ? [["run_id","origin",...Object.keys(rows[0])],
          ...rows.map(row=>[item.run_id,item.origin,...Object.values(row)])]
          .map(fields=>fields.map(v=>'"'+String(v??"").replaceAll('"','""')+'"').join(",")).join("\r\n")+"\r\n"
      : [{incident},...rows].map(record=>JSON.stringify(record)).join("\n")+"\n"
    const uri=URL.createObjectURL(new Blob([contents],{type:csv?"text/csv":"application/x-ndjson"}))
    const link=document.createElement("a")
    link.href=uri
    link.download="incident-"+item.id+"."+kind
    link.click()
    window.setTimeout(()=>URL.revokeObjectURL(uri),1000)
  }
  return <div className="exports">{(["jsonl","csv"] as const).map(f=>
    <button key={f} onClick={()=>save(f)}><Download/>{f.toUpperCase()}</button>)}</div>
}

function Evidence({item,row,lock}:{item:Detail,row:Row,lock:number}){
  const eye=row.frame_key?item.observations[row.frame_key]:null
  const reply=item.rows.find((r,i)=>i>lock && r.session===item.session && r.board_output===0)
  const expired=item.rows.findLast((r,i)=>i<=lock && r.session===item.session && r.board_later==="EXPIRED")
  const feedback=reply?"OFF · ACK #"+reply.board_ack:expired?"Lease expired after ACK #"+expired.board_ack:"No matched reply"
  return <section className="panel evidence">
    {item.profile==="SUPERVISED" && <div className="reconstruction">
      {eye?<svg viewBox="0 0 640 480" role="img" aria-label="Reconstructed landmarks at the selected event">
        {eye.band && <rect x={eye.zone[0]-eye.band} y={eye.zone[1]-eye.band}
          width={eye.zone[2]+2*eye.band} height={eye.zone[3]+2*eye.band}
          fill="none" stroke="#ffcc65" strokeWidth="2" strokeDasharray="6 6" rx={eye.band}/>}
        <Zone box={eye.zone} entry={eye.distance===0}/><Traces hands={eye.hands}/>
        <Projection prediction={eye.prediction}/>
      </svg>:<span>No matched frame</span>}
      <small>Landmarks only · No video</small>
    </div>}
    <div className="event-summary">
      <h2>Decision evidence</h2>
      <div className="evidence-list">
        {item.profile==="SUPERVISED" && <div><small>Selected camera input</small>
          <b>{eye?(eye.channel==="phone"?"USB phone":"Laptop")+" · #"+eye.capture:"Unknown"}</b>
          <span>{eye?.vision??"No observation"}{row.vision==="STALE"?" · EXPIRED":row.vision==="WAITING"?" · DISCONNECTED":""}</span>
          {eye && eye.distance!==0 && row.vision!=="STALE" && row.vision!=="WAITING" &&
            <span>Experimental · {eye.prediction.eta_ms!=null?"Projected entry in "+eye.prediction.eta_ms+" ms":eye.prediction.trend}</span>}
          {eye?.workpiece && <span>Mouse · {eye.workpiece.direction} · {eye.workpiece.x} counts · {eye.workpiece.receive_gap_ms} ms receipt gap</span>}
          {eye?.pattern && eye.pattern!=="NONE" && <span className="amber">{eye.pattern.replaceAll("_"," ")} · {eye.predictive?"Predictive demo":"Advisory"}</span>}
          {eye?.context && <span>QNX context · {eye.context.activity} · {eye.context.views}</span>}
        </div>}
        <div><small>QNX decision #{row.id}</small><b>{row.b} · Permit {row.permit}</b>
          {row.response && <span>Response · {row.response.replaceAll("_"," ")}</span>}
          <span>Shadow A · {row.a}</span><span>Lock trigger · {item.trigger.replaceAll("_"," ")}</span></div>
        {item.controller_origin==="SIMULATOR" && <div><small>ESP32 simulator · Lock outcome</small>
          <b>{feedback}</b><span>{reply?"Sample #"+reply.seq+" · Boot "+reply.board_boot:"Independent controller clock"}</span>
          <span>Selected event · {row.board_ack?"ACK #"+row.board_ack+" / "+row.board_state:"No direct ACK"}</span></div>}
      </div>
      <p className="hint">Source · {item.origin} · QNX OS 8.0 · {item.controller_origin==="SIMULATOR"?"Virtual UART · No physical output":"Controller "+item.controller_origin}</p>
    </div>
  </section>
}

function Replay({item,back}: {item:Detail,back:()=>void}) {
  const rows=item.rows
  const lock=rows.findIndex(r=>r.id===item.id)
  const [index,jump]=useState(lock)
  const [playing,play]=useState(false)
  const row=rows[index]
  const last=rows.length-1
  useEffect(()=>{
    if (!playing) return
    const started=performance.now(), base=rows[index].ms
    let position=index
    const timer=window.setInterval(()=>{
      const cursor=base+performance.now()-started
      while(position<last && rows[position+1].ms<=cursor) position++
      jump(position)
      if(position>=last) play(false)
    },40)
    return ()=>clearInterval(timer)
  },[playing,rows])
  function go(i:number) {play(false); jump(i)}
  const points:Point[]=[]
  for(let i=index;i>=0 && row.ms-rows[i].ms<8000;i--) {
    const r=rows[i]
    if(!points.length || points.at(-1)![0]-r.ms>24) points.push([r.ms,r.sample,r.heartbeat])
  }
  const near = rows.findLastIndex((r,i)=>i<lock && r.event==="SAMPLE" && r.renew===1)
  const milestones = [
    ["Last renewal",near],["Lock",lock],
    ["Output off",rows.findIndex((r,i)=>i>lock && r.board_output===0 && r.session===item.session)],
    ["New sample",item.controller_origin==="SIMULATOR"?-1:rows.findIndex((r,i)=>i>lock && r.accepted>rows[lock].accepted)],
    ["Reset",rows.findIndex((r,i)=>i>lock && r.event==="RESET")],
    ["Restart",rows.findIndex((r,i)=>i>lock && r.event==="START" && r.b==="RUNNING")]
  ] as const
  const delta=row.ms-item.ms
  return <>
    <div className="title"><div><button className="link" onClick={back}><ArrowLeft/>Back to simulation</button>
      <h1>{item.name} <span className="tag">Replay</span></h1></div>
      <Export item={item}/></div>
    <div className="grid">
      <Chart points={points.reverse()} row={row} lock={item.ms}/><Decision row={row}/>
    </div>
    <Evidence item={item} row={row} lock={lock}/>
    <section className="panel replay">
      <div className="heading"><h2><Timer/>Incident timeline</h2><span className="sub">First cause · {item.first}</span></div>
      <div className="player">
        <button aria-label="Previous event" disabled={!index} onClick={()=>go(index-1)}><SkipBack/></button>
        <button className="primary" aria-label={playing?"Pause":"Play"} onClick={()=>{if(index===last)jump(0);play(!playing)}}>{playing?<Pause/>:<Play/>}</button>
        <button aria-label="Next event" disabled={index===last} onClick={()=>go(index+1)}><SkipForward/></button>
        <input type="range" aria-label="Event index" min={0} max={last} value={index} onChange={e=>go(+e.target.value)}/>
        <code>{delta>0?"+":""}{delta} ms</code>
      </div>
      <div className="milestones">{milestones.filter(([label,i])=>i>=0 || !["Output off","New sample"].includes(label)).map(([label,i])=>
        <button key={label} disabled={i<0} className={index===i?"selected":""} onClick={()=>go(i)}>{label}</button>)}</div>
      <p>Event <code>#{row.id} · {row.event}</code> · Last accepted sample <code>#{row.seq}</code> ·
        {" "}{item.trigger.replaceAll("_"," ")} triggered the lock at {clock(item.ms)} guest uptime.</p>
      {item.omitted>0 && <p className="amber">Outside the recording window · {item.omitted} events skipped before manual recovery.</p>}
      {item.gaps>0 && <p className="red">This recording has gaps.</p>}
      {!item.recovered && <p className="amber">This snapshot ends before recovery. Reopen it from Incidents after the restart.</p>}
    </section>
  </>
}

function Diagnostics({frame}: {frame:Frame|null}) {
  const r=frame?.current
  return <div className="grid">
    <section className="panel info"><h2><Cpu/>QNX execution</h2>
      {Object.entries({"Run ID":frame?.run_id,"Last guest uptime":frame?.last_ms?clock(frame.last_ms):"—",
        "Last event":r?.event,"Last accepted sequence":r?.seq,"Monotonic timer pulses":r?.ticks,
        "Supervisor policy denials":r?.denied,"History gaps":frame?.gaps,"Physical outputs":"Disabled"}).map(([k,v])=>
        <div key={k} className="pair"><span>{k}</span><code>{v??"UNKNOWN"}</code></div>)}
    </section>
    <section className="panel info"><h2><SlidersHorizontal/>Simulation profile</h2>
      <p>QNX OS 8.0 · x86_64 on QEMU</p>
      <p>Native IPC connects acquisition, heartbeat, operator and two read-only observers to the supervisor.</p>
      <p>The supervisor requests priority 20. Its 10 ms timer sends pulses at priority 25. Source clients request 15 and observers request 10.</p>
      <p>After initialization the supervisor switches to <code>sc_supervisor_t__run</code>. Read the current status inside QNX at <code>/dev/safecell/status</code>.</p>
    </section>
  </div>
}

const ledes=[
  "Live decisions from the QNX supervisor. Policy B withdraws the permit when data goes stale, even while the heartbeat still looks healthy.",
  "Two scripted faults recur every few seconds. Open a recovered capture to step through the exact moment each policy locks.",
  "Every lock recorded by the read-only QNX recorder. Open one to replay it or export CSV and JSONL.",
  "Execution counters, priorities and policy denials reported by QNX for this run.",
]

function App() {
  const frame=useTelemetry()
  const supervised=frame?.profile==="SUPERVISED"
  const [page,setPage]=useState(location.hash==="#rehearsal"?7:5)
  const [compare,setCompare]=useState(false)
  const [bench,setBench]=useState(location.hash==="#bench")
  const [showReplay,setShowReplay]=useState(false)
  const [available,enableBench]=useState(false)
  useEffect(()=>{void fetch("/api/v1/bench/status").then(r=>enableBench(r.ok)).catch(()=>enableBench(false))},[])
  const [item,setItem]=useState<Detail|null>(null)
  const [error,setError]=useState("")
  const r=frame?.current??null
  const incidents=frame?.incidents??[]
  const recovered=incidents.find(i=>i.recovered)
  function nav(p:number) {
    if(p===7||page===7)history.replaceState(null,"",p===7?"#rehearsal":location.pathname)
    setPage(p);setItem(null);setError("");window.scrollTo(0,0)}
  async function open(incident:Incident) {
    try {
      const res=await fetch("/api/v1/incidents/"+incident.id)
      if(!res.ok) throw Error()
      const data: Detail = await res.json()
      if(data.run_id!==incident.run_id || !data.rows.length) throw Error()
      nav(1);setItem(data)
    } catch {setError("This capture expired. Choose a newer incident.")}
  }
  return <>
    <header><div className="wrap bar">
      <button className="brand" onClick={()=>nav(5)}><img alt="" src="/shield.svg"/>SafeCell</button>
      <nav><button className={page===5?"active":""} onClick={()=>nav(5)}><Scan/>Workcell</button>
        {tabs.map(([title,Icon],i)=><button key={title} className={i===page?"active":""} onClick={()=>nav(i)}>
        <Icon/>{title}</button>)}</nav>
      <span className={"connection "+(frame?.connected?"mint":"amber")}><i className="dot"/>
        {frame?.connected?"QNX connected":"QNX offline"}</span>
      <button className="aid-button" onClick={()=>nav(6)}><HeartPulse/>First aid</button>
    </div></header>
    <main className="wrap">
      {supervised&&frame&&(page!==7 || ["CHECK","HELP","NO_REPLY"].includes(frame.current?.response??""))&&<ResponsePanel frame={frame} guide={()=>nav(6)} reading={page===6 || page===7}/> }
      {page===7 && <Rehearsal back={()=>nav(5)}/>}
      {page===5 && supervised && <div className="title supervised-title"><div>
        <h1>Workcell <span className="tag"><FlaskConical/>Supervised</span></h1>
        <div className="meta">QNX OS 8.0 <i/> ESP32 simulator <i/> No physical outputs</div>
        <p className="lede">The first camera supervises. The second view and example clip are advisory. A calibrated fixed mouse can support predictive stops.</p>
      </div><div className="lesson-links"><button className="primary" onClick={()=>nav(7)}><SquareStack/>3D rehearsal</button>
        <button className="secondary" onClick={()=>nav(2)}>Incidents <ArrowRight/></button></div></div>}
      {page===5 && !supervised && <div className="title"><div><h1>Workcell <span className="tag"><FlaskConical/>{bench&&available?"Bench":"Simulation"}</span></h1>
        <div className="meta">QNX OS 8.0 <i/> {bench&&available?"Advisory":"Replay"} <i/> No physical outputs</div>
        <p className="lede">{bench&&available
          ?"Real camera and mouse observations run through the same QNX fusion process. They stay advisory."
          :"A scripted approach, frozen capture and recovery replayed through QNX fusion, beside a camera advisory."}</p></div>
        {available?<div className="segmented" role="group" aria-label="Workcell input">
          <button aria-pressed={!bench} onClick={()=>{history.replaceState(null,"","/");setBench(false)}}><FlaskConical/>Simulation</button>
          <button aria-pressed={bench} onClick={()=>{history.replaceState(null,"","/#bench");setBench(true)}}><Radio/>Sensor bench</button>
        </div>:<button className="secondary" onClick={()=>nav(0)}>Session monitor <ArrowRight/></button>}</div>}
      {page===5 && !supervised && <button className="primary" onClick={()=>nav(7)}><SquareStack/>3D rehearsal</button>}
      {page===5 && !supervised && !(bench&&available) && <Guide go={target=>{
        if(target==="bench"){history.replaceState(null,"","/#bench");setBench(true);window.scrollTo(0,0)}
        else if(target==="table")document.querySelector(".perspective")?.scrollIntoView({behavior:"smooth",block:"center"})
        else nav(target)
      }} bench={available}/>}
      {bench && available && !supervised && page===5?<Bench/>:<div className={page===5?(supervised?"work-grid supervised":"work-grid"):page===6?"work-grid assistance":"persistent"}>
        {frame && <Preview expanded={page===5} guard={supervised?frame:undefined}/>}
        {page===5 && frame && !supervised && <Workcell/>}
        {!frame && page===5 && <div className="panel">Waiting for QNX telemetry…</div>}
        {page===6 && <Assistance/>}
      </div>}
      {supervised && page===5 && location.port!=="8139" && <>
        <SupervisedMouse/>
        <section className="panel extra-replay">
          <button className="secondary" aria-expanded={compare} onClick={()=>setCompare(!compare)}>
            <Scan/>{compare?"Close fusion replay":"Compare hand & workpiece motion"}</button>
          <p className="hint">6 synthetic scenes · Projected hand, mouse direction and a scripted second view · No control over the simulator</p>
          {compare && <Comparison/>}
        </section>
        <section className="panel extra-replay">
          <button className="secondary" aria-expanded={showReplay} onClick={()=>setShowReplay(!showReplay)}>
            <FlaskConical/>{showReplay?"Close scripted replay":"Side view & 3D replay"}</button>
          <p className="hint">Separate QNX exercise · Synthetic sensors · No control over the simulator</p>
          {showReplay && <Workcell/>}
        </section>
      </>}
      {page<5 && <>
      {error && <p role="alert" className="red">{error}</p>}
      {item ? <Replay item={item} back={()=>nav(0)}/> : <>
        <div className="title"><div>
          <h1>{["Session monitor","Fault lab","Incidents","QNX Mission Control","About SafeCell"][page]}
            {page<4 && <span className="tag"><FlaskConical/>Simulation</span>}</h1>
          <div className="meta">QNX OS 8.0 <i/> {supervised?"Supervised":"Reference"} profile <i/> {r?"Session "+String(r.session).padStart(2,"0"):"Telemetry unavailable"}</div>
          {page<4 && <p className="lede">{supervised && page===1?"Each test uses a disposable QNX guest and a separate ESP32 simulator. Your workcell stays locked.":ledes[page]}</p>}
        </div>
        {page===0 && <button className="primary" disabled={!recovered} onClick={()=>recovered && open(recovered)}>
          <RotateCcw/>Replay last recovery</button>}</div>
        {page===0 && <div className="grid">
          <Chart row={r} points={frame?.chart??[]}/><Decision row={r}/>
          <Incidents items={incidents} open={open} all={()=>nav(2)}/><Sources row={r} linked={!!frame?.has_controller}/>
        </div>}
        {page===1 && supervised && location.port!=="8139" && <FaultLab frame={frame}/>}
        {(page===0 || page===1) && frame?.has_controller && <Controller frame={frame}/>}
        {page===1 && supervised && <Incidents items={incidents} open={open}/>}
        {page===1 && !supervised && <div className="lab">{["Frozen capture","Total silence"].map((name,i)=>{
          const capture=incidents.find(c=>c.name===name && c.recovered)
          return <section key={name} className="panel info"><h2>{i?<Unplug/>:<SquareStack/>}{name}</h2>
            <p>{i?"Both source processes pause. See when the QNX timer locks each policy.":
              "One sample repeats while heartbeat messages continue. Compare the policies at the instant B withdraws permission."}</p>
            <button className="primary" disabled={!capture} onClick={()=>capture && open(capture)}>
              <Play/>{capture?"Review capture":"Waiting for recovery"}</button>
          </section>
        })}</div>}
        {page===2 && <Incidents items={incidents} open={open}/>}
        {page===3 && <><Mission frame={frame}/><Diagnostics frame={frame}/></>}
        {page===4 && <section className="panel info about"><h2><BookOpen/>SafeCell 0.4.0 · Native QNX simulation</h2>
          <p>What happens when a sensor process is alive, but its data is dead?</p>
          <p>SafeCell is a workshop training demonstrator for the QNX Global Hackathon 2026. The supervisor, IPC and timer run inside QNX. Only policy B controls the simulated permit.</p>
          <p>Replay never controls the QNX supervisor. Only the supervised simulator profile lets a live camera withdraw permission. Never use this educational prototype to protect people or operate machinery.</p>
          <p>Camera replay uses the OpenCV Zoo palm detection example and MediaPipe palm and hand models under Apache 2.0. The first aid guide uses local topic retrieval and offline narration. It cannot diagnose injuries or dispatch an ambulance.</p>
          <a href="https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/palm_detection_mediapipe">OpenCV Zoo <ArrowUpRight/></a>
          <p>Copyright © 2026 SafeCell contributors · MIT License</p>
          <a href="https://github.com/JosMart04/safecell">Source code <ArrowUpRight/></a>
          <a href="https://github.com/JosMart04/safecell/blob/main/LICENSE">MIT License <ArrowUpRight/></a>
          <a href="/notices.txt">Third-party notices <ArrowUpRight/></a>
        </section>}
      </>}
      </>}
      <footer><span><MonitorCheck/>{supervised?"Manual recovery":"Read-only supervision"}</span><span>No physical outputs</span>
        <span>{!frame?.connected && frame?.last_ms ? "Last update at "+clock(frame.last_ms)+" uptime" : "SafeCell · v0.4.0"}</span></footer>
    </main>
  </>
}

createRoot(document.getElementById("root")!).render(<App/>)
