import {useEffect, useState} from "react"
import type {Prediction,Result} from "./Workcell"

export type Row = {
  requests:number, heartbeats:number, observations:number, detachments:number,
  malformed:number, disconnects:number, senders:[number,number][],
  trigger:string, frame_key?:string|null, board_ack?:number|null, board_state?:string|null,
  board_output?:number|null, board_later?:string|null, board_boot?:number|null,
  response?:"IDLE"|"CHECK"|"HELP"|"NO_REPLY"|"CLOSED", response_id?:number, deadline?:number,
  generation:number, vision:string, vision_capture:number, lost:number,
  id: number, ms: number, session: number, seq: number, a: string, b: string,
  permit: number, renew: number, reason: string, first: string, sample: number | null,
  heartbeat: number | null, limit: number, accepted: number, rejected: number,
  denied: number, ticks: number, event: string, event_seq: number, capture: number
}
export type Incident = {
  previous_b?:string,workcell?:boolean
  camera:string|null, trigger:string, origin:string, controller_origin:string, omitted:number, profile:string,
  id: number, ms: number, session: number, name: string, cause: string, first: string,
  gaps: number, recovered: boolean, run_id: string
}
export type Detail = Incident & {rows: Row[], observations:Record<string,{
  band?:number, predictive?:number, pattern?:string,
  channel:string, capture:number, quality:string, vision:string, distance:number|null,
  hands:Result["hands"], zone:number[], prediction:Prediction, workpiece?:Result["workpiece"], context?:Result["context"]
}>}
export type Point = [number, number | null, number | null]
export type Frame = {
  contact?:string, contact_challenge?:string|null, contact_seconds?:number
  pattern?:string|null
  lab_running?:boolean
  relinking?:boolean
  relink_failed?:boolean
  timeline?:Pick<Row,"ms"|"id"|"trigger"|"event"|"a"|"b"|"reason"|"permit"|"vision">[]
  fusion?:Result["context"]
  profile?:string
  primary_camera?:"phone"|"laptop"|null
  has_controller?:boolean
  controller?: {state:string, alarm?:number, logical_output:number, session:number, ack:number, seq:number, boot:number, expiries:number|null, origin?:string}|null
  run_id: string, connected: boolean, current: Row | null, last_ms: number | null,
  chart: Point[], incidents: Incident[], gaps: number
}
export const clock = (ms: number) => {
  const part = (n: number) => String(Math.floor(n)).padStart(2, "0")
  return part(ms/3600000) + ":" + part(ms/60000%60) + ":" + part(ms/1000%60)
}
export const count = (n: number) => n.toLocaleString("en-US")

export function useTelemetry() {
  const [frame, set] = useState<Frame | null>(null)
  useEffect(() => {
    let closed = false, ws: WebSocket, expiry: number, retry: number
    const lost = () => set(f => f && ({...f, connected: false, current: null, controller:null,
      chart: [], contact:'DISARMED', pattern:null, fusion:null, timeline:[]}))
    function connect() {
      ws = new WebSocket("ws://" + location.host + "/api/v1/telemetry")
      ws.onmessage = event => {
        if (closed) return
        set(JSON.parse(event.data))
        clearTimeout(expiry)
        expiry = window.setTimeout(() => {lost(); ws.close()}, 1200)
      }
      ws.onclose = () => {
        if (closed) return
        clearTimeout(expiry)
        lost()
        retry = window.setTimeout(connect, 1500)
      }
    }
    connect()
    return () => { closed = true; clearTimeout(expiry); clearTimeout(retry); ws.close() }
  }, [])
  return frame
}
