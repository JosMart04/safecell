const video=document.querySelector("video")
const label=document.querySelector("#status")
const start=document.querySelector("#start")
const stop=document.querySelector("#stop")
// The Windows launcher passes the token in the fragment. A plain USB forward pairs from this origin.
let key=location.hash.slice(1)
history.replaceState(null,"",location.pathname)
let source, socket, timer, expiry, busy=false
function end(message){
  clearTimeout(timer)
  clearTimeout(expiry)
  source?.getTracks().forEach(track=>track.stop())
  source=null
  video.srcObject=null
  const old=socket
  socket=null
  old?.close()
  label.textContent=message
  start.hidden=!key
  stop.hidden=true
}
async function begin(){
  if(busy)return
  if(!key){
    try{
      const reply=await fetch("/api/v1/bench/pair/phone",{cache:"no-store"})
      if(reply.ok)key=(await reply.json()).token
    }catch{}
  }
  if(!key){label.textContent="Open this page on 127.0.0.1 through the USB forward";start.hidden=false;stop.hidden=true;return}
  busy=true
  start.hidden=true
  stop.hidden=false
  label.textContent="Allow rear camera access"
  try{
    const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"},
      width:{ideal:640},height:{ideal:480},frameRate:{ideal:24}},audio:false})
    if(stop.hidden){stream.getTracks().forEach(t=>t.stop());return}
    source=stream
    video.srcObject=stream
    await video.play()
    label.textContent="Waiting for QNX…"
    const ws=socket=new WebSocket("ws://"+location.host+"/api/v1/bench/input/phone")
    ws.onopen=()=>ws.send(key)
    const canvas=document.createElement("canvas")
    canvas.width=320
    canvas.height=240
    const ctx=canvas.getContext("2d",{willReadFrequently:true})
    const packet=new Uint8Array(8+320*240*4)
    const header=new DataView(packet.buffer)
    let frame=0,first=-1,last=-1
    function wait(ms){
      clearTimeout(timer)
      timer=setTimeout(()=>end("USB timeout"),ms)
    }
    function request(){
      if(ws!==socket)return
      const send=(id,time)=>{
        if(ws!==socket || ws.readyState!==1)return
        if(id<=frame || time<=last || video.readyState<2){request();return}
        if(first<0)first=time
        frame=id;last=time
        const w=video.videoWidth,h=video.videoHeight,s=Math.min(w/320,h/240)
        ctx.drawImage(video,(w-320*s)/2,(h-240*s)/2,320*s,240*s,0,0,320,240)
        header.setUint32(0,id,true)
        header.setUint32(4,time-first,true)
        packet.set(ctx.getImageData(0,0,320,240).data,8)
        ws.send(packet)
      }
      if(video.requestVideoFrameCallback)video.requestVideoFrameCallback((_,m)=>send(m.presentedFrames,Math.round(m.mediaTime*1000)))
      else requestAnimationFrame(()=>send(video.getVideoPlaybackQuality().totalVideoFrames,Math.round(video.currentTime*1000)))
    }
    wait(18000)
    expiry=setTimeout(()=>end("Test completed"),300000)
    ws.onmessage=e=>{
      if(socket!==ws)return
      label.textContent=e.data==="READY"?"USB connected":JSON.parse(e.data).vision
      wait(4000)
      request()
    }
    ws.onclose=()=>{if(socket===ws)end("USB disconnected")}
    stream.getVideoTracks()[0].onended=()=>end("Camera disconnected")
  }catch{end("Camera unavailable. Check permission.")}
  finally{busy=false}
}
stop.onclick=()=>end("Camera stopped")
start.onclick=begin
window.onpagehide=()=>end("Camera stopped")
document.addEventListener("visibilitychange",()=>{if(document.hidden && source)end("Camera stopped")})
async function launch(){
  if(!key && location.port==="8139"){
    try{
      const status=await fetch("/api/v1/status",{cache:"no-store"})
      if(status.ok && (await status.json()).profile==="SUPERVISED"){
        location.replace("/")
        return
      }
    }catch{}
  }
  begin()
}
launch()
