import {useEffect, useState} from "react"

type Counts={x:number,y:number,device:number,connected:boolean,reports:number}
export type Feed={
  input?:Counts, seq:number, session:number,
  mount?:{axis:number,microns:number,device:number,session:number},
  kinematics?:{event:string,feed:number,mm?:number,speed?:number,accel?:number,jerk?:number,lateral?:number,dt?:number}
}
export function Motion({row,configure}:{row?:Feed,configure:boolean}){
  const [length,travel]=useState(100)
  const [start,mark]=useState<Counts>(),[end,finish]=useState<Counts>()
  const [note,report]=useState("")
  const [series,plot]=useState<number[]>([])
  const [peak,setPeak]=useState("")
  const input=row?.input,k=row?.kinematics,device=input?.connected?input.device:0
  const fixed=!!device && device===row?.mount?.device
  useEffect(()=>{mark(undefined);finish(undefined);plot([]);report("");setPeak("")},[device,row?.session])
  useEffect(()=>{
    if(k?.speed!=null)plot(old=>[...old.slice(-59),k.speed!])
    if(k?.event && ["RAPID REVERSAL","LATERAL DRIFT","ABRUPT STOP","SUDDEN CHANGE"].includes(k.event))setPeak(k.event)
  },[row?.seq,row?.session])
  async function calibrate(){
    if(!input||!start||!end||!device)return
    const dx=end.x-start.x,dy=end.y-start.y,useX=Math.abs(dx)>Math.abs(dy)
    const forward=useX?dx:dy,back=useX?end.x-input.x:end.y-input.y
    const scale=Math.round(2000*length/Math.abs(forward+back))
    if(length<10||length>1000||Math.abs(forward)<50||Math.abs(useX?dy:dx)>Math.abs(forward)*.2 ||
       Math.abs(back-forward)>Math.abs(forward)*.1 || Math.abs(useX?input.y-start.y:input.x-start.x)>Math.abs(forward)*.2 ||
       !Number.isInteger(scale)||scale<1||scale>1000){
      report("Repeat the pass. Use one straight axis and return within 10% of the original count.")
      return
    }
    try{
      const axis=Math.sign(forward)*(useX?1:2)
      const reply=await fetch("/api/v1/bench/calibrate?device="+device+"&axis="+axis+"&microns="+scale,
        {method:"POST",headers:{"X-SafeCell-Motion":"fixed"}})
      if(!reply.ok)throw Error()
      mark(undefined);finish(undefined);report("")
    }catch{report("Calibration unavailable. Check the dedicated mouse and try again.")}
  }
  const range=Math.max(100,...series.map(Math.abs))
  return <div className="motion-strip">
    <div className="heading"><b className={k?.feed?"amber":"mint"}>{!input?.connected?"FEED UNKNOWN":k?.event??"WAITING"}</b>
      <span className="origin">{fixed?"Fixed · "+(row!.mount!.axis<0?"−":"+")+(Math.abs(row!.mount!.axis)===1?"X":"Y")+" · "+row!.mount!.microns+" µm/count":"Uncalibrated"}</span></div>
    {fixed && <>
      <svg viewBox="0 0 600 66" preserveAspectRatio="none" role="img" aria-label="Last 60 speed samples, auto-scaled around zero">
        <path d="M0 33H600" stroke="#65818b" strokeDasharray="4 4"/>
        <polyline points={series.map((v,i)=>(600-(series.length-1-i)*10)+","+(33-v*30/range)).join(" ")}
          fill="none" stroke="#73e7ca" strokeWidth="2"/>
      </svg>
      <div className="board-stats">{[["Relative mm",k?.mm],["Speed mm/s",k?.speed],["Cross mm/s",k?.lateral],
        ["Accel mm/s²",k?.accel],["Jerk mm/s³",k?.jerk]].map(([a,v])=><div key={a}><small>{a}</small><b>{v??"—"}</b></div>)}</div>
      {peak && <p className="amber">Last change · {peak} <button className="link" onClick={()=>setPeak("")}>Clear</button></p>}
      <p className="hint">{k?.feed===1?"Recent feed, now paused":k?.feed===2?"Recent rapid reversal":"Monitoring feed"} · Receipt-time estimates. Slip cannot be excluded.</p>
    </>}
    {configure && <details className="calibration"><summary>Calibrate a fixed USB mouse</summary>
      {!device?<p>Start the Windows Raw Input agent. Browser pointer movement cannot trigger a predictive stop.</p>:<>
        <p>Use an inert piece. Mark its start, move forward by the measured length, mark the end, then return to start. The signed axis is inferred. Repeat after a disconnect.</p>
        <label>Travel in mm<input type="number" min="10" max="1000" value={length} onChange={e=>travel(+e.target.value)}/></label>
        <button className="secondary" onClick={()=>{mark(input);finish(undefined);report("")}}>1 · Mark start</button>
        <button className="secondary" disabled={!start} onClick={()=>finish(input)}>2 · Mark end</button>
        <button className="primary" disabled={!end} onClick={()=>void calibrate()}>3 · Confirm return</button>
        {note && <p role="alert">{note}</p>}
      </>}
    </details>}
  </div>
}
