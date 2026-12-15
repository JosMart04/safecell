import {useEffect,useLayoutEffect,useRef,useState,type ReactNode,type RefObject} from "react"
import {BookOpen,Check,CircleAlert,Flashlight,FlaskConical,Minimize2,Pause,Phone,PhoneCall,PhoneOff,Play,RotateCcw,SkipForward,Unplug,Volume2,X} from "lucide-react"
import guide from "./guide.json"
import {sources} from "./assistance"
import {clock,type Frame,type Row} from "./data"
import {useDeviceControls} from "./deviceControls"
import {pictures,sentences,useSentence} from "./narration"
import {ResponseScene} from "./ResponseScene"
import {sequence,type useResponseVoice} from "./useResponseVoice"

export const CHECK_MS=10000 // Fixed by the QNX supervisor. Used only to scale the bar.
const contactState:Record<string,[string,string]>={
  AUTO_READY:["Waiting for the reply","No call yet"], AUTO_SIM:["Waiting for the reply","Simulation"],
  DIALING:["Requesting the call","Check the USB phone"], REQUEST_SENT:["Request accepted","Answer not verified"],
  UNAVAILABLE:["Phone unavailable","Ask a nearby person"], SIMULATED:["Simulated contact","No call placed"],
  COOLDOWN:["Cooldown","No redial"], ALREADY_HANDLED:["Already handled","No retry"], CANCELLED:["Cancelled","No retry"],
  CONFIRM:["Waiting for consent","Confirm on the laptop"], EXPIRED:["Confirmation expired","No call authorized"],
  PREPARED:["Private test ready","Confirmation required"], ARMED:["Private test armed","Confirmation required"],
  DRILL_READY:["Simulation ready","No call placed"], USB_WAIT:["USB phone unavailable","No call"],
  LINK_WAIT:["Paused","No delayed call"], WAIT_CLOSED:["Paused","No delayed call"], DISARMED:["Local guide only","No call"]
}
const real=["AUTO_READY","DIALING","REQUEST_SENT","CONFIRM","PREPARED","ARMED"]
const simulated=["AUTO_SIM","SIMULATED","DRILL_READY"]

type Voice=Omit<ReturnType<typeof useResponseVoice>,"audio"> & {audio:RefObject<HTMLAudioElement|null>}

/** QNX facts for this incident. Rows are kept because the live window holds only ten transitions. */
function useFacts(frame:Frame,row:Row){
  const kept=useRef<{id?:number,reply?:NonNullable<Frame["timeline"]>[number]}>({})
  if(kept.current.id!==row.response_id)kept.current={id:row.response_id}
  const entry=frame.incidents?.find(i=>i.id===row.response_id)
  kept.current.reply??=frame.timeline?.find(t=>(t.event==="NO_REPLY"||t.event==="HELP") && t.id>=(row.response_id??0))
  return {entry,reply:kept.current.reply}
}

function Track({frame,row,live,seconds,channel}:{frame:Frame,row:Row,live:boolean,seconds:number,channel:string}){
  const {entry,reply}=useFacts(frame,row)
  const phase=row.response
  const open=phase==="CHECK"
  const after=entry && reply?" · +"+((reply.ms-entry.ms)/1000).toFixed(1)+" s":""
  const [call,detail]=contactState[channel]??contactState.DISARMED
  const handled=["REQUEST_SENT","SIMULATED"].includes(channel)
  const waiting=!open && ["AUTO_READY","AUTO_SIM"].includes(channel)
  const steps:[string,string,string,string][]=[
    ["done",entry?"Red zone entry":"Help button",entry?clock(entry.ms)+" · "+entry.trigger:"Requested by a person","Cause"],
    ["done","Permit "+row.permit,live?(frame.controller?(frame.controller.logical_output?"Simulated output ON":"Simulated output OFF"):"Output unknown"):"Last known value","QNX decision"],
    [open?"now":"done",open?(live?"Waiting · "+seconds+" s":"Status unknown"):phase==="NO_REPLY"?"No reply":"Help requested",
      open?"Deadline kept by QNX":(reply?reply.trigger:"QNX")+after,"Injury check"],
    [open?"next":handled?"done":"now",waiting?"No request sent yet":live?call:"Status unknown",waiting?"One request per incident":live?detail:"Check the phone","Private contact"]
  ]
  return <ol className="ov-track" aria-label="Protocol progress">{steps.map(([state,title,sub,name])=>
    <li key={name} className={state}><i>{state==="done"?<Check/>:null}</i><div><small>{name}</small><b>{title}</b><span>{sub}</span></div></li>)}</ol>
}

