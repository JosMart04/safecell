import {useEffect,useRef,useState} from "react"
import type {Frame} from "./data"

const channels:Record<string,string>={
  DISARMED:"No private phone armed · local guide available",
  PREPARED:"Private test ready · Windows will ask before calling",
  CONFIRM:"Confirm the test call in Windows within 45 seconds. Keep this check open.",
  CANCELLED:"Private call cancelled · no retry",
  ARMED:"Real private test call armed · confirmation required",
  DRILL_READY:"Private phone simulation ready",
  REQUEST_SENT:"Android accepted the request · ringing and answer unverified",
  UNAVAILABLE:"Phone unavailable · ask a nearby person for help",
  SIMULATED:"Simulated contact · no call placed"
}
export function ResponsePanel({frame,guide,reading}:{frame:Frame,guide:()=>void,reading:boolean}){
  const r=frame.current
  const phase=r?.response
  const check=phase==="CHECK", escalated=phase==="HELP"||phase==="NO_REPLY"
  const channel=frame.contact??"DISARMED"
  const [pending,send]=useState(false),[error,note]=useState("")
  const [muted,mute]=useState(location.port==="8139"),[silent,setSilent]=useState(false),[speaking,speak]=useState(false)
  const audio=useRef<HTMLAudioElement>(null)
  const last=useRef("")
  const cue=check?"check":escalated?"assist":""
  function play(){
    const a=audio.current
    if(!a || !cue)return
    setSilent(false)
    a.src="/audio/"+cue+".wav"
    a.play().catch(()=>setSilent(true))
  }
  useEffect(()=>{
    const key=[frame.run_id,r?.response_id,cue].join("/")
    if(!cue||muted||reading){audio.current?.pause();return}
    if(last.current!==key){
      last.current=key
      play()
    }
  },[frame.run_id,r?.response_id,cue,muted,reading])
  async function respond(action:"CHECK_OK"|"HELP"){
    if(!r||pending)return
    if(action==="HELP" && !window.confirm(channel==="PREPARED"?"Request help in the exercise and show a separate Windows confirmation for one real private call?":channel==="ARMED"?
      "Request help and allow one real private call to the preselected volunteer?":
      "Request help in the exercise? A separately armed private phone may call the test contact. Emergency services will not be contacted."))return
    send(true);note("")
    try{
      const res=await fetch("/api/v1/supervised/"+action+"/"+r.generation,
        {method:"POST",headers:{"X-SafeCell-Response":"exercise"}})
      if(!res.ok)throw Error()
    }catch{note("Request unconfirmed. Check QNX. For a real emergency, use another phone now.")}
    finally{send(false)}
  }
  return <section className={"response-card"+(cue?" active":"")} aria-label="Response exercise">
    <audio ref={audio} preload="none" onPlaying={()=>speak(true)} onPause={()=>speak(false)} onEnded={()=>speak(false)}/>
    <div aria-live="polite"><b>{!r?"Response status unknown":check?"Exercise stopped · Are you injured?":
      phase==="NO_REPLY"?"No response · Seek help nearby":escalated?"Help requested · Exercise locked":"Response drill"}</b>
      {check&&r&&<strong className="amber"> · {Math.max(0,Math.ceil(((r.deadline??0)-r.ms)/1000))} s</strong>}
      <p>{!r?"QNX unavailable. Use the first aid guide or a phone directly.":channels[channel]}</p>
      {cue&&<p>QNX incident #{r?.response_id} · {check?"Timeout prompts local assistance only. ":""}No emergency call was made. In a real emergency in Lima, call 106 immediately. If service or credit is unavailable, ask someone nearby to call.</p>}
      {silent&&cue&&<p>Voice unavailable or blocked. Read the prompt or replay it.</p>}
      {error&&<p role="alert">{error}</p>}
    </div>
    <div className="response-actions">
      {cue && <button className="secondary" disabled={pending} onClick={()=>void respond("CHECK_OK")}>{check?"I'm OK":"Close check"}</button>}
      {!escalated && <button className="primary" disabled={pending||!r||frame.lab_running} onClick={()=>void respond("HELP")}>
        {channel==="PREPARED"?"Request help · test phone":channel==="ARMED"?"Help + private call":"Request help"}</button>}
      {cue&&<><button className="secondary" onClick={guide}>First aid guide</button>
        {!reading&&<button className="link" onClick={()=>{if(!muted&&!silent&&!audio.current?.paused){mute(true)}else{mute(false);play()}}}>
          {speaking?"Mute voice":"Replay voice"}</button>}</>}
    </div>
  </section>
}
