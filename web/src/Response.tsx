import {useEffect,useRef,useState} from "react"
import type {Frame} from "./data"

const channels:Record<string,string>={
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
  const phase=r?.response
  const check=phase==="CHECK", escalated=phase==="HELP"||phase==="NO_REPLY"
  const channel=frame.contact??"DISARMED"
  const [pending,send]=useState(false),[error,note]=useState("")
  const [muted,mute]=useState(location.port==="8139"),[silent,setSilent]=useState(false),[speaking,speak]=useState(false)
  const [answering,answer]=useState(false)
  const panel=useRef<HTMLElement>(null)
  const phone=location.port==="8139"
  const prompt=channel==="CONFIRM" && phase==="HELP" && !!frame.contact_challenge
  const audio=useRef<HTMLAudioElement>(null)
  const last=useRef("")
  const cue=check?"check":escalated?"assist":""
  useEffect(()=>{
    if(!cue && !prompt)return
    const el=panel.current, box=el?.getBoundingClientRect()
    if(box && (box.top<0 || box.bottom>innerHeight))el?.scrollIntoView({block:"center"})
  },[cue,prompt,r?.response_id])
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
    if(action==="HELP" && !window.confirm(channel==="PREPARED"?"Open the help exercise? Confirm any real private call separately on the laptop dashboard.":channel==="ARMED"?
      "Request help and allow one real private call to the preselected volunteer?":
      "Start the local help exercise and voice guide? No call is authorized by this button."))return
    send(true);note("")
    try{
      const res=await fetch("/api/v1/supervised/"+action+"/"+r.generation,
        {method:"POST",headers:{"X-SafeCell-Response":"exercise"}})
      if(!res.ok)throw Error()
    }catch{note("Request unconfirmed. Check QNX. For a real emergency, use another phone now.")}
    finally{send(false)}
  }
  return <section ref={panel} className={"response-card"+(cue?" active":"")} aria-label="Response exercise">
    <audio ref={audio} preload="none" onPlaying={()=>speak(true)} onPause={()=>speak(false)} onEnded={()=>speak(false)}/>
    <div aria-live="polite"><b>{!r?"Response status unknown":check?"Exercise stopped · Are you injured?":
      phase==="NO_REPLY"?"No response · Seek help nearby":escalated?"Help requested · Exercise locked":"Response drill"}</b>
      {check&&r&&<strong className="amber"> · {Math.max(0,Math.ceil(((r.deadline??0)-r.ms)/1000))} s</strong>}
      <p>{!r?"QNX unavailable. Use the first aid guide or a phone directly.":channels[channel]}</p>
      {cue&&<p>QNX incident #{r?.response_id} · {check?"Timeout prompts local assistance only. ":""}No emergency call was made. In a real emergency in Lima, call 106 immediately. If service or credit is unavailable, ask someone nearby to call.</p>}
      {phase==="NO_REPLY"&&<p>To request a private test, close this check, then select Request help.</p>}
      {phase==="HELP"&&channel==="DISARMED"&&<p>Help is active locally. No test phone is ready for this incident.</p>}
      {silent&&cue&&<p>Voice unavailable or blocked. Read the prompt or replay it.</p>}
      {error&&<p role="alert">{error}</p>}
    </div>
    {prompt && <div className="call-choice" role="group" aria-label="Private call confirmation">
      <b>{phone?"Confirm on the laptop":"Confirm one private call"} · {frame.contact_seconds} s</b>
      {!phone&&<>
        <button className="secondary" disabled={answering} onClick={()=>void decide("cancel")}>Cancel call</button>
        <button className="primary" disabled={answering} onClick={()=>void decide("approve")}>Confirm real test call</button>
      </>}
    </div>}
    <div className="response-actions">
      {cue && !prompt && <button className="secondary" disabled={pending} onClick={()=>void respond("CHECK_OK")}>{check?"I'm OK":"Close check"}</button>}
      {!escalated && <button className="primary" disabled={pending||!r||frame.lab_running} onClick={()=>void respond("HELP")}>
        {channel==="PREPARED"?"Request help · test phone":channel==="ARMED"?"Help + private call":channel==="DRILL_READY"?"Request help · simulation":"Request local help"}</button>}
      {cue&&<><button className="secondary" onClick={guide}>First aid guide</button>
        {!reading&&<button className="link" onClick={()=>{if(!muted&&!silent&&!audio.current?.paused){mute(true)}else{mute(false);play()}}}>
          {speaking?"Mute voice":"Replay voice"}</button>}</>}
    </div>
  </section>
}