function Mirror({stream}:{stream:MediaStream}){
  const video=useRef<HTMLVideoElement>(null)
  // The same open track in a second element. Nothing is captured, sent or reopened here.
  useEffect(()=>{
    const el=video.current!
    el.srcObject=stream
    return ()=>{el.srcObject=null}
  },[stream])
  return <video ref={video} autoPlay muted playsInline aria-label="Local camera, still open"/>
}

function Devices({review}:{review:()=>void}){
  const controls=useDeviceControls()
  if(!controls.length)return null
  const camera=controls.find(c=>c.kind==="camera")
  const recording=controls.some(c=>c.kind==="recording")
  return <div className="ov-devices">
    {camera?.stream && <div className={"ov-mirror"+(recording?" rec":"")}><Mirror stream={camera.stream}/><small>{recording?"REC":"LOCAL"}</small></div>}
    <div>{controls.map(c=>c.kind==="recording"?<button key={c.id} onClick={c.act}><i className="rec-dot"/>{c.label} · Stop</button>:
      c.kind==="torch"?<button key={c.id} aria-pressed={c.on} onClick={c.act}><Flashlight/>{c.label} · {c.on?"Switch off":"Switch on"}</button>:
      c.kind==="clip"?<button key={c.id} onClick={review}><Play/>{c.label} · Review</button>:
      <span key={c.id}>{recording?"Video only. Kept in this tab.":c.label}</span>)}</div>
  </div>
}

function Stage({voice,still,freeze}:{voice:Voice,still:boolean,freeze:(v:boolean)=>void}){
  const {audio,index,state,active,toggle,select}=voice
  const topic=sequence[index]
  const line=useSentence(topic,state,still,audio)
  const step=guide[topic]
  const jump=(i:number)=>{freeze(false);select(i)}
  const status=still?"Paused":state==="playing"?"Reading aloud":state==="pause"?"Next step in a moment":
    state==="elsewhere"?"Voice is playing in another tab":state==="blocked"?"Voice blocked. Read the step or play it here":
    state==="done"?"Guide finished. Replay any step":"Voice off"
  return <section className={"ov-stage"+(still?" still":"")} aria-label="First aid steps">
    <ResponseScene picture={pictures[topic]?.[line]??"call"}/>
    <div className="ov-step">
      <div className="ov-step-head"><span className="ov-number" aria-hidden="true">{index+1}</span>
        <div><small>Step {index+1} of {sequence.length}</small><h3>{step.title}</h3></div></div>
      <p>{sentences(topic).map((s,i)=><span key={i} className={i===line?"on":""}>{s} </span>)}</p>
      <div className="ov-tabs">{sequence.map((key,i)=><button key={key} aria-pressed={index===i} onClick={()=>jump(i)}>
        {["Safety","Bleeding","Detached part","Support"][i]}</button>)}</div>
      <div className="ov-player">
        {active?<button onClick={()=>{freeze(true);toggle()}}><Pause/>Pause</button>:
          <button onClick={()=>{freeze(false);toggle()}}>{still?<Play/>:<Volume2/>}{still?"Resume":"Play voice"}</button>}
        {!active && !still && <button onClick={()=>freeze(true)}><Pause/>Pause pictures</button>}
        <button onClick={()=>jump(index)}><RotateCcw/>Replay step</button>
        <button disabled={index===sequence.length-1} onClick={()=>jump(index+1)}><SkipForward/>Skip</button>
        <span role="status">{status}</span>
      </div>
      <div className="ov-refs"><BookOpen/>{step.refs.map(id=><a key={id} target="_blank" rel="noreferrer" href={sources[id][1]}>{sources[id][0]}</a>)}</div>
    </div>
  </section>
}

