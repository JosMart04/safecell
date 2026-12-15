/** Response screen against mock Frame fixtures. No SafeCell API, camera, microphone or telephony. */
import {createRoot} from "react-dom/client"
import {flushSync} from "react-dom"
import "../src/style.css"
import "../src/workcell.css"
import "../src/emergency.css"
import guide from "../src/guide.json"
import {ResponsePanel} from "../src/Response"
import {IncidentMedia} from "../src/IncidentMedia"
import {ResponseScene,drawn} from "../src/ResponseScene"
import {locate,pictures,sentences} from "../src/narration"
import {sequence} from "../src/useResponseVoice"
import type {Frame} from "../src/data"

const report=document.querySelector("pre")!
function check(ok:unknown,name:string){
  if(!ok)throw Error(name)
  report.textContent+="\nPASS  "+name
}
const wait=(ms:number)=>new Promise(resolve=>setTimeout(resolve,ms))
const $=<T extends HTMLElement>(selector:string)=>document.querySelector<T>(selector)
const named=(text:string)=>[...document.querySelectorAll<HTMLButtonElement>("dialog button,.response-card button")].find(b=>b.textContent?.trim().startsWith(text))

function fixture(response:string,{id=77,left=10000,contact="AUTO_READY",permit=0,run="mock"}={}):Frame{
  const start=150000,ms=start+10000-left
  return {run_id:run,connected:true,profile:"SUPERVISED",last_ms:ms,chart:[],gaps:0,contact,
    contact_challenge:["DISARMED"].includes(contact)?null:"f".repeat(32),contact_seconds:contact==="CONFIRM"?30:0,
    controller:{origin:"SIMULATION",state:"ARMED",logical_output:0,session:1,ack:1,seq:1,boot:1,expiries:0},
    incidents:[{id,ms:start,first:"ZONE_ENTRY",trigger:"VISION_IPC",previous_b:"RUNNING",run_id:run,session:1}],
    timeline:["HELP","NO_REPLY"].includes(response)?[{id:id+9,ms:start+10000,event:response,trigger:"TIMER_PULSE",a:"LOCKED",b:"LOCKED",reason:"ZONE_ENTRY",permit:0,vision:"TRACKED"}]:[],
    current:{b:"LOCKED",permit,ms,deadline:response==="CHECK"?start+10000:0,generation:5,response,response_id:id}} as unknown as Frame
}
const lost=(f:Frame):Frame=>({...f,connected:false,current:null,controller:null,contact:"DISARMED",timeline:[]})

