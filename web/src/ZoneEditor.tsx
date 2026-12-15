import {useRef,useState,type PointerEvent} from "react"

type Point=[number,number]
const clamp=(n:number,max:number,min=0)=>Math.max(min,Math.min(Math.round(n),max))
export function zoneKey(stream:MediaStream){
  const s=stream.getVideoTracks()[0].getSettings()
  return ["sc-zone-v2",s.deviceId??s.facingMode,s.width,s.height,screen.orientation?.angle??0].join(":")
}
export function readZone(stream:MediaStream,initial:number[]){
  try {
    const a=JSON.parse(localStorage.getItem(zoneKey(stream))??"null")
    if(Array.isArray(a)&&a.length===5&&a.every(Number.isInteger)&&a[0]>=0&&a[1]>=0&&
      a[2]>=20&&a[3]>=20&&a[0]+a[2]<=640&&a[1]+a[3]<=480&&a[4]>=10&&a[4]<=180)return a as number[]
  } catch { /* Storage may be disabled. */ }
  return [...initial,55]
}

export function ZoneEditor({value,change,remember,draw}:{value:number[],change:(a:number[])=>void,
  remember:(a:number[])=>void,draw:boolean}) {
  const [x,y,w,h,b]=value
  const [anchor,mark]=useState<Point|null>(null)
  const drag=useRef<{id:number,p:Point,start:number[],fixed:Point|null,changed:boolean}|null>(null)
  const corners:Point[]=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
  function point(e:PointerEvent<SVGSVGElement>):Point {
    const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(e.currentTarget.getScreenCTM()!.inverse())
    return [clamp(p.x,640),clamp(p.y,480)]
  }
  function begin(e:PointerEvent<SVGSVGElement>){
    if(drag.current||e.button!==0)return
    const p=point(e),[u,v]=p
    const i=corners.findIndex(([a,c])=>Math.hypot(a-u,c-v)<22)
    const inside=u>x&&u<x+w&&v>y&&v<y+h
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current={id:e.pointerId,p,start:value,changed:false,
      fixed:draw?anchor??p:i>=0?corners[(i+2)%4]:inside?null:p}
  }
  function move(e:PointerEvent<SVGSVGElement>){
    const d=drag.current
    if(!d || d.id!==e.pointerId)return
    const [u,v]=point(e)
    let next:number[]
    if(d.fixed){
      const [a,c]=d.fixed
      if(Math.abs(a-u)<20 || Math.abs(c-v)<20)return
      next=[Math.min(a,u),Math.min(c,v),Math.abs(a-u),Math.abs(c-v),b]
    }else next=[clamp(d.start[0]+u-d.p[0],640-w),clamp(d.start[1]+v-d.p[1],480-h),w,h,b]
    if(!d.changed && next.some((z,i)=>z!==d.start[i])){remember(d.start);d.changed=true}
    change(next)
  }
  function finish(e:PointerEvent<SVGSVGElement>){
    const d=drag.current
    if(!d || d.id!==e.pointerId)return
    move(e)
    mark(draw&&!d.changed?d.p:null)
    drag.current=null
  }
  return <svg viewBox="0 0 640 480" className="zone-edit" tabIndex={0} role="group" aria-label="Draft. Use arrow keys to move, Shift for ten pixels."
    onPointerDown={begin} onPointerMove={move} onPointerUp={finish}
    onPointerCancel={()=>{if(drag.current)change(drag.current.start);drag.current=null;mark(null)}}
    onKeyDown={e=>{
      const dir:Record<string,Point>={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}
      if(!dir[e.key])return
      e.preventDefault()
      const [a,c]=dir[e.key],n=e.shiftKey?10:1
      remember(value);change([clamp(x+a*n,640-w),clamp(y+c*n,480-h),w,h,b])
    }}>
    <rect x={x-b} y={y-b} width={w+2*b} height={h+2*b} rx={b} fill="#ffce6d11" stroke="#ffce6d" strokeDasharray="7 5" strokeWidth="2"/>
    <rect x={x} y={y} width={w} height={h} fill="#75efe51c" stroke="white" strokeWidth="3" style={{cursor:draw?"crosshair":"move"}}/>
    {corners.map(([a,c],i)=><circle key={i} cx={a} cy={c} r="10" fill="white" stroke="#13394b" strokeWidth="3"
      style={{cursor:draw?"crosshair":i%2?"nesw-resize":"nwse-resize"}}/>)}
    {anchor&&<circle cx={anchor[0]} cy={anchor[1]} r="8" fill="#62f5cd"/>}
  </svg>
}

export function NumericZone({value,change,band}:{band:boolean,value:number[],change:(a:number[])=>void}){
  return <div className="zone-fields">{["Left","Top","Width","Height","Band"].slice(0,band?5:4).map((name,i)=>{
    const hi=[640-value[2],480-value[3],640-value[0],480-value[1],180][i]
    const lo=[0,0,20,20,10][i]
    return <label key={name}>{name}
      <input type="number" inputMode="numeric" min={lo} max={hi} value={value[i]}
        onFocus={e=>e.target.select()} onChange={e=>{
          const next=value.slice()
          next[i]=clamp(+e.target.value,hi,lo);change(next)
        }}/>
    </label>
  })}</div>
}

export function Torch({stream}:{stream:MediaStream}) {
  const [on,set]=useState(false),[failed,fail]=useState(false)
  const track=stream.getVideoTracks()[0]
  const caps=track.getCapabilities?.() as {torch?:boolean}|undefined
  if(!caps?.torch || failed)return <p className="hint">Torch unavailable · Use ambient lighting.</p>
  return <button className="secondary" aria-pressed={on} onClick={async()=>{
    try{
      await track.applyConstraints({advanced:[{torch:!on} as MediaTrackConstraintSet]})
      set(!on)
    }catch{fail(true)}
  }}>Torch {on?"on":"off"}</button>
}
