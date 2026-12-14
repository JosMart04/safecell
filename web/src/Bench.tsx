import {useEffect, useRef, useState} from "react"
import {Camera, MousePointer2, Radio, Volume2} from "lucide-react"
import {Traces, Zone, tone, type Result} from "./Workcell"

type Source=Result & {input?: {device:number,x:number,y:number,reports:number,connected:boolean},
  stats:{tracked:number,near:number,entry:number,samples:number}}
type Live={acer?:Source,phone?:Source,mouse?:Source}
type Counters=Source["stats"] & {active:boolean,stale:number,forward:number,reverse:number,reports:number}

function Feed({title,row}:{title:string,row?:Source}){
  const near=row?.vision==="PROXIMITY WARNING", entered=row?.vision==="ZONE ENTRY"
  return <section className={"panel preview sensor"+(entered?" entered":near?" near":"")}>
    <div className="heading"><h2><Camera/>{title}</h2><span className={row?"mint":"muted"}>{row?"LIVE":"Off"}</span></div>
    <div className="view">
      {row?.image?<><img src={"data:image/jpeg;base64,"+row.image} alt={title+" live video"}/>
        <svg viewBox="0 0 640 480">
          <rect x="375" y="149" width="215" height="266" rx="55" fill="#ffbf5212" stroke="#ffcd66" strokeWidth="2" strokeDasharray="7 5"/>
          <Zone box={row.zone} entry={entered}/><Traces hands={row.hands}/>
        </svg>
        <small>QNX · {row.hands.length} HANDS · #{row.capture}</small></>:<span>Waiting for video</span>}
    </div>
    <div className="reading"><strong className={entered?"red":near?"amber":"mint"}>{row?.vision??"UNAVAILABLE"}</strong>
      <span>{row?.distance!=null?row.distance+" px":"—"}</span></div>
    <div className="hand-alert" role="alert">{(near||entered)?"Move your hand away from the red zone":""}</div>
    <p className="hint">{row?row.stats.tracked+" tracked frames · "+row.stats.near+" near · "+row.stats.entry+" in zone":"Start the local sensor bridge to connect this source."}</p>
  </section>
}

export function Bench(){
  const [live,update]=useState<Live>({})
  const [summary,save]=useState<Record<string,Counters>>({})
  useEffect(()=>{
    let cancelled=false
    const sample=()=>void fetch("/api/v1/bench/status",{cache:"no-store"})
      .then(r=>r.json()).then(s=>{if(!cancelled)save(s)}).catch(()=>{})
    sample()
    const timer=window.setInterval(sample,2500)
    return ()=>{cancelled=true;clearInterval(timer)}
  },[])
  const [enabled,sound]=useState(false)
  const audio=useRef<AudioContext|null>(null)
  const connection=useRef<WebSocket|null>(null)
  const last=useRef({at:-Infinity,entry:false})
  useEffect(()=>{
    let done=false,retry:number,timer:number
    function connect(){
      const ws=connection.current=new WebSocket("ws://"+location.host+"/api/v1/bench/view")
      ws.onmessage=e=>{
        if(done)return
        update(JSON.parse(e.data))
        clearTimeout(timer)
        timer=window.setTimeout(()=>update({}),550)
      }
      ws.onclose=()=>{if(!done){update({});retry=window.setTimeout(connect,3000)}}
    }
    connect()
    return ()=>{done=true;clearTimeout(retry);clearTimeout(timer);connection.current?.close();void audio.current?.close()}
  },[])
  useEffect(()=>{
    const labels=[live.acer?.vision,live.phone?.vision],entry=labels.includes("ZONE ENTRY")
    if(!enabled || audio.current?.state!=="running" || (!entry&&!labels.includes("PROXIMITY WARNING")))return
    const at=performance.now()
    if(at-last.current.at>=1500 || (entry&&!last.current.entry)){
      tone(audio.current,entry);last.current={at,entry}
    }
  },[live,enabled])
  const input=live.mouse?.input
  return <>
    <section className="panel bench-control">
      <div className="heading"><h2><Radio/>Sensor bench</h2><span className="tag">Advisory only</span></div>
      <div className="reading"><span>Local video · No recording</span>
        <button className="secondary" onClick={async()=>{
          if(enabled){sound(false);return}
          const ctx=audio.current??=new AudioContext()
          await ctx.resume();sound(ctx.state==="running")
        }}><Volume2/>{enabled?"Mute":"Enable sound"}</button>
        <button className="secondary" onClick={()=>{if(connection.current?.readyState===1)connection.current.send("STOP")}}>Stop inputs</button></div>
      <h2><MousePointer2/> {input?.connected?"Mouse "+input.device:"Mouse unavailable"}</h2>
      <div className="board-stats">{[
        ["QNX direction",live.mouse?.motion],["X counts",input?.x],["Y counts",input?.y],["Motion reports",input?.reports],
        ["Photoelectric origin","Unavailable"]].map(([title,value])=><div key={title}><small>{title}</small><b>{value??"—"}</b></div>)}</div>
    </section>
    <div className="bench-grid"><Feed title="Laptop" row={live.acer}/><Feed title="Android · USB" row={live.phone}/></div>
    <p className="hint">Both camera projections are independent. No detection does not mean clear. Mouse counts are relative. No physical output is connected.</p>
    {Object.keys(summary).length>0 && <section className="panel board">
      <div className="heading"><h2>Last sensor runs</h2><small>QNX · Counters only</small></div>
      {Object.entries(summary).map(([source,c])=><div key={source} className="board-stats">
        <div><small>{c.active?"Receiving":"Last run"}</small><b>{{mouse:"Mouse",acer:"Laptop",phone:"Android"}[source]}</b></div>
        {(source==="mouse"?[["Reports",c.reports],["Forward",c.forward],["Reverse",c.reverse]]:
          [["Frames",c.samples],["Tracked",c.tracked],["Near",c.near],["Inside",c.entry],["Stale",c.stale]])
          .map(([key,value])=><div key={key}><small>{key}</small><b>{value}</b></div>)}
      </div>)}
      <p className="hint">Near and Inside count frames, not distinct crossings. Totals reset when each input reconnects or the server restarts.</p>
    </section>}
  </>
}
