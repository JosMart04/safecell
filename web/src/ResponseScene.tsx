import type {ReactNode} from "react"

/* Pictograms in the style of safe condition signs. They illustrate the reviewed sentence beside them.
 * They never show an injury in detail and never report what the camera or QNX observed. */
const limb={fill:"none",strokeLinecap:"round",strokeLinejoin:"round"} as const

function Person({x,y=344,flip,children,className}:{x:number,y?:number,flip?:boolean,children?:ReactNode,className?:string}){
  return <g transform={`translate(${x} ${y})${flip?" scale(-1 1)":""}`}><g className={className}>
    <circle cy="-196" r="24"/>
    <path {...limb} d="M0 -146V-92" stroke="currentColor" strokeWidth="46"/>
    <g className="leg-a"><path {...limb} d="M-12 -84L-14 -10" stroke="currentColor" strokeWidth="21"/></g>
    <g className="leg-b"><path {...limb} d="M12 -84L14 -10" stroke="currentColor" strokeWidth="21"/></g>
    {children??<path {...limb} d="M-27 -146L-38 -86M27 -146L38 -86" stroke="currentColor" strokeWidth="15"/>}
  </g></g>
}
const Caller=({x}:{x:number})=><Person x={x}>
  <path {...limb} d="M-27 -146L-38 -86M27 -146L54 -156L36 -190" stroke="currentColor" strokeWidth="15"/>
  <rect x="24" y="-214" width="13" height="38" rx="4" fill="var(--sign-yellow)" transform="rotate(10 30 -196)"/>
</Person>

function Helper({x,flip}:{x:number,flip?:boolean}){
  return <g transform={`translate(${x} 344)${flip?" scale(-1 1)":""}`}>
    <circle cx="-8" cy="-148" r="23"/>
    <path {...limb} d="M0 -102L8 -56" stroke="currentColor" strokeWidth="42"/>
    <path {...limb} d="M4 -46L-38 -14M-38 -10H26" stroke="currentColor" strokeWidth="20"/>
    <path {...limb} d="M-10 -106L-72 -78" stroke="currentColor" strokeWidth="15"/>
  </g>
}

function Saw(){
  return <g>
    <g transform="translate(168 226)"><g className="blade">
      <circle r="70" fill="var(--sign-yellow)"/>
      <circle r="74" fill="none" stroke="var(--sign-yellow)" strokeWidth="14" strokeDasharray="13 16"/>
      <circle r="12" fill="var(--sign-deep)"/><path d="M0 -50V-26M43 25L23 13M-43 25L-23 13" stroke="var(--sign-deep)" strokeWidth="9" strokeLinecap="round"/>
    </g></g>
    <path d="M36 226H300V252H36Z"/><path d="M58 252H92V344H58ZM244 252H278V344H244Z"/>
    <path d="M104 240H232V306Q232 316 222 316H114Q104 316 104 306Z"/><path d="M134 284H202" stroke="var(--sign-green)" strokeWidth="9" strokeLinecap="round"/>
  </g>
}

function Hand({glove,children}:{glove?:boolean,children?:ReactNode}){
  return <g>
    {!glove && <rect x="-38" y="54" width="76" height="140" rx="8"/>}
    <rect x="-58" y="-34" width="116" height="104" rx="30"/>
    <path {...limb} d="M-44 -20V-92M-15 -24V-116M15 -24V-110M44 -20V-84M-46 34L-92 -10" stroke="currentColor" strokeWidth="26"/>
    {glove && <rect x="-46" y="58" width="92" height="30" rx="9"/>}{children}
  </g>
}

const No=({x,y,r=64}:{x:number,y:number,r?:number})=><g transform={`translate(${x} ${y})`}><g className="stamp" fill="none" stroke="var(--sign-red)" strokeWidth="15">
  <circle r={r}/><path d={`M${-r*.707} ${-r*.707}L${r*.707} ${r*.707}`}/></g></g>

const Forearm=()=><g>
  <path d="M-10 262H430Q470 262 486 244L520 214Q536 202 546 216Q552 226 544 238L526 262H646Q664 262 664 279T646 296H664Q682 296 682 312T664 329H650Q664 330 664 344T646 358H470Q440 358 420 350H-10Z"/>
</g>

