import type {Frame} from "./data"

export const CLIP_MS = 8000
export const TORCH_MS = 90000
export const SPEECH_BREAK_MS = 4000

/** Derived from a QNX response, never from screen position, a replay or a local timer. */
export function responseKey(frame?:Frame):string {
  const row=frame?.current
  if(!frame?.connected || frame.profile!=="SUPERVISED" || frame.lab_running ||
     frame.controller?.origin!=="SIMULATION" || row?.b!=="LOCKED" || row.permit!==0 ||
     !row.response_id || !["CHECK","HELP","NO_REPLY"].includes(row.response??""))return ""
  return frame.run_id+"-"+row.response_id
}

export function captureClip(track:MediaStreamTrack,finish:(blob:Blob|null)=>void){
  if(track.kind!=="video" || track.readyState!=="live")throw Error("Missing video track")
  const mime=["video/webm;codecs=vp8","video/webm","video/mp4"].find(t=>MediaRecorder.isTypeSupported(t))
  const recorder=new MediaRecorder(new MediaStream([track]),{mimeType:mime,videoBitsPerSecond:650000})
  const chunks:Blob[]=[]
  let ended=false, size=0
  function stop(){
    clearTimeout(limit)
    if(recorder.state!=="inactive")recorder.stop()
  }
  function done(ok:boolean){
    if(ended)return
    ended=true
    clearTimeout(limit)
    track.removeEventListener("ended",stop)
    finish(ok && chunks.length?new Blob(chunks,{type:recorder.mimeType||chunks[0].type}):null)
  }
  recorder.ondataavailable=({data})=>{
    size+=data.size
    if(size>4*1024*1024){stop();done(false);return}
    if(!ended && data.size)chunks.push(data)
  }
  recorder.onerror=()=>{stop();done(false)}
  recorder.onstop=()=>done(true)
  recorder.start(500)
  const limit=setTimeout(stop,CLIP_MS)
  track.addEventListener("ended",stop,{once:true})
  return stop
}

export function hasTorch(track:MediaStreamTrack){
  return (track.getCapabilities?.() as {torch?:boolean}|undefined)?.torch===true
}

export async function setTorch(track:MediaStreamTrack,on:boolean){
  if(!hasTorch(track) || track.readyState!=="live")throw Error("Torch unavailable")
  await track.applyConstraints({advanced:[{torch:on} as MediaTrackConstraintSet]})
  const reported=(track.getSettings() as {torch?:boolean}).torch
  if(reported!==undefined && reported!==on)throw Error("Torch setting rejected")
  return reported
}
