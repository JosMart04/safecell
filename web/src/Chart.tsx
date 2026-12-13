import {Activity, ChevronDown} from "lucide-react"
import {useState} from "react"
import type {Point, Row} from "./data"

type Props = {row: Row | null, points: Point[], lock?: number}
const width = 800, height = 190
const age = (v: number | null | undefined) => v == null ? "—" : String(v)

export function Chart({row, points, lock}: Props) {
  const [windowMs, change] = useState(8000)
  const [hover, setHover] = useState<number | null>(null)
  const limit = row?.limit || 100
  const end = row?.ms ?? 0
  const x = (ms: number) => width * (1 - (end - ms) / windowMs)
  const y = (val: number) => height * (1 - Math.min(val / (2 * limit), 1))
  const visible = points.filter(p => p[0] > end - windowMs && p[0] <= end)
  const focus = hover == null ? null : visible.reduce<Point | null>((a, p) =>
    a == null || Math.abs(x(p[0])-hover) < Math.abs(x(a[0])-hover) ? p : a, null)
  const line = (axis: 1 | 2) => visible.filter(p => p[axis] !== null)
    .map(p => x(p[0]).toFixed(2) + "," + y(p[axis]!).toFixed(2)).join(" ")
  return <section className="panel chart">
    <div className="heading"><h2><Activity/>Signal freshness</h2>
      <label className="select">
        <select aria-label="Chart window" value={windowMs} onChange={e=>change(+e.target.value)}>
          {[2,4,8].map(n=><option key={n} value={n*1000}>Last {n} s</option>)}
        </select><ChevronDown size={14}/>
      </label>
    </div>
    <div className="legend">
      <div><span><i className="dot amber"/>Sample age</span><strong>{age(row?.sample)} <small>ms</small></strong></div>
      <div><span><i className="dot mint"/>Heartbeat age</span><strong>{age(row?.heartbeat)} <small>ms</small></strong></div>
      <span className="limit"><i/>Expiry at {limit} ms</span>
    </div>
    <div className="plot" onPointerMove={e=>{
      const r = e.currentTarget.getBoundingClientRect()
      setHover((e.clientX-r.left)/r.width*width)
    }} onPointerLeave={()=>setHover(null)}>
      {[0,1,2,3,4].map(i=><span key={i} className="axis-y" style={{top: i*25+"%"}}>{(4-i)*limit/2}{!i && "+"}</span>)}
      {[0,1,2,3,4].map(i=><span key={i} className="axis-x" style={{left: i*25+"%"}}>
        {i===4 ? (lock ? "Cursor" : "Now") : "−"+(4-i)*windowMs/4000+"s"}</span>)}
      <svg viewBox="0 0 800 190" preserveAspectRatio="none" role="img" aria-label="QNX sample and heartbeat ages in milliseconds">
        <defs><linearGradient id="fill" x1="0" x2="0" y1="0" y2="1">
          <stop stopColor="#fbb858" stopOpacity=".21"/><stop offset="1" stopColor="#fbb858" stopOpacity="0"/>
        </linearGradient></defs>
        {[0,1,2,3,4].map(i=><g key={i}>
          <path d={`M0 ${i*height/4}H800 M${i*200} 0V190`} stroke="#29333d" vectorEffect="non-scaling-stroke"/>
        </g>)}
        <path d="M0 95H800" stroke="#ff806f" strokeDasharray="6 5" vectorEffect="non-scaling-stroke"/>
        {!!visible.length && <polygon points={x(visible[0][0])+",190 "+line(1)+" 800,190"} fill="url(#fill)"/>}
        {([1,2] as const).map(a=><polyline key={a} points={line(a)} fill="none"
          stroke={a===1?"#ffbd60":"#5ce1bc"} strokeWidth="2" strokeLinejoin="round" vectorEffect="non-scaling-stroke"/>)}
        {lock && <path d={"M"+x(lock)+" 0V190"} stroke="#ff806f" strokeWidth={3}/>}
        {focus && <path d={"M"+x(focus[0])+" 0V190"} stroke="#fff" opacity=".6"/>}
      </svg>
      {focus && <div className="tooltip" style={{left: Math.min(70, x(focus[0])/8)+"%"}}>
        {end-focus[0]} ms ago<br/><b className="amber">Sample {age(focus[1])} ms</b><br/>
        <b className="mint">Heartbeat {age(focus[2])} ms</b></div>}
      {!row && <strong className="absent">Waiting for QNX telemetry</strong>}
    </div>
  </section>
}
