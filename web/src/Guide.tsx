import {useState} from "react"
import {Boxes, FlaskConical, LayoutDashboard, Radio, X} from "lucide-react"

const KEY="safecell.guide.hidden"
type Target=0|1|"table"|"bench"

/** First-visit route through the demo. Hidden choices persist in this browser only. */
export function Guide({go,bench}:{go:(target:Target)=>void,bench:boolean}){
  const [hidden,hide]=useState(()=>{try{return localStorage.getItem(KEY)==="1"}catch{return false}})
  const set=(value:boolean)=>{hide(value);try{localStorage.setItem(KEY,value?"1":"0")}catch{/* private mode */}}
  if(hidden)return <button className="link guide-open" onClick={()=>set(false)}>Show the start guide</button>
  const steps:[Target,typeof Boxes,string,string][]=[
    [0,LayoutDashboard,"Watch QNX decide","Session shows sample age, heartbeat age and both policies live."],
    [1,FlaskConical,"Replay a frozen capture","Fault lab steps through the instant policy B withdraws the permit."],
    ["table",Boxes,"Explore the 3D table","Orbit, pause and scrub the QNX replay below."],
    ...(bench?[["bench",Radio,"Connect real sensors","Use this laptop's camera and a mouse on the sensor bench."]] as [Target,typeof Boxes,string,string][]:[]),
  ]
  return <section className="guide panel" aria-label="Start guide">
    <div className="heading"><h2>Start here</h2>
      <button className="link" aria-label="Hide the start guide" onClick={()=>set(true)}><X/>Hide</button></div>
    <ol>{steps.map(([target,Icon,title,text],i)=><li key={title}>
      <button onClick={()=>go(target)}><span className="step">{i+1}</span><Icon/>
        <span><b>{title}</b><small>{text}</small></span></button></li>)}</ol>
  </section>
}