const Gauze=({x,small}:{x:number,small?:boolean})=><g transform={`translate(${x} 258)${small?" scale(.8 1)":""}`}>
  <rect x="-88" y="-40" width="176" height="80" rx="9" fill="var(--sign-cream)"/>
  <path d="M-56 -38V38M-28 -38V38M0 -38V38M28 -38V38M56 -38V38M-86 -13H86M-86 13H86" stroke="#bdb88f" strokeWidth="3"/></g>

/* Seen from above. The palm covers the gauze and stays there. */
const Presser=({x,turn=0,flip}:{x:number,turn?:number,flip?:boolean})=><g transform={`translate(${x} 250) rotate(${180+turn}) scale(${flip?-.86:.86} .86)`}
  color="var(--sign-water)" fill="var(--sign-water)"><rect x="-42" y="50" width="84" height="290"/>
  <Hand glove/><path {...limb} d="M-29 -22V-60M0 -24V-62M29 -22V-60" stroke="var(--sign-deep)" strokeWidth="4" opacity=".4"/></g>

const Cloth=()=><g>
  <path d="M-62 -30Q-58 -52 -34 -50L40 -56Q62 -56 64 -34L68 26Q68 50 44 50L-40 54Q-66 54 -66 30Z" fill="var(--sign-water)"/>
  <path {...limb} d="M-50 -18Q0 -2 54 -22M-52 18Q0 34 56 14M-18 -44L-8 46" stroke="var(--sign-deep)" strokeWidth="4" opacity=".45"/>
</g>

const Bag=({open}:{open?:boolean})=><g>
  <rect x="-84" y="-92" width="168" height="196" rx="16" fill="#fff" fillOpacity=".2" stroke="currentColor" strokeWidth="7"/>
  <g transform="translate(0 28)"><g className={open?"into":""}><Cloth/></g></g>
  <path className={open?"zip":""} d="M-72 -62H72" stroke="var(--sign-yellow)" strokeWidth="13" strokeLinecap="round" pathLength="1"/>
</g>

const Cross=({x,y,s=1}:{x:number,y:number,s?:number})=><g transform={`translate(${x} ${y}) scale(${s})`}><g className="beat-soft">
  <rect x="-48" y="-48" width="96" height="96" rx="14"/><path d="M0 -30V30M-30 0H30" stroke="var(--sign-green)" strokeWidth="20"/></g></g>

const Label=({x,y,children,small}:{x:number,y:number,children:ReactNode,small?:boolean})=>
  <text x={x} y={y} textAnchor="middle" className={small?"label small":"label"}>{children}</text>

