/** Isolated browser exercise. No SafeCell API, devices or microphone. */
import {createRoot} from "react-dom/client"
import {IncidentMedia} from "../src/IncidentMedia"
import {ResponsePanel} from "../src/Response"
import type {Frame} from "../src/data"
import {responseKey,setTorch,SPEECH_BREAK_MS} from "../src/responseEffects"

const report=document.querySelector("pre")!
function check(ok:unknown,name:string){
  if(!ok)throw Error(name)
  report.textContent+="\nPASS  "+name
}
const wait=(ms:number)=>new Promise(resolve=>setTimeout(resolve,ms))
async function until(test:()=>unknown,limit=2000){
  const end=performance.now()+limit
  while(!test() && performance.now()<end)await wait(40)
}
async function exercise(){
  const canvas=document.querySelector("canvas")!,ctx=canvas.getContext("2d")!
  const draw=setInterval(()=>{
    ctx.fillStyle="#193049";ctx.fillRect(0,0,320,180)
    ctx.fillStyle="#7fefd4";ctx.font="18px sans-serif";ctx.fillText("Synthetic  "+Math.round(performance.now()),16,90)
  },60)
  const stream=canvas.captureStream(15),track=stream.getVideoTracks()[0]
  const second=canvas.captureStream(12)
  const frame=(phase:string,id=41)=>({profile:"SUPERVISED",connected:true,run_id:"browser",
    controller:{origin:"SIMULATION"},current:{b:"LOCKED",permit:0,ms:1,deadline:10001,
      response:phase,response_id:id}} as Frame)
  check(responseKey(frame("CHECK"))===responseKey(frame("HELP")) &&
        responseKey(frame("HELP"))===responseKey(frame("NO_REPLY")) &&
        !responseKey({...frame("CHECK"),lab_running:true}) && !responseKey(frame("CLOSED")),"QNX response identity and exclusions")
  let lit=false
  const lamp={readyState:"live",getCapabilities:()=>({torch:true}),getSettings:()=>({torch:lit}),
    applyConstraints:async(c:any)=>{lit=c.advanced[0].torch}} as unknown as MediaStreamTrack
  check(await setTorch(lamp,true) && !(await setTorch(lamp,false)),"Torch constraint on and off (mock)")
  const calls:number[]=[]
  HTMLAudioElement.prototype.play=async function(){
    calls.push(performance.now())
    setTimeout(()=>this.dispatchEvent(new Event("ended")),120)
  }
  const root=createRoot(document.querySelector("main")!)
  function render(f:Frame){
    root.render(<><IncidentMedia frame={f} stream={stream} phone={false}/>
      <IncidentMedia frame={f} stream={second} phone={true}/>
      {[1,2].map(i=><ResponsePanel key={i} frame={f} reading={false} guide={()=>{}}/>)}</>)
  }
  render(frame("CLOSED"))
  await until(()=>document.querySelector("input"))
  document.querySelectorAll("input").forEach(input=>input.click())
  await wait(100)
  render(frame("CHECK"))
  await wait(500)
  check(calls.length===1 && document.querySelectorAll(".clip-stop").length===2,"One narrator for two panels, two recordings")
  render(frame("HELP"))
  await until(()=>calls.length>1,5500)
  check(calls.length===2 && calls[1]-calls[0]>=SPEECH_BREAK_MS,"Pause between spoken steps, no restart on HELP")
  await until(()=>document.querySelectorAll("a[download]").length===2,5500)
  const link=document.querySelector<HTMLAnchorElement>("a[download]")
  check(link?.download.startsWith("safecell-browser-41-laptop") && track.readyState==="live","Bounded clip with QNX ID, camera still live")
  const phone=document.querySelector<HTMLAnchorElement>('a[download*="41-phone"]')
  check(phone && phone.href!==link!.href && second.getVideoTracks()[0].readyState==="live","Second independent clip with same response ID")
  const video=document.querySelector("video")!
  video.src=link!.href
  await until(()=>video.videoWidth)
  check(video.videoWidth===320 && video.videoHeight===180,"Local clip decoded successfully")
  const peer=document.createElement("video")
  peer.src=phone!.href
  await until(()=>peer.videoWidth)
  check(peer.videoWidth===320,"Second clip decoded independently")
  render(frame("CLOSED"))
  await wait(180)
  document.querySelectorAll<HTMLButtonElement>(".incident-media button").forEach(b=>{if(b.textContent==="Discard")b.click()})
  await wait(120)
  render(frame("CHECK",42))
  await wait(850)
  render(frame("CLOSED",42))
  await until(()=>document.querySelectorAll("a[download]").length===2)
  check(document.querySelector<HTMLAnchorElement>("a[download]")?.download.includes("42-laptop"),"Early close finalizes a second incident")
  const count=calls.length
  await wait(SPEECH_BREAK_MS+150)
  check(calls.length===count,"Close cancels pending speech")
  root.unmount();clearInterval(draw);track.stop();second.getTracks().forEach(t=>t.stop())
  report.textContent+="\nDONE"
}
exercise().catch(error=>{report.textContent+="\nFAIL  "+error})
