import {useEffect,useRef,useState} from "react"
import topics from "./guide.json"
import {sequence,useResponseVoice} from "./useResponseVoice"
import {sources} from "./assistance"
import {EmergencyOverlay} from "./EmergencyOverlay"
import type {Frame,Row} from "./data"

const isOpen=(r:Row)=>["CHECK","HELP","NO_REPLY"].includes(r.response??"")
// The same reviewed, cited text drives the captions and the local audio.
const channels:Record<string,string>={
  AUTO_READY:"Automatic private call · After a red crossing, call on request or after 10 seconds without a reply.",
  LINK_WAIT:"Private calls paused · Waiting for the simulator to reconnect. No previous incident will be dialed.",
  USB_WAIT:"Paired USB phone unavailable · Reconnect and authorize the phone before a new exercise.",
  WAIT_CLOSED:"Waiting for a fresh exercise · Close the current check and return to LOCKED. No delayed call.",
  AUTO_SIM:"Automatic drill · Calls are simulated.",
  COOLDOWN:"Call cooldown · No redial. Wait for Automatic private call before a new exercise.",
  ALREADY_HANDLED:"This incident has already been handled. No retry.",
  DISARMED:"Local guide only · Private call unavailable",
  PREPARED:"Private test ready · Confirm the real call here after requesting help.",
  CONFIRM:"One real call to the selected private volunteer. Confirm only with their consent, an unlocked USB phone and acceptance of possible charges.",
  EXPIRED:"Confirmation expired. No call authorized. Close this check and request help again.",
  DIALING:"Requesting a private call on the USB phone. Check the phone for prompts.",
  CANCELLED:"Private call cancelled · no retry",
  ARMED:"Real private test call armed · confirmation required",
  DRILL_READY:"Private phone simulation ready",
  REQUEST_SENT:"Android accepted the request · ringing and answer unverified",
  UNAVAILABLE:"Phone unavailable · ask a nearby person for help",
  SIMULATED:"Simulated contact · no call placed"
}
export function ResponsePanel({frame,guide,reading}:{frame:Frame,guide:()=>void,reading:boolean}){
  const r=frame.current
  // A dropped link must not take the first aid steps away. Keep the last open response for
  // reading only, until QNX reports again or the run changes. Actions still need a live row.
  const held=useRef<{run:string,row:Row}|null>(null)
  if(r)held.current=isOpen(r)?{run:frame.run_id,row:r}:null
  const row=r??(held.current?.run===frame.run_id?held.current.row:null)
  const phase=row?.response
  const check=phase==="CHECK", escalated=phase==="HELP"||phase==="NO_REPLY"
  const channel=frame.contact??"DISARMED"
  const auto=!!frame.contact_challenge && channel!=="CONFIRM"
  const instant=channel==="AUTO_READY" && !escalated && (check || location.port==="8098")
  const [pending,send]=useState(false),[error,note]=useState("")
  const [answering,answer]=useState(false)
  const panel=useRef<HTMLElement>(null)
  const phone=location.port==="8139"
  const prompt=channel==="CONFIRM" && phase==="HELP" && !!frame.contact_challenge
  const cue=check||escalated
  const incident=cue?frame.run_id+"/"+row?.response_id:""
  const {audio,index,state,active,toggle,select}=useResponseVoice(incident,reading,phone)
  // Minimizing applies to one incident. It never answers the check.
  const [hidden,hide]=useState("")
  const overlay=cue && !reading && hidden!==incident
  const reopen=useRef<HTMLButtonElement>(null)
  useEffect(()=>{if(hidden)reopen.current?.focus({preventScroll:true})},[hidden])
  function review(){
    hide(incident)
    requestAnimationFrame(()=>document.querySelector(".incident-media")?.scrollIntoView({block:"center"}))
  }
  const topic=sequence[index]
  const caption=topics[topic]
  useEffect(()=>{
    if(overlay || (!cue && !prompt))return
    const el=panel.current, box=el?.getBoundingClientRect()
    if(box && (box.top<0 || box.bottom>innerHeight))el?.scrollIntoView({block:"center"})
  },[overlay,cue,prompt,row?.response_id])
  async function decide(choice:"approve"|"cancel"){
    if(!r||!prompt||!frame.contact_challenge||answering||phone)return
    answer(true);note("")
    try{
      const res=await fetch("/api/v1/private-test/"+r.response_id+"/"+choice,
        {method:"POST",headers:{"X-SafeCell-Test":frame.contact_challenge}})
      if(!res.ok)throw Error()
    }catch{note("Confirmation unverified. Check the current incident and phone before continuing.")}
    finally{answer(false)}
  }
  async function stopAuto(){
    if(!auto||!frame.contact_challenge||phone)return
    send(true)
    try{
      const res=await fetch("/api/v1/private-test/0/stop",{method:"POST",headers:{"X-SafeCell-Test":frame.contact_challenge}})
      if(!res.ok)throw Error()
    }catch{note("Stop unverified. Check the Windows adapter.")}
    finally{send(false)}
  }
  async function respond(action:"CHECK_OK"|"HELP"){
    if(!r||pending)return
    if(action==="HELP" && !instant && !(check&&channel==="AUTO_SIM") && !window.confirm(channel==="PREPARED"?"Open the help exercise? Confirm any real private call separately on the laptop dashboard.":channel==="ARMED"?
      "Request help and allow one real private call to the preselected volunteer?":
      "Start the local help exercise and voice guide? No call is authorized by this button."))return
    send(true);note("")
    try{
      const res=await fetch("/api/v1/supervised/"+action+"/"+r.generation,
        {method:"POST",headers:{"X-SafeCell-Response":"exercise","X-SafeCell-Call":instant?"auto":"local"}})
      if(!res.ok)throw Error()
    }catch{note("Request unconfirmed. Check QNX. For a real emergency, use another phone now.")}
    finally{send(false)}
  }
  const asking=check && (instant||channel==="AUTO_SIM")
  const message=!r?"QNX unavailable. Use the first aid guide or a phone directly.":!asking?channels[channel]:
    instant?"No call yet. Choose I’m OK to cancel, or Yes to call now. No reply starts the call when QNX reaches zero.":
    "Simulation only. Choose I’m OK to cancel, or Yes to simulate a call."
  const choice=prompt && <div className="call-choice" role="group" aria-label="Private call confirmation">
    <b>{phone?"Confirm on the laptop":"Confirm one private call"} · {frame.contact_seconds} s</b>
    {!phone&&<>
      <button className="secondary" disabled={answering} onClick={()=>void decide("cancel")}>Cancel call</button>
      <button className="primary" disabled={answering} onClick={()=>void decide("approve")}>Confirm real test call</button>
    </>}
  </div>
  const actions=<>
    {cue && !prompt && <button className="secondary answer" disabled={pending||!r} onClick={()=>void respond("CHECK_OK")}>{check?"I'm OK":"Close check"}</button>}
    {!escalated && !(check&&channel==="COOLDOWN") && <button className="primary help" disabled={pending||!r||frame.lab_running} onClick={()=>void respond("HELP")}>
      {instant?(check?"Yes, call now":"Call private contact now"):check&&channel==="AUTO_SIM"?"Yes, simulate call":channel==="PREPARED"?"Request help · test phone":channel==="ARMED"?"Help + private call":channel==="DRILL_READY"?"Request help · simulation":"Request local help"}</button>}
    {cue&&<button className="secondary" onClick={guide}>First aid guide</button>}
    {auto&&!phone&&<button className="secondary" disabled={pending} onClick={()=>void stopAuto()}>Stop auto calls</button>}
  </>
  return <>{overlay && row && <EmergencyOverlay frame={frame} row={row} live={!!r} channel={channel} message={message}
      error={error} actions={actions} prompt={choice} voice={{audio,index,state,active,toggle,select}}
      minimize={()=>hide(incident)} review={review}/>}
  <section ref={panel} className={"response-card"+(cue?" active":"")} aria-label="Response exercise">
    <audio ref={audio} preload="auto" src="/audio/help-safety.wav"/>
    {overlay?<p>Response screen open · QNX incident #{row?.response_id}</p>:<>
    <div aria-live="polite"><b>{!r?"Response status unknown":check?"Exercise stopped · Are you injured?":
      phase==="NO_REPLY"?"No reply · First aid guide":escalated?"Help requested · Exercise locked":
      phase==="CLOSED"&&r.b==="LOCKED"?"Check closed · Still locked":"Response drill"}</b>
      {check&&r&&<strong className="amber"> · {Math.max(0,Math.ceil(((r.deadline??0)-r.ms)/1000))} s</strong>}
      <p className={asking?"call-wait":undefined}>{message}</p>
      {cue&&<p>QNX incident #{row?.response_id} · Training contact only. For a real emergency in Lima, call SAMU 106 immediately.</p>}
      {channel==="AUTO_READY" && <p>Private test · {frame.contact_seconds?Math.ceil(frame.contact_seconds/60)+" min left":"Enabled for this dashboard"}</p>}
      {state==="elsewhere" && cue && <p>Voice reserved by another tab. Close the other tab and replay here if needed.</p>}
      {state==="pause" && cue && <p>Next step in a moment · Select a step to skip the pause.</p>}
      {state==="blocked"&&cue&&<p>Voice unavailable or blocked. Read the prompt or replay it.</p>}
      {error&&<p role="alert">{error}</p>}
    </div>
    {cue && !reading && <div className="response-steps">
      <strong>{index+1} / {sequence.length} · {caption.title}</strong>
      <p>{caption.text}</p>
      <div>{caption.refs.map(id=><a key={id} target="_blank" rel="noreferrer" href={sources[id][1]}>{sources[id][0]}</a>)}</div>
      <div>{sequence.map((key,i)=><button key={key} aria-pressed={index===i} onClick={()=>select(i)}>{["Safety","Bleeding","Detached part","Support"][i]}</button>)}</div>
    </div>}
    {choice}
    <div className="response-actions">
      {cue&&!reading&&<button ref={reopen} className="secondary" onClick={()=>hide("")}>Open response screen</button>}
      {actions}
      {cue&&!reading&&<button className="link" onClick={toggle}>{active?"Mute voice":"Replay voice"}</button>}
    </div></>}
  </section></>
}
