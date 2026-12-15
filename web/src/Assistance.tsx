import {useEffect, useRef, useState} from "react"
import {ArrowUpRight, BookOpen, CircleAlert, Phone, RotateCcw, Search, Volume2, VolumeX} from "lucide-react"
import guide from "./guide.json"
import {match, sources, topics, type Topic} from "./assistance"

type Mode="help"|"drill"
export function Assistance() {
  const [mode,begin]=useState<Mode|null>(null)
  const [topic,choose]=useState<Topic>("safety")
  const [voice,sound]=useState(true)
  const [notice,note]=useState("")
  const [suggestion,suggest]=useState<Topic|null>(null)
  const [unknown,unclear]=useState(false)
  const player=useRef<HTMLAudioElement>(null)
  const request=useRef(0)
  function stop() {
    request.current++
    player.current?.pause()
    window.speechSynthesis?.cancel()
  }
  useEffect(()=>()=>stop(),[])
  function read(key:Topic, kind:Mode) {
    stop(); note("")
    const id=request.current
    const audio=player.current!
    audio.src="/audio/"+kind+"-"+key+".wav"
    audio.play().catch(()=>{
      if(id!==request.current)return
      const synth=window.speechSynthesis
      const local=synth?.getVoices().find(v=>v.localService && v.lang.startsWith("en"))
      if(!local){note("Voice unavailable. Read the steps on screen.");return}
      const utterance=new SpeechSynthesisUtterance((kind==="drill"?"Practice only. No emergency call was made. ":"")+guide[key].text)
      utterance.voice=local
      synth.speak(utterance)
    })
  }
  function select(key:Topic,kind:Mode) {
    begin(kind);choose(key);suggest(null);unclear(false)
    if(voice) read(key,kind)
  }
  const step=guide[topic]
  return <section className="panel aid">
    <audio ref={player} preload="none"/>
    <div className="heading"><h2><CircleAlert/>First aid guide</h2>
      <button className="link" aria-pressed={voice} onClick={()=>{
        stop();sound(!voice);note("");if(!voice && mode) read(topic,mode)
      }}>{voice?<Volume2/>:<VolumeX/>}Voice {voice?"on":"off"}</button>
    </div>
    <div className="urgent"><Phone/> <div><b>Lima, Peru · SAMU 106</b>
      <p>In an emergency, call 106 now from a phone. Do not wait for this page. Follow the dispatcher.</p></div></div>
    {!mode?<div className="intro">
      <h3>Do you need emergency guidance?</h3>
      <p>Stay clear of hazards. Ask someone nearby to call if you cannot. This guide does not contact emergency services or use a microphone.</p>
      <button className="real" onClick={()=>select("safety","help")}>Yes, an accident happened</button>
      <button className="secondary" onClick={()=>select("safety","drill")}>Start practice drill · No call</button>
      <p>Voice starts after confirmation. The steps are fixed and source-linked. The local search only suggests topics.</p>
    </div>:<>
      {mode==="drill"?<div className="drill">PRACTICE ONLY · No emergency call placed. Rehearse asking a helper to call 106.</div>:
      <div className="dial"><a className="real" href="tel:106"><Phone/>Open dialer for 106</a>
        <p>Confirm on a phone. This page cannot place or verify a call. If the dialer fails, dial 106 manually.</p></div>}
      <div className="aidstep" aria-live="polite">
        <h3>{step.title}</h3>
        <p>{step.text}</p>
        <div className="refs">{step.refs.map(id=><a key={id} href={sources[id][1]} target="_blank" rel="noopener noreferrer">
          <BookOpen/>{sources[id][0]}<ArrowUpRight/></a>)}</div>
      </div>
      <div className="aidcontrols">
        <button className="link" onClick={()=>{sound(true);read(topic,mode)}}><Volume2/>Read aloud</button>
        <button className="link" onClick={()=>{stop();begin(null);choose("safety");note("");suggest(null);unclear(false)}}><RotateCcw/>End guide</button>
      </div>
      {notice && <p role="status">{notice}</p>}
      <h3>What do you need help with?</h3>
      <div className="topics">{topics.map(t=><button key={t} className={t===topic?"selected":""}
        onClick={()=>select(t,mode)}>{guide[t].title}</button>)}</div>
      <form className="lookup" onSubmit={e=>{
        e.preventDefault()
        const value=match(String(new FormData(e.currentTarget).get("question")))
        suggest(value);unclear(!value);e.currentTarget.reset()
      }}>
        <input aria-label="Find first aid guidance" name="question" maxLength={120} autoComplete="off" spellCheck={false}
          placeholder="Ask about bleeding, a severed finger…" required/>
        <button className="secondary"><Search/>Find</button>
      </form>
      {suggestion && <button className="link suggestion" onClick={()=>select(suggestion,mode)}>Open suggested topic · {guide[suggestion].title}</button>}
      {unknown && <p role="status">No clear match. Choose a topic above or ask the dispatcher. In an emergency, call 106.</p>}
    </>}
    <p className="hint">Educational support only. No diagnosis, dispatch or recording. Keep personal details out of search.</p>
    <a className="link" href={sources.samu[1]} target="_blank" rel="noopener noreferrer">Verify 106 with Peru’s Ministry of Health <ArrowUpRight/></a>
  </section>
}
