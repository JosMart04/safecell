import {useEffect,useRef,useState} from "react"
import topics from "./guide.json"
import {sources,type Topic} from "./assistance"
import type {Frame} from "./data"

// The same reviewed, cited text drives the captions and the local audio.
const sequence:Topic[]=["safety","bleeding","part","support"]
const channels:Record<string,string>={
  AUTO_READY:"Automatic private call · After a red crossing, call on request or after 10 seconds without a reply.",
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
  const phase=r?.response
  const check=phase==="CHECK", escalated=phase==="HELP"||phase==="NO_REPLY"
  const channel=frame.contact??"DISARMED"
  const auto=!!frame.contact_challenge && channel!=="CONFIRM"
  const instant=channel==="AUTO_READY" && !escalated && (check || location.port==="8098")
  const [pending,send]=useState(false),[error,note]=useState("")
  const [muted,mute]=useState(location.port==="8139"),[silent,setSilent]=useState(false),[speaking,speak]=useState(false)
  const [answering,answer]=useState(false)
  const panel=useRef<HTMLElement>(null)
  const phone=location.port==="8139"
  const prompt=channel==="CONFIRM" && phase==="HELP" && !!frame.contact_challenge
  const audio=useRef<HTMLAudioElement>(null)
  const [index,step]=useState(0)
  const [finished,finish]=useState(false)
  const cue=check||escalated
  const incident=cue?frame.run_id+"/"+r?.response_id:""
  const topic=sequence[index]
  const caption=topics[topic]
  const request=useRef(0)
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
  function halt(){
    request.current++
    audio.current?.pause()
    window.speechSynthesis?.cancel()
  }
  function play(i:number){
    const a=audio.current
    if(!a || !cue || reading)return
    halt()
    const attempt=request.current
    finish(false);step(i);setSilent(false)
    const next=()=>{
      if(request.current!==attempt)return
      if(i+1<sequence.length)play(i+1)
      else{finish(true);speak(false)}
    }
    a.onended=next
    a.src="/audio/help-"+sequence[i]+".wav"
    void a.play().catch(()=>{
      if(request.current!==attempt)return
      const synth=window.speechSynthesis
      const voice=synth?.getVoices().find(v=>v.localService && v.lang.startsWith("en"))
      if(!voice){setSilent(true);return}
      const speech=new SpeechSynthesisUtterance(topics[sequence[i]].text)
      speech.voice=voice
      speech.onstart=()=>speak(true)
      speech.onend=next
      speech.onerror=()=>{if(request.current===attempt)setSilent(true)}
      synth.speak(speech)
    })
  }
  // CHECK -> NO_REPLY or HELP keeps the same QNX ID. Do not interrupt the guide.
  useEffect(()=>{
    if(!incident){step(0);finish(false);setSilent(false);mute(phone);return}
    if(!reading && !muted)play(0)
    return ()=>{if(!reading)halt()}
  },[incident,reading,muted])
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
  return <section ref={panel} className={"response-card"+(cue?" active":"")} aria-label="Response exercise">
    <audio ref={audio} preload="auto" src="/audio/help-safety.wav" onPlaying={()=>speak(true)} onPause={()=>speak(false)}/>
    <div aria-live="polite"><b>{!r?"Response status unknown":check?"Exercise stopped · Are you injured?":
      phase==="NO_REPLY"?"No reply · First aid guide":escalated?"Help requested · Exercise locked":"Response drill"}</b>
      {check&&r&&<strong className="amber"> · {Math.max(0,Math.ceil(((r.deadline??0)-r.ms)/1000))} s</strong>}
      {!(check && (instant||channel==="AUTO_SIM"))&&<p>{!r?"QNX unavailable. Use the first aid guide or a phone directly.":channels[channel]}</p>}
      {check && (instant||channel==="AUTO_SIM") && <p className="call-wait">No call yet. Choose I’m OK to cancel, or Yes to call now. No reply starts the call when QNX reaches zero.</p>}
      {cue&&<p>QNX incident #{r?.response_id} · Training contact only. For a real emergency in Lima, call SAMU 106 immediately.</p>}
      {channel==="AUTO_READY" && <p>Private test · {Math.ceil((frame.contact_seconds??0)/60)} min left</p>}
      {silent&&cue&&<p>Voice unavailable or blocked. Read the prompt or replay it.</p>}
      {error&&<p role="alert">{error}</p>}
    </div>
    {cue && !reading && <div className="response-steps">
      <strong>{index+1} / {sequence.length} · {caption.title}</strong>
      <p>{caption.text}</p>
      <div>{caption.refs.map(id=><a key={id} target="_blank" rel="noreferrer" href={sources[id][1]}>{sources[id][0]}</a>)}</div>
      <div>{sequence.map((key,i)=><button key={key} aria-pressed={index===i} onClick={()=>{if(muted)mute(false);else play(i)}}>{["Safety","Bleeding","Detached part","Support"][i]}</button>)}</div>
    </div>}
    {prompt && <div className="call-choice" role="group" aria-label="Private call confirmation">
      <b>{phone?"Confirm on the laptop":"Confirm one private call"} · {frame.contact_seconds} s</b>
      {!phone&&<>
        <button className="secondary" disabled={answering} onClick={()=>void decide("cancel")}>Cancel call</button>
        <button className="primary" disabled={answering} onClick={()=>void decide("approve")}>Confirm real test call</button>
      </>}
    </div>}
    <div className="response-actions">
      {cue && !prompt && <button className="secondary" disabled={pending} onClick={()=>void respond("CHECK_OK")}>{check?"I'm OK":"Close check"}</button>}
      {!escalated && !(check&&channel==="COOLDOWN") && <button className="primary" disabled={pending||!r||frame.lab_running} onClick={()=>void respond("HELP")}>
        {instant?(check?"Yes, call now":"Call private contact now"):check&&channel==="AUTO_SIM"?"Yes, simulate call":channel==="PREPARED"?"Request help · test phone":channel==="ARMED"?"Help + private call":channel==="DRILL_READY"?"Request help · simulation":"Request local help"}</button>}
      {cue&&<><button className="secondary" onClick={guide}>First aid guide</button>
        {!reading&&<button className="link" onClick={()=>{if(speaking){mute(true);speak(false)}else if(muted)mute(false);else play(finished?0:index)}}>
          {speaking?"Mute voice":"Replay voice"}</button>}</>}
      {auto&&!phone&&<button className="secondary" disabled={pending} onClick={()=>void stopAuto()}>Stop auto calls</button>}
    </div>
  </section>
}