const scenes:Record<string,()=>ReactNode>={
  away:()=><>
    <Saw/>
    <path className="limit-line" d="M392 120V344" stroke="var(--sign-yellow)" strokeWidth="9" strokeDasharray="20 15" strokeLinecap="round"/>
    <Person x={560} className="step-back"/>
    <path className="chevrons" {...limb} d="M422 172l22 22-22 22M456 172l22 22-22 22" stroke="currentColor" strokeWidth="10" opacity=".75"/>
  </>,
  call:()=><>
    <Caller x={176}/>
    <g className="rings" {...limb} stroke="currentColor" strokeWidth="9">
      <path d="M262 128q18 24 0 48"/><path d="M288 112q32 40 0 80"/><path d="M314 96q46 56 0 112"/></g>
    <g transform="translate(508 206)">
      <rect x="-94" y="-156" width="188" height="300" rx="28"/>
      <rect x="-78" y="-128" width="156" height="230" rx="8" fill="var(--sign-deep)"/>
      <circle cy="123" r="11" fill="var(--sign-green)"/>
      <text y="-28" textAnchor="middle" className="dial-number">{"106".split("").map((n,i)=><tspan key={i} className={"digit d"+i}>{n}</tspan>)}</text>
      <text y="10" textAnchor="middle" className="label small">SAMU · Lima</text>
      <g className="beat-soft"><circle cy="60" r="26" fill="#2fae7b"/><path d="M-11 53q0 19 22 19l4-7-9-6-4 3q-4-2-6-6l3-4-5-9q-5 3-5 10Z"/></g>
    </g>
  </>,
  tell:()=><>
    <Caller x={150}/>
    <g className="bubble first"><path d="M262 62h172q22 0 22 22v124q0 22-22 22H300l-36 26 4-26h-6q-22 0-22-22V84q0-22 22-22Z"/>
      <g className="drop" fill="var(--sign-green)"><path d="M348 88c-26 0-44 18-44 42 0 30 44 70 44 70s44-40 44-70c0-24-18-42-44-42Z"/><circle cx="348" cy="130" r="16" fill="#fff"/></g><Label x={348} y={296}>Where you are</Label></g>
    <g className="bubble second"><path d="M502 62h172q22 0 22 22v124q0 22-22 22H502q-22 0-22-22V84q0-22 22-22Z"/>
      <path d="M588 92L644 194H532Z" fill="var(--sign-yellow)" stroke="var(--sign-deep)" strokeWidth="8" strokeLinejoin="round"/>
      <path d="M588 128v30M588 174v1" stroke="var(--sign-deep)" strokeWidth="11" strokeLinecap="round"/><Label x={588} y={296}>What happened</Label></g>
  </>,
  gloves:()=><>{[-1,1].map(side=><g key={side} transform={`translate(${360+side*134} 196) scale(${side*-1.12} 1.12)`}>
    <Hand/><g className="glove-on" color="var(--sign-water)" fill="var(--sign-water)"><Hand glove/></g></g>)}</>,
  press:()=><>
    <g transform="translate(0 -52)"><Forearm/></g>
    <path d="M284 258q26 -12 52 0" {...limb} stroke="var(--sign-red)" strokeWidth="9"/>
    <g className="pad"><Gauze x={310}/></g>
    <g className="push"><Presser x={310}/></g>
    <g className="steady" {...limb} stroke="var(--sign-yellow)" strokeWidth="13"><path d="M444 70V140M420 118l24 24 24-24"/><path d="M176 70V140M152 118l24 24 24-24"/></g>
    <g className="steady"><rect x="520" y="62" width="172" height="58" rx="10" fill="var(--sign-deep)"/><path className="hold-line" pathLength="1" d="M540 106H672" stroke="var(--sign-yellow)" strokeWidth="6" strokeLinecap="round"/><Label x={606} y={93} small>Keep holding</Label></g>
  </>,
  object:()=><>
    <g transform="translate(0 -52)"><Forearm/></g>
    <g className="side-left"><Gauze x={196} small/><Presser x={196} turn={7}/></g>
    <g className="side-right"><Gauze x={424} small/><Presser x={424} turn={-7} flip/></g>
    <path d="M296 276L286 132L312 108L332 142L324 276Q310 286 296 276Z" fill="#9fb2ab" stroke="var(--sign-deep)" strokeWidth="6" strokeLinejoin="round"/>
    <g transform="translate(616 108)"><path {...limb} d="M0 32V-28M-21 -8L0 -31L21 -8" stroke="currentColor" strokeWidth="13"/></g><No x={616} y={108} r={54}/>
  </>,
  care:()=><Care/>,
  together:()=><Care bag/>,
  reach:()=><>
    <Saw/>
    <g transform="translate(520 190) rotate(-90)"><g className="withdraw"><Hand/></g></g>
    <No x={408} y={190} r={84}/>
  </>,
  pull:()=><>
    <g transform="translate(280 206) scale(1.15)"><Hand><rect x="-1" y="-84" width="32" height="30" rx="5" fill="var(--sign-cream)" stroke="var(--sign-deep)" strokeWidth="4"/></Hand></g>
    <g transform="translate(470 150)"><path {...limb} d="M-34 34L34 -34M-6 -36H36V6" stroke="currentColor" strokeWidth="15"/></g><No x={470} y={150} r={78}/>
    <Label x={470} y={274}>Do not pull</Label>
  </>,
  wrap:()=><>
    <g transform="translate(176 178) scale(1.25)"><g className="fold"><Cloth/></g>
      <g className="drips" fill="var(--sign-water)"><path d="M-40 76q10 14 0 20-10-6 0-20ZM4 80q10 14 0 20-10-6 0-20ZM44 74q10 14 0 20-10-6 0-20Z"/></g></g>
    <path className="chevrons" {...limb} d="M318 166l26 26-26 26M358 166l26 26-26 26" stroke="currentColor" strokeWidth="12"/>
    <g transform="translate(530 178) scale(1.1)"><Bag open/></g>
    <Label x={176} y={344}>Clean damp cloth</Label><Label x={530} y={344}>Sealed bag</Label>
  </>,
  cool:()=><>
    <g className="lower"><g transform="translate(262 168) scale(.94)"><Bag/></g></g>
    <path d="M70 196H454L426 324Q422 344 400 344H124Q102 344 98 324Z" fill="var(--sign-water)" fillOpacity=".78"/>
    <g className="ice" fill="#fff" stroke="var(--sign-water)" strokeWidth="5">{[[96,186,-8],[152,204,14],[338,202,-12],[392,184,10],[124,252,20],[378,256,-16]].map(([x,y,a])=>
      <rect key={x} x={x} y={y} width="42" height="42" rx="8" transform={`rotate(${a} ${x+21} ${y+21})`}/>)}</g>
    <path {...limb} d="M56 192H468M72 198L98 326Q102 346 124 346H400Q422 346 428 326L452 198" stroke="currentColor" strokeWidth="11"/>
    <g transform="translate(598 196)"><g transform="translate(0 -36) scale(.62)"><Cloth/></g>
      <g fill="#fff" opacity=".9">{[-48,-14,20].map((x,i)=><rect key={x} x={x} y={i%2?4:0} width="30" height="30" rx="6"/>)}</g></g>
    <No x={598} y={184} r={72}/>
    <Label x={598} y={300} small>Off ice, out of water</Label>
  </>,
  warm:()=><>
    <g transform="translate(150 344)"><circle cy="-30" r="25"/>
      <path {...limb} d="M54 -26H170" stroke="currentColor" strokeWidth="44"/><path {...limb} d="M184 -20H318" stroke="currentColor" strokeWidth="28"/></g>
    <g className="blanket"><path d="M190 344Q188 276 236 272L440 284Q484 288 486 344Z" fill="var(--sign-yellow)"/>
      <path d="M232 274L222 344M300 278L294 344M368 281L366 344M434 285L438 344" stroke="var(--sign-deep)" strokeWidth="5" opacity=".32"/></g>
    <g transform="translate(60 0)"><Helper x={520}/></g>
    <g className="rings" {...limb} stroke="var(--sign-yellow)" strokeWidth="9"><path d="M276 238q-12-18 0-36t0-36"/><path d="M330 238q-12-18 0-36t0-36"/><path d="M384 238q-12-18 0-36t0-36"/></g>
  </>,
  watch:()=><>{([["Breathing",126],["Responsiveness",360],["Bleeding",594]] as const).map(([name,x],i)=><g key={name} transform={`translate(${x} 168)`}>
    <g className={"sign s"+i}><circle r="92"/>
      {i===0 && ["","breath"].map(c=><path key={c} className={c||undefined} opacity={c?1:.28} pathLength="1" {...limb} d="M-66 6C-54 -34 -34 -34 -22 6S10 46 22 6S54 -34 66 6" stroke="var(--sign-green)" strokeWidth="11"/>)}
      {i===1 && <g><path d="M-58 0Q0 -58 58 0Q0 58 -58 0Z" fill="var(--sign-green)"/><g className="look"><circle r="22" fill="#fff"/><circle r="10" fill="var(--sign-deep)"/></g></g>}
      {i===2 && <path d="M0 -56C26 -20 40 0 40 22A40 40 0 0 1 -40 22C-40 0 -26 -20 0 -56Z" fill="var(--sign-red)"/>}</g>
    <text y="142" textAnchor="middle" className="label">{name}</text></g>)}</>
}
function Care({bag}:{bag?:boolean}){
  return <>
    <path d="M196 286H300V344H196Z" opacity=".5"/>
    <g transform="translate(242 344)">
      <circle cy="-206" r="24"/><path {...limb} d="M0 -156V-104" stroke="currentColor" strokeWidth="44"/>
      <path {...limb} d="M6 -84H70V-12" stroke="currentColor" strokeWidth="22"/>
      <path {...limb} d="M14 -160L52 -168L60 -224" stroke="currentColor" strokeWidth="15"/>
      <path d="M50 -206L70 -203" stroke="var(--sign-yellow)" strokeWidth="17" strokeLinecap="round"/></g>
    <Helper x={420}/>
    {bag?<g transform="translate(590 232) scale(.92)"><g className="beat-soft"><Bag/></g></g>:<Cross x={590} y={186} s={1.5}/>}
  </>
}

const grounded=["away","call","tell","care","together","reach","cool","warm"]
export const drawn=Object.keys(scenes)
export function ResponseScene({picture}:{picture:string}){
  return <svg className="scene" viewBox="0 36 720 326" aria-hidden="true" fill="currentColor">
    {grounded.includes(picture) && <path d="M0 348H720" stroke="currentColor" strokeWidth="6" opacity=".35"/>}
    <g key={picture} className={"picture "+picture}>{scenes[picture]?.()}</g>
  </svg>
}
