import guide from "./guide.json"

export type Topic=keyof typeof guide
export const topics=Object.keys(guide) as Topic[]
export const sources: Record<string,[string,string]>={
  samu:["Peru MINSA · SAMU 106","https://www.gob.pe/1013-solicitar-atencion-medida-en-caso-de-emergencia.samu"],
  minsa:["Peru MINSA · First aid","https://www.gob.pe/16784"],
  steps:["American Red Cross · First aid","https://www.redcross.org/take-a-class/first-aid/performing-first-aid/first-aid-steps"],
  who:["WHO / ICRC · Bleeding control, p. 180","https://hlh.who.int/docs/librariesprovider4/clinical-care/who-icrc-basic-emergency-care.pdf#page=180"],
  bleed:["American Red Cross · Severe bleeding","https://www.redcross.org/take-a-class/resources/learn-first-aid/bleeding-life-threatening-external"],
  part:["MedlinePlus · Traumatic amputation","https://medlineplus.gov/ency/article/000006.htm"]
}

// Local example retrieval only. Never generate treatment advice or diagnose an injury.
const tokens=(s:string)=>new Set((s.toLowerCase().match(/[a-z0-9]+/g)||[])
  .filter(w=>!["i","a","is","the","do","how","to","they","my","have","what","and","when","in","it","for","can","of","about"].includes(w)))
export function match(text:string): Topic|null {
  const input=tokens(text)
  if (!input.size) return null
  const scored=topics.map(key=>{
    const best=Math.max(...guide[key].examples.map(s=>{
      const words=tokens(s)
      const n=[...words].filter(w=>input.has(w)).length
      return words.size?n/Math.sqrt(words.size*input.size):0
    }))
    return {key,best}
  }).sort((a,b)=>b.best-a.best)
  if(scored[0].best<.36 || scored[0].best-scored[1].best<.08) return null
  return scored[0].key
}
