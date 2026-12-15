import {useEffect,useRef,useState} from "react"
import {captureClip,hasTorch,responseKey,setTorch,TORCH_MS} from "./responseEffects"
import {usePublished} from "./deviceControls"
import type {Frame} from "./data"

function Light({track,incident}:{track:MediaStreamTrack,incident:string}){
  const [manual,choose]=useState(false)
  const [suppressed,skip]=useState("")
  const [status,show]=useState("Torch off")
  const supported=hasTorch(track)
  const automatic=!!incident && suppressed!==incident
  const wanted=manual||automatic
  const queue=useRef(Promise.resolve())
  useEffect(()=>{
    if(!incident)return
    const timer=setTimeout(()=>skip(incident),TORCH_MS)
    return ()=>clearTimeout(timer)
  },[incident])
  useEffect(()=>{
    if(!supported)return
    let live=true
    // Serialize changes so a delayed torch-on cannot undo cleanup.
    queue.current=queue.current.then(async()=>{
      if(!live)return
      try{
        const result=await setTorch(track,wanted)
        if(live)show(result===undefined?(wanted?"Torch requested":"Off requested"):(result?"Torch on":"Torch off"))
      }catch{if(live)show("Torch unavailable")}
    })
    return ()=>{
      live=false
      if(wanted)queue.current=queue.current.then(async()=>{try{await setTorch(track,false)}catch{/* Track closed. */}})
    }
  },[supported,track,wanted])
  function flip(){
    if(incident)skip(wanted?incident:"")
    choose(!wanted && !incident)
  }
  usePublished(supported?{kind:"torch",label:status,on:wanted,act:flip}:null)
  if(!supported)return <small>Torch unavailable · Use ambient light.</small>
  return <button className="secondary" aria-pressed={wanted} onClick={flip}>{status} · {wanted?"Switch off":"Switch on"}</button>
}

/** One recorder on the device that owns the track. Never upload a clip. */
export function IncidentMedia({frame,stream,phone}:{frame:Frame,stream:MediaStream|null,phone:boolean}){
  const track=stream?.getVideoTracks()[0]
  const key=responseKey(frame)
  const [enabled,enable]=useState(false)
  const [recording,record]=useState(false)
  const [error,notify]=useState(false)
  const [clip,save]=useState<{url:string,name:string}|null>(null)
  const seen=useRef("")
  const stop=useRef<(()=>void)|null>(null)
  const alive=useRef(false)
  useEffect(()=>{
    alive.current=true
    return ()=>{alive.current=false;stop.current?.()}
  },[])
  useEffect(()=>()=>{if(clip)URL.revokeObjectURL(clip.url)},[clip])
  useEffect(()=>{
    if(!track)enable(false)
    if(!key || !track || !enabled){stop.current?.();return}
    if(seen.current===key || stop.current || clip)return
    seen.current=key
    notify(false)
    try{
      stop.current=captureClip(track,blob=>{
        stop.current=null
        if(!alive.current)return
        record(false)
        if(!blob){notify(true);return}
        const name="safecell-"+key+"-"+(phone?"phone":"laptop")+(blob.type.startsWith("video/mp4")?".mp4":".webm")
        save({url:URL.createObjectURL(blob),name})
      })
      record(true)
    }catch{notify(true)}
    return ()=>stop.current?.()
  },[key,track,enabled,phone,clip])
  usePublished(track && stream?{kind:"camera",label:"Camera open",stream}:null)
  usePublished(recording?{kind:"recording",label:"Recording",act:()=>stop.current?.()}:null)
  usePublished(clip?{kind:"clip",label:"Clip ready"}:null)
  if(!track && !clip && !error && !recording)return null
  return <div className="incident-media">
    {phone && track && <Light key={track.id} track={track} incident={key}/>}
    {track && typeof MediaRecorder!=="undefined" && <label>
      <input type="checkbox" checked={enabled} disabled={!!key && !enabled}
        onChange={e=>enable(e.target.checked)}/> Record incident video · 8 s max · No audio
    </label>}
    {track && typeof MediaRecorder==="undefined" && <small>Video recording unavailable</small>}
    {recording && <button className="secondary clip-stop" onClick={()=>stop.current?.()}>● Recording · Stop clip</button>}
    {clip && <><a download={clip.name} href={clip.url}>Save local clip</a>
      <button className="secondary" onClick={()=>{seen.current=key;save(null)}}>Discard</button>
      <small>New clips paused until discarded. Save before closing this page.</small></>}
    {error && <small>Clip unavailable. The exercise continues.</small>}
    {track && !clip && <small>Only with everyone's consent. Video stays in this tab until saved.</small>}
  </div>
}
