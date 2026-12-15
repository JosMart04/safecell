import {useEffect,useRef,useState,type RefObject} from "react"
import guide from "./guide.json"
import type {Topic} from "./assistance"

/** One picture per reviewed sentence. The order follows guide.json exactly. */
export const pictures:Partial<Record<Topic,string[]>>={
  safety:["away","away","away","call","tell","call"],
  bleeding:["call","gloves","press","object","call"],
  part:["care","reach","pull","wrap","cool","cool","together","care"],
  support:["warm","warm","watch","call"]
}
export const sentences=(topic:Topic)=>(guide[topic].text.match(/[^.]+\./g)??[guide[topic].text]).map(s=>s.trim())

// Speech spends time on the pause after a sentence and spells out each digit of 106.
const weight=(s:string)=>s.length+14+3*(s.match(/\d/g)?.length??0)
export function locate(parts:string[],progress:number){
  const total=parts.reduce((sum,s)=>sum+weight(s),0)
  let end=0
  for(let i=0;i<parts.length;i++){
    end+=weight(parts[i])
    if(progress*total<end)return i
  }
  return parts.length-1
}

/** Presentation only. Follows the audible clock, holds between steps and otherwise turns pages at reading pace. */
export function useSentence(topic:Topic,state:string,still:boolean,audio:RefObject<HTMLAudioElement|null>){
  const [index,show]=useState(0)
  const mode=useRef({state,still})
  mode.current={state,still}
  useEffect(()=>{
    const parts=sentences(topic)
    let n=0,since=performance.now()
    show(0)
    const timer=window.setInterval(()=>{
      const {state,still}=mode.current
      const a=audio.current
      if(still || state==="pause"){since=performance.now();return}
      if(state==="playing" && a && !a.paused && a.duration>0 && Number.isFinite(a.duration)){
        n=locate(parts,a.currentTime/a.duration)
        since=performance.now();show(n);return
      }
      if(performance.now()-since<Math.max(2600,weight(parts[n])*58))return
      n=(n+1)%parts.length
      since=performance.now();show(n)
    },120)
    return ()=>clearInterval(timer)
  },[topic,audio])
  return Math.min(index,sentences(topic).length-1)
}
