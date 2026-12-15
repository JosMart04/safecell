import {useState} from "react"
import {Cpu, LockKeyhole, Play, RotateCcw, ShieldCheck, ScanLine} from "lucide-react"
import type {Frame} from "./data"
import type {Result} from "./Workcell"

export function Supervision({frame, owner, camera, result}:{
  frame:Frame, owner:string, camera:boolean, result:Result|null
}) {
  const r=frame.current, board=frame.controller
  const context=r && frame.primary_camera && r.vision!=="STALE" && r.vision!=="WAITING"
    ? (owner && result?.context || frame.fusion) : null
  const [sending,send]=useState("")
  const [error,report]=useState("")
  const ready=r?.b==="READY", running=r?.b==="RUNNING"
  const tracked=r?.vision==="TRACKED" && result?.vision==="HAND TRACKED" && result.quality==="VISIBLE"
  const check=!!r?.response && !["IDLE","CLOSED"].includes(r.response)
  const retired=!!r?.lost || (r?.reason==="SESSION" && r.sample==null)
  const restoring=!!frame.relinking
  const fresh=!!board && !!r && r.sample!==null && r.sample<r.limit && !retired && !restoring
  const canAct=!check && !!owner && !!camera && !!board && tracked && !sending && fresh && !frame.lab_running
  const canRestore=retired && !!board && !check && !restoring && r?.b==="LOCKED" && r.permit===0 && board.logical_output===0 &&
    board.origin==="SIMULATION" && !sending && !frame.lab_running && location.port!=="8139"
  async function restore(){
    if(!r || !canRestore)return
    send("LINK");report("")
    try{
      const res=await fetch("/api/v1/simulator/relink/"+r.generation,{method:"POST",headers:{"X-SafeCell-Relink":"simulation"}})
      if(!res.ok)throw Error()
    }catch{report("Waiting for a fresh controller acknowledgement. Retry on the laptop if the link remains unavailable.")}
    finally{send("")}
  }
  const risk:Record<string,string>={PAUSED_REACH:"Feed paused while the hand kept approaching",REVERSAL_REACH:"Rapid feed reversal while the hand kept approaching"}
  const incident=frame.incidents?.[0]
  const earlyEntry=r?.first==="ZONE_ENTRY" && incident?.previous_b==="READY" && incident.session===r.session
  const why=earlyEntry?"Red crossed before Start. The session was READY. No injury check opened.":
    r?.first==="VISION_LOST"?"Tracking expired before a confirmed crossing. Keep the full hand visible and move more slowly.":
    r?.first && risk[r.first]?"Preventive stop before entry. For the injury drill, disable predictive stop while locked.":""
  const reason=r?.first && risk[r.first]?risk[r.first]:r?.first==="ZONE_ENTRY"?"Hand entered the red zone":
    r?.first==="VISION_LOST"?"Hand tracking was lost":r?.reason.replaceAll("_"," ")
  const step=!r || !board?"Waiting for QNX and the ESP32 simulator.":
    frame.lab_running?"A separate QNX experiment is running. Camera controls will return when it finishes.":
    check?"Finish the response check before resetting the session.":
    restoring?"Reconnecting the controller. Output stays off. Wait for fresh hand tracking.":
    retired?frame.relink_failed?"Recovery paused. Retry Reconnect simulator on the laptop. The output remains off.":
      "The controller link expired. SafeCell will reconnect the simulator and keep the output off.":
    !fresh?"Waiting for a fresh controller sample. The last grant cannot be reused.":
    !owner && frame.primary_camera?"Supervision is active on the "+(frame.primary_camera==="phone"?"USB phone":"laptop")+". Use Reset and Start there. Stop that camera to switch.":
    camera && result?.state==="ADVISORY"?"This camera is advisory. Select Use for supervision to take control.":
    !camera?"Enable the camera and show an open hand outside both the red and yellow areas.":
    !owner?"Connecting to the camera stream…":
    running?"Injury drill active. Keep your hand in view and slowly cross the virtual red area.":
    !tracked?r.vision==="ENTRY"||r.vision==="WARNING"?"Move both hands out of red and yellow. Keep a hand visible.":
      "Show a hand outside the yellow band. Wait for HAND TRACKED on the supervising camera.":
    ready?"Reset accepted. Press Start and wait for RUNNING before crossing.":
    "Hand tracked. Select Reset, then Start. Keep your hand in view."
  async function operate(action:"RESET"|"START"){
    if(!canAct || !r)return
    report("");send(action)
    try {
      const response=await fetch("/api/v1/supervised/"+action+"/"+r.generation,{
        method:"POST",headers:{"X-SafeCell-Owner":owner}})
      if(!response.ok)throw Error()
    }catch{report("Check the latest QNX state and hand tracking before trying again.")}
    finally{send("")}
  }
  return <div className="work-right guard-stack">
    {frame.pattern && risk[frame.pattern] && <div role="alert" className="guard-cause">{risk[frame.pattern]} · Withdraw and review the projected path.</div>}
    <section className="panel">
      <div className="heading"><h2><ShieldCheck/>QNX supervisor</h2><span className="origin">Policy B</span></div>
      <div className={"verdict "+(running?"mint":ready?"amber":"red")}>
        <div className="large-icon">{running?<ShieldCheck/>:<LockKeyhole/>}</div>
        <div><small>SESSION</small><strong>{r?.b??"UNKNOWN"}</strong></div>
        <div className="permit"><small>QNX PERMIT</small><strong>{r?.permit??"—"}</strong></div>
      </div>
      {r?.b==="LOCKED" && r.reason!=="BOOT" && <p role="alert" className="guard-cause">First cause · {reason}</p>}
      {!check && r?.b==="LOCKED" && why && <p className="drill-reason">{why}</p>}
      <p className="explain" aria-live="polite">{step}</p>
      {retired && frame.relink_failed && location.port!=="8139" && <button className="secondary" disabled={!canRestore} onClick={()=>void restore()}>
        {sending==="LINK"?"Verifying new session…":"Reconnect simulator"}</button>}
      <div className="gate-list" aria-label="Reset and Start requirements">
        {[[fresh,"Controller"],[!!owner,"Camera owner"],[tracked,"Hand tracked"],[!!r&&!check,"Check closed"]].map(([ok,label])=>
          <span key={String(label)} className={ok?"mint":"amber"}>{ok?"✓":"○"} {label}</span>)}
      </div>
      <div className="guard-actions">
        <button className="primary" disabled={!canAct || r?.b!=="LOCKED"} onClick={()=>void operate("RESET")}><RotateCcw/>{sending==="RESET"?"Resetting…":"Reset"}</button>
        <button className="primary" disabled={!canAct || !ready} onClick={()=>void operate("START")}><Play/>{sending==="START"?"Starting…":"Start"}</button>
      </div>
      <div className={"drill-step "+(running?"mint":"amber")} role="status">
        {check?"Response open · Finish above":!fresh?frame.relink_failed?"Controller · Retry connection":"Controller · Waiting for valid samples":running?"3 / 3 · RUNNING · Entry check enabled":ready?"2 / 3 · Press Start · Wait for RUNNING":"1 / 3 · Reset with a hand in view"}
      </div>
      {error && (!fresh || !error.startsWith("Waiting for a fresh")) && <p className="amber" role="alert">{error}</p>}
    </section>
    <section className="panel">
      <div className="heading"><h2><Cpu/>ESP32 simulator</h2>
        <strong className={"guard-output "+(board?.logical_output?"mint":"muted")}>
          <i className="dot"/>OUTPUT {board?(board.logical_output?"ON":"OFF"):"UNKNOWN"}</strong></div>
      <div className="guard-readings">
        <div><small>Controller</small><b>{board?.state??"Unknown"}</b></div>
        <div><small>Board ACK</small><b>{board?.ack?"#"+board.ack:"—"}</b></div>
        <div><small>Alarm indicator</small><b className={board?.alarm?"amber":""}>{board?.alarm==null?"Unknown":board.alarm?"ON":"OFF"}</b></div>
        <div><small>Vision input</small><b>{r?.vision??"Unknown"}</b></div>
      </div>
    </section>
    {context && <section className="panel fusion-context">
      <div className="heading"><h2><ScanLine/>QNX fusion</h2><span className="origin">{owner && result?.predictive?"Predictive demo":"Context"}</span></div>
      <strong className={context.activity==="INSUFFICIENT CONTEXT"?"muted":"mint"}>{context.activity}</strong>
      <p>{context.mouse_gap_ms<0?"Mouse unavailable":"Mouse receipt gap · "+context.mouse_gap_ms+" ms"}
        {context.dwell_ms>0?" · Near zone "+(context.dwell_ms/1000).toFixed(1)+" s":""}</p>
      <strong className={context.views.includes("DISAGREEMENT")?"amber":""}>{context.views}</strong>
      <p>{context.view_gap_ms>=0?"View receipt gap · "+context.view_gap_ms+" ms":"Only the primary view supervises."}</p>
    </section>}
    <section className="panel guard-guide">
      <h2><ScanLine/>Try a crossing</h2>
      <p>On the supervised camera, <b className="amber">yellow</b> warns and <b className="red">red</b> withdraws the permit. If tracking expires, QNX locks the session too.</p>
      <p>Close the injury check if prompted. Move back into view and select Reset, then Start. Returning your hand alone cannot restart the simulator.</p>
    </section>
  </div>
}
