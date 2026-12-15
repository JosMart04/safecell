import {useEffect, useState} from "react"
import {Activity, ShieldCheck, Play, ArrowRight, FlaskConical, Radio, LoaderCircle} from "lucide-react"
import {clock, count, type Frame} from "./data"
import "./mission.css"

export function Mission({frame}:{frame:Frame|null}) {
  const r=frame?.current, board=frame?.controller
  const roles=[
    ["sc-supervisor","sc_supervisor_t__run","Permit B"],
    frame?.has_controller?["sc-link","sc_link_t","Sample"]:["sc-acq","sc_acq_t","Sample"],
    ["sc-heartbeat","sc_heartbeat_t","Heartbeat"],
    ["sc-fusion","sc_guard_t","Observation"],
    ["sc-ctl","sc_operator_t","Command"],
    ["sc-recorder","sc_recorder_t","History"],
    ["Status reader","observe","Status"]
  ]
  const stats = [
    ["IPC requests",r?.requests],["Timer pulses",r?.ticks],["Heartbeats",r?.heartbeats],
    ["Vision messages",r?.observations],["Rejected samples",r?.rejected],["Disconnect pulses",r?.detachments]
  ] as const
  return <div className="mission">
    <section className="panel mission-flow" aria-label="Live data path">
      <div><small>INPUT · {frame?.has_controller?"UART":"IPC"}</small><b>{r?"Sample #"+count(r.seq):"Unknown"}</b>
        <span>Age {r?.sample==null?"—":r.sample+" ms"} · Limit {r?.limit??"—"} ms</span></div>
      <ArrowRight/>
      <div><small>QNX · SHADOW A</small><b>{r?.a??"Unknown"}</b>
        <span>Heartbeat {r?.heartbeat==null?"—":r.heartbeat+" ms ago"}</span></div>
      <ArrowRight/>
      <div><small>QNX · AUTHORITY B</small><b className={r?.permit?"mint":"amber"}>{r?.b??"Unknown"} · {r?.permit??"—"}</b>
        <span>First cause · {r?.first??"—"}</span></div>
      <ArrowRight/>
      <div><small>{board?.origin==="SIMULATION"?"SIMULATED ESP32":"CONTROLLER"}</small>
        <b>{board?"Output "+(board.logical_output?"ON":"OFF"):"Unknown"}</b>
        <span>{board?.state??"No feedback"} · ACK {board?.ack?"#"+board.ack:"—"}</span></div>
    </section>
    <div className="mission-stats">{stats.map(([label,value])=><div key={label}>
      <b>{value==null?"—":count(value)}</b><span>{label}</span></div>)}</div>
    <div className="mission-duo">
      <section className="panel">
        <h2><ShieldCheck/>Native processes &amp; roles</h2>
        <p className="mission-caption">Last accepted sender by role. QNX reports message priorities and the supervisor’s launch priority. IDs can outlive a connection.</p>
        <div className="mission-list"><table><thead><tr><th>Client / policy</th><th>Access</th><th>PID</th><th>Priority</th></tr></thead>
          <tbody>{roles.map(([name,type,role],i)=>{
            const sender=r?.senders?.[i]
            if(i===3 && frame?.profile!=="SUPERVISED")return null
            return <tr key={name}><td>{name}<code>{type}</code></td><td>{role}</td>
              <td>{sender?.[0]||"—"}</td><td>{sender?.[1]||"—"}</td></tr>
          })}</tbody></table></div>
        <p className="mission-caption">Policy denials {r?.denied??"—"} · Malformed requests {r?.malformed??"—"} · Source losses {r?.disconnects??"—"}</p>
      </section>
      <section className="panel">
        <h2><Activity/>Decision timeline</h2>
        <p className="mission-caption">Latest state changes from the recorder. Each row identifies the event that captured the change. Times use guest uptime.</p>
        {r && frame?.timeline?.map(item=><div className="mission-event" key={item.id}>
          <code>{clock(item.ms)}<small>#{item.id}</small></code>
          <div><b>{item.event}</b><span>{item.trigger} · {item.vision}</span></div>
          <div><b className={item.permit?"mint":"amber"}>{item.b} / {item.permit}</b><span>{item.reason}</span></div>
        </div>)}
        {!r && <p className="mission-caption">No current guest evidence.</p>}
        {r && frame?.fusion && <p className="mission-caption">Advisory · {frame.fusion.activity} · {frame.fusion.views}</p>}
      </section>
    </div>
  </div>
}

type Experiment = { id:string, title:string, expected:string, verdict:string, observed?:string }
type Lab = {running:string|null,cases:Experiment[]}

export function FaultLab({frame}:{frame:Frame|null}) {
  const [lab,setLab]=useState<Lab|null>(null)
  const [notice,setNotice]=useState("")
  const [sending,setSending]=useState(false)
  useEffect(()=>{
    let closed=false, timer=0
    async function poll(){
      try {
        const response=await fetch("/api/v1/lab",{cache:"no-store",signal:AbortSignal.timeout(4000)})
        if(!response.ok)throw Error()
        const next:Lab=await response.json()
        if(!closed)setLab(next)
      } catch {if(!closed)setLab(null)}
      if(!closed)timer=window.setTimeout(poll,800)
    }
    void poll()
    return ()=>{closed=true;clearTimeout(timer)}
  },[])
  const idle=frame?.current?.b==="LOCKED" && !frame.primary_camera &&
    frame.controller?.origin==="SIMULATION" && frame.controller.logical_output===0
  const busy=!!lab?.running || sending
  async function run(key:string){
    if(!idle || !lab || busy)return
    setSending(true);setNotice("")
    try {
      const result=await fetch("/api/v1/lab/"+key,{method:"POST",headers:{"X-SafeCell-Lab":"simulation"}})
      if(!result.ok)throw Error()
      setLab({...lab,running:key})
    }catch {setNotice("Close both camera streams and check the simulator before retrying.")}
    finally{setSending(false)}
  }
  const passed=lab?.cases.filter(x=>x.verdict==="PASS").length??0
  return <section className="fault-console">
    <div className="panel fault-toolbar">
      <div><h2><FlaskConical/>Isolated experiments <span className="mint">{passed} / {lab?.cases.length??12} passed</span></h2>
        <p role="status">{!lab?"Waiting for the local test runner…":busy?"Lab running. Camera controls resume when the test guest closes.":
          !idle?"Stop both cameras and wait for the supervised simulator to lock before testing.":
          "Synthetic inputs only. The suite boots two guests in sequence. Results last until the dashboard restarts."}</p>
        {notice && <p className="amber" role="alert">{notice}</p>}
      </div>
      <button className="primary" disabled={!idle||busy||!lab} onClick={()=>void run("all")}>
        {busy?<LoaderCircle className="spin"/>:<Play/>}{busy?"Testing…":"Run all"}</button>
    </div>
    <div className="fault-cards">{lab?.cases.map((test,i)=>
      <article key={test.id} className={"panel fault-card "+test.verdict.toLowerCase()}>
        <div className="heading"><span>TEST {String(i+1).padStart(2,"0")} · {["camera","reach","reversal","control","response"].includes(test.id)?"SUPERVISED":"REFERENCE"}</span>
          <b>{test.verdict}</b></div>
        <h2>{test.title}</h2>
        <p>{test.expected}</p>
        {test.observed && <p className="fault-observed"><Radio/>{test.observed}</p>}
        <button className="secondary" aria-label={test.title} disabled={!idle||busy} onClick={()=>void run(test.id)}>
          <Play/>Run test</button>
      </article>)}</div>
  </section>
}