/** A projection of QNX state. Closing or minimizing this screen never answers the check. */
export function EmergencyOverlay({frame,row,live,channel,message,notice,error,actions,prompt,voice,minimize,review}:{
  frame:Frame,row:Row,live:boolean,channel:string,message:string,notice?:string,error:string,
  actions:ReactNode,prompt:ReactNode,voice:Voice,minimize:()=>void,review:()=>void
}){
  const dialog=useRef<HTMLDialogElement>(null)
  const title=useRef<HTMLHeadingElement>(null)
  const [still,freeze]=useState(false)
  const check=row.response==="CHECK"
  const seconds=Math.max(0,Math.ceil(((row.deadline??0)-row.ms)/1000))
  const left=Math.max(0,Math.min(1,((row.deadline??0)-row.ms)/CHECK_MS))
  useLayoutEffect(()=>{
    const el=dialog.current!
    const overflow=document.documentElement.style.overflow
    el.showModal()
    // The title takes focus, so a key already being pressed cannot answer the check.
    title.current?.focus({preventScroll:true})
    document.documentElement.style.overflow=overflow||"hidden"
    return ()=>{document.documentElement.style.overflow=overflow;el.close()}
  },[])
  const [call]=contactState[channel]??contactState.DISARMED
  const Icon=!live?Unplug:channel==="DIALING"?PhoneCall:channel==="REQUEST_SENT"?Phone:simulated.includes(channel)?FlaskConical:
    real.includes(channel)?Phone:channel==="DISARMED"?PhoneOff:CircleAlert
  return <dialog ref={dialog} className={"overlay "+(check?"asking":"guiding")+(live?"":" offline")} role="alertdialog"
    aria-labelledby="ov-title" aria-describedby="ov-message" onClose={minimize}>
    <div className="ov-top">
      <span className="ov-id">{live?"Exercise stopped by QNX":"QNX link lost"} · Incident #{row.response_id}</span>
      <span className="ov-sos">Training contact only. For a real emergency in Lima, <b>call SAMU 106 immediately.</b></span>
      <button className="ov-min" onClick={()=>dialog.current?.close()}><Minimize2/>Minimize <kbd>Esc</kbd></button>
    </div>
    <section className="ov-rail">
      <div aria-live="assertive"><h2 id="ov-title" ref={title} tabIndex={-1}>{check?"Are you injured?":row.response==="NO_REPLY"?"No reply. Follow the first aid steps.":"Help requested. Follow the first aid steps."}</h2></div>
      {check && <div className="ov-count" role="timer" aria-label={live?seconds+" seconds left":"Time unknown"}>
        <div><strong>{live?seconds:"–"}</strong><span>{live?(seconds===1?"second":"seconds")+" to answer":"time unknown"}</span></div>
        <div className="ov-fuse" aria-hidden="true">{Array.from({length:10},(_,i)=><i key={i}><b style={{transform:`scaleX(${live?Math.max(0,Math.min(1,left*10-i)):0})`}}/></i>)}</div>
        <small>{live?"QNX keeps this deadline. The screen only shows it.":"Waiting for QNX. The last value is not shown."}</small>
      </div>}
      <div className="ov-call">
        <span className={"ov-call-icon"+(live && channel==="DIALING"?" ringing":"")}><Icon/></span>
        <div><small className="ov-mode">{!live?"Response status unknown":real.includes(channel)?"Real private call":simulated.includes(channel)?"Simulated call":"Private contact"}</small>
          {!check && live && <strong>{["AUTO_READY","AUTO_SIM"].includes(channel)?"No request sent yet":call}</strong>}
          <p id="ov-message" aria-live="polite">{live?message:"QNX unavailable. Follow the steps and use another phone if someone is hurt."}</p>
          {notice && <p>{notice}</p>}{error && <p role="alert" className="ov-error">{error}</p>}</div>
      </div>
      {prompt}
      <div className="ov-actions">{actions}</div>
    </section>
    <Stage voice={voice} still={still} freeze={freeze}/>
    <div className="ov-bottom"><Track frame={frame} row={row} live={live} seconds={seconds} channel={channel}/><Devices review={review}/></div>
  </dialog>
}
