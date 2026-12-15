import {useEffect,useId,useRef,useSyncExternalStore} from "react"

/** What this device is doing during a response. The owner keeps the track and the recorder.
 *  A modal screen makes the page behind it inert, so it repeats only the controls listed here. */
export type Control={
  kind:"camera"|"recording"|"clip"|"torch", label:string, on?:boolean, stream?:MediaStream, act?:()=>void
}
type Entry=Control & {id:string}
let entries:Entry[]=[]
const watchers=new Set<()=>void>()
function replace(id:string,next:Entry|null){
  entries=entries.filter(e=>e.id!==id)
  if(next)entries=[...entries,next]
  watchers.forEach(notify=>notify())
}

export function usePublished(control:Control|null){
  const id=useId()
  const act=useRef<(()=>void)|undefined>(undefined)
  useEffect(()=>{act.current=control?.act})
  const {kind,label,on,stream}=control??{}
  useEffect(()=>{
    if(!kind)return
    replace(id,{id,kind,label:label!,on,stream,act:()=>act.current?.()})
    return ()=>replace(id,null)
  },[id,kind,label,on,stream])
}

export function useDeviceControls(){
  return useSyncExternalStore(notify=>{watchers.add(notify);return ()=>{watchers.delete(notify)}},()=>entries)
}