async function exercise(){
  for(const topic of sequence){
    check(pictures[topic]?.length===sentences(topic).length && pictures[topic]!.every(p=>drawn.includes(p)) &&
      sentences(topic).join(" ")===guide[topic].text,"One drawn picture per reviewed sentence · "+topic)
  }
  const order=sentences("part").map((_,i,all)=>locate(all,(i+.5)/all.length))
  check(locate(sentences("part"),0)===0 && locate(sentences("part"),1)===7 && order.every((v,i)=>!i||v>=order[i-1]),"Caption position never runs backwards")

  const sent:{url:string,headers:Record<string,string>}[]=[]
  window.fetch=async(url,init)=>{sent.push({url:String(url),headers:init?.headers as Record<string,string>});return new Response("{}")}
  let plays=0
  HTMLAudioElement.prototype.play=async()=>{plays++}
  const canvas=document.createElement("canvas")
  canvas.getContext("2d")!.fillRect(0,0,10,10)
  const stream=canvas.captureStream(5)
  const root=createRoot(document.querySelector("main")!)
  let guided=0
  const render=(f:Frame,reading=false)=>flushSync(()=>root.render(<><button id="before">Before</button>
    <IncidentMedia frame={f} stream={stream} phone={false}/><ResponsePanel frame={f} reading={reading} guide={()=>guided++}/></>))

  render(fixture("IDLE"))
  check(!$("dialog"),"No screen without an open QNX response")
  $("#before")!.focus()
  render(fixture("CHECK"))
  await wait(60)
  const dialog=$<HTMLDialogElement>("dialog")!
  check(dialog.open && dialog.matches(":modal") && document.activeElement?.id==="ov-title","Modal opens with focus on the question, not on an answer")
  check($(".ov-count strong")?.textContent==="10","Countdown starts at the QNX deadline")
  await wait(1300)
  check($(".ov-count strong")?.textContent==="10","Browser time alone never moves the countdown")
  render(fixture("CHECK",{left:3001}))
  check($(".ov-count strong")?.textContent==="4","Countdown follows guest time and rounds up")
  render(fixture("CHECK",{left:-500}))
  check($(".ov-count strong")?.textContent==="0" && $("#ov-title")?.textContent==="Are you injured?" && !sent.length,"Zero on screen sends nothing and waits for QNX")
  check(named("I'm OK") && named("Yes, call now") && $(".ov-mode")?.textContent==="Real private call","Both answers and the real call label are present")

  const scene=$(".scene"),video=$("dialog video")
  render(fixture("NO_REPLY",{contact:"REQUEST_SENT"}))
  await wait(60)
  check($("dialog")===dialog && $(".scene")===scene && $("dialog video")===video && plays===1,"One screen, one picture and one voice across CHECK and NO_REPLY")
  check(/unverified/.test($("#ov-message")!.textContent!) && !/answered|dispatched/i.test(dialog.textContent!),"REQUEST_SENT is never shown as answered")
  check([...document.querySelectorAll(".ov-track b")].map(b=>b.textContent).join("|")==="Red zone entry|Permit 0|No reply|Request accepted" &&
    /TIMER_PULSE · \+10\.0 s/.test($(".ov-track")!.textContent!),"Protocol track repeats the QNX evidence")

  render(lost(fixture("NO_REPLY")))
  await wait(60)
  check($("dialog")===dialog && named("Close check")?.disabled && /Response status unknown/.test(dialog.textContent!) && plays===1,"Lost link keeps the steps readable and disables every action")
  render(fixture("NO_REPLY",{contact:"SIMULATED"}))
  check(!named("Close check")?.disabled && $(".ov-mode")?.textContent==="Simulated call","Simulation is labelled")

  dialog.dispatchEvent(new Event("cancel",{cancelable:true}));dialog.close()
  await wait(80)
  check(!$("dialog") && !sent.length && named("Open response screen")===document.activeElement && named("Close check"),"Escape minimizes, sends nothing and keeps the controls in the page")
  render(fixture("NO_REPLY",{contact:"SIMULATED"}))
  check(!$("dialog"),"A minimized incident stays minimized")
  flushSync(()=>named("Open response screen")!.click())
  check($<HTMLDialogElement>("dialog")?.open && plays===1,"Reopening does not restart the voice")
  flushSync(()=>named("First aid guide")!.click())
  check(guided===1,"Manual first aid remains reachable")

  render(fixture("CLOSED"))
  await wait(60)
  check(!$("dialog") && !document.documentElement.style.overflow,"Closing in QNX closes the screen")
  $("#before")!.focus()
  render(fixture("CHECK",{id:78,contact:"AUTO_SIM"}))
  await wait(60)
  check($("dialog") && named("Yes, simulate call"),"The next incident opens again")
  named("I'm OK")!.click()
  await wait(60)
  check(sent.length===1 && sent[0].url.endsWith("/supervised/CHECK_OK/5") && sent[0].headers["X-SafeCell-Response"]==="exercise" && $("dialog"),"I'm OK sends one request and QNX still owns the result")
  render(fixture("CLOSED",{id:78}))
  await wait(60)
  check(document.activeElement?.id==="before","Focus returns to the previous control")
  render(fixture("CHECK",{id:79}),true)
  check(!$("dialog") && named("I'm OK"),"The first aid page keeps the compact card")
  render(fixture("HELP",{id:80,contact:"CONFIRM"}))
  check($(".call-choice") && !named("Close check") && $("dialog"),"Attended confirmation stays inside the screen")
  render({...lost(fixture("HELP",{id:80})),run_id:"other"})
  check(!$("dialog"),"Another run never inherits a response")
  root.unmount();stream.getTracks().forEach(t=>t.stop())
  report.textContent+="\nDONE"
}
exercise().catch(error=>{report.textContent+="\nFAIL  "+error}).finally(()=>{
  document.querySelector("main")!.remove()
  createRoot(document.querySelector("ul")!).render(sequence.flatMap(topic=>sentences(topic).map((s,i)=>
    <li key={topic+i}><ResponseScene picture={pictures[topic]![i]}/><p>{s}</p></li>)))
})
