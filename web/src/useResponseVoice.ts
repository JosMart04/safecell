import {useEffect,useRef,useState} from "react"
import type {Topic} from "./assistance"
import topics from "./guide.json"
import {SPEECH_BREAK_MS} from "./responseEffects"

export const sequence:Topic[]=["safety","bleeding","part","support"]

/** Presentation only. The same response key spans CHECK, HELP and NO_REPLY. */
export function useResponseVoice(incident:string,reading:boolean,phone:boolean){
  const audio=useRef<HTMLAudioElement>(null)
  const [index,step]=useState(0)
  const [muted,mute]=useState(phone)
  const [state,show]=useState<"idle"|"playing"|"pause"|"blocked"|"elsewhere"|"done">("idle")
  const cursor=useRef(0)
  const version=useRef(0)
  const delay=useRef<number|undefined>(undefined)
  const release=useRef<(()=>void)|null>(null)
  const utterance=useRef<SpeechSynthesisUtterance|null>(null)

  function halt(){
    version.current++
    clearTimeout(delay.current)
    const a=audio.current
    if(a){a.onended=null;a.pause()}
    if(utterance.current){
      utterance.current.onend=null
      utterance.current.onerror=null
      utterance.current=null
      window.speechSynthesis?.cancel()
    }
    release.current?.()
    release.current=null
  }

  function play(i:number){
    const a=audio.current
    if(!incident || !a || reading)return
    halt()
    const attempt=version.current
    cursor.current=i
    function finish(result:"blocked"|"done"){
      if(attempt!==version.current)return
      show(result)
      halt()
    }
    function read(n:number){
      if(!a || version.current!==attempt)return
      cursor.current=n
      step(n);show("playing")
      const next=()=>{
        if(attempt!==version.current)return
        a.onended=null
        utterance.current=null
        if(n+1===sequence.length){finish("done");return}
        show("pause")
        delay.current=window.setTimeout(()=>read(n+1),SPEECH_BREAK_MS)
      }
      a.onended=next
      a.src="/audio/help-"+sequence[n]+".wav"
      a.playbackRate=.94
      void a.play().catch(()=>{
        if(version.current!==attempt)return
        a.onended=null
        const synth=window.speechSynthesis
        const voice=synth?.getVoices().find(v=>v.localService && v.lang.startsWith("en"))
        if(!voice){finish("blocked");return}
        const speech=new SpeechSynthesisUtterance(topics[sequence[n]].text)
        utterance.current=speech
        speech.voice=voice;speech.rate=.9
        speech.onend=next
        speech.onerror=()=>finish("blocked")
        synth.speak(speech)
      })
    }
    if(!navigator.locks){if(!document.hidden)read(i);else show("elsewhere");return}
    // Do not queue a second narration behind the tab that already owns this one.
    void navigator.locks.request("safecell-voice",{ifAvailable:true},lock=>{
      if(attempt!==version.current)return
      if(!lock){show("elsewhere");return}
      return new Promise<void>(resolve=>{release.current=resolve;read(i)})
    }).catch(()=>finish("blocked"))
  }

  useEffect(()=>{
    cursor.current=0;step(0);show("idle");mute(phone)
  },[incident,phone])
  useEffect(()=>{
    if(incident && !reading && !muted)play(cursor.current)
    return halt
  },[incident,reading,muted])

  function select(i:number){
    cursor.current=i
    if(muted)mute(false)
    else play(i)
  }
  const active=state==="playing" || state==="pause"
  function toggle(){
    if(active){halt();mute(true);show("idle")}
    else select(state==="done"?0:index)
  }
  return {audio,index,state,active,toggle,select}
}
