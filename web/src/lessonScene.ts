// Orthographic projection of the synthetic work surface. The two image axes
// match the fusion input exactly overhead. Heights are illustrative only.
type XY=[number,number]
type V=[number,number,number]
export type Shot={
  ms:number; counts:number; wrists:XY; motion:string; speed:number|null;
  feed:number; distance:number; vision:string; ray:[number,number,number,number]|null;
  pattern:string; a:string; b:string; permit:number; first:string; event:string
}
export type Lesson={zone:[number,number,number,number];band:number;hand:XY[];scenes:Record<string,Shot[]>}
export type View={yaw:number;tilt:number}

export function draw(canvas:HTMLCanvasElement,lesson:Lesson,r:Shot,next:Shot,
                     tween:number,view:View){
  const c=canvas.getContext("2d")!
  const {width:w,height:h}=canvas.getBoundingClientRect()
  if(!w||!h)return
  const ratio=Math.min(devicePixelRatio,2)
  if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){
    canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio)
  }
  c.setTransform(ratio,0,0,ratio,0,0)
  const rad=Math.PI/180, a=view.yaw*rad, e=view.tilt*rad
  const cos=Math.cos(a),sin=Math.sin(a),up=Math.sin(e),front=Math.cos(e)
  const scale=Math.min(w/(660*cos+380*Math.abs(sin)),h/(up*(396*cos+632*Math.abs(sin))+90*front+15))
  const mix=(x:number,y:number)=>x+(y-x)*tween
  function p([x,y,z]:V):XY{
    const dx=x-280,dy=y-234
    return [w/2+scale*(dx*cos+dy*sin), h/2+scale*((dy*cos-dx*sin)*up-(z-23)*front)]
  }
  function poly(points:V[],color:string,edge?:string){
    c.beginPath()
    points.forEach((v,i)=>{const [x,y]=p(v);if(i)c.lineTo(x,y);else c.moveTo(x,y)})
    c.closePath();c.fillStyle=color;c.fill()
    if(edge){c.strokeStyle=edge;c.lineWidth=1;c.stroke()}
  }
  function line(from:V,to:V,color:string,size=1){
    c.strokeStyle=color;c.lineWidth=size*scale;c.beginPath()
    c.moveTo(...p(from));c.lineTo(...p(to));c.stroke()
  }
  function rect(x:number,y:number,z:number,b:number,d:number,fill:string,edge?:string){
    poly([[x,y,z],[x+b,y,z],[x+b,y+d,z],[x,y+d,z]],fill,edge)
  }
  function solid(x:number,y:number,z:number,b:number,d:number,t:number,top:string,face:string,end:string,edge?:string){
    const side=sin>0?x:x+b
    poly([[side,y,z],[side,y+d,z],[side,y+d,z+t],[side,y,z+t]],end)
    poly([[x,y+d,z],[x+b,y+d,z],[x+b,y+d,z+t],[x,y+d,z+t]],face)
    rect(x,y,z+t,b,d,top,edge)
  }
  function label(v:V,title:string,color:string,align:CanvasTextAlign="center"){
    const [x,y]=p(v)
    c.font="bold "+Math.max(10,10.2*scale)+"px system-ui";c.textBaseline="middle";c.textAlign=align
    c.fillStyle="#07171ff2"
    const width=c.measureText(title).width
    const left=align==="center"?x-width/2:align==="left"?x:x-width
    c.beginPath();c.roundRect(left-6,y-10,width+12,21,4);c.fill()
    c.fillStyle=color;c.fillText(title,x,y+0.5)
  }
  const mint="#6aead4", gold="#ffcb76", red="#ff725f"
  const bg=c.createRadialGradient(w*.5,h*.36,0,w*.5,h*.38,w*.7)
  bg.addColorStop(0,"#223840");bg.addColorStop(1,"#0d171e");c.fillStyle=bg;c.fillRect(0,0,w,h)
  c.lineCap="round";c.lineJoin="round"
  solid(-42,49,-12,642,378,12,"#1c303a","#0f1e28","#09161b","#3c525b")
  for(let i=0;i<32;i++)line([-30+20*i,50,0],[-30+20*i,427,0],"#29404a",.6)
  for(let i=0;i<19;i++)line([-42,55+20*i,0],[600,55+20*i,0],"#29404a",.6)
  // 2 drawing units per synthetic mm. The box moves past the fixed optical sensor.
  const offset=mix(r.counts,next.counts)/2,x=93+offset
  const [zx,zy,zw,zh]=lesson.zone,band=lesson.band
  const tape="#f7db9d"
  rect(84,102,1,330,18,"#10242f")
  for(let i=0;i<=30;i++){
    const u=93+i*10
    line([u,102,2],[u,i%2?108:113,2],i<=12?mint:"#8396a2",1.2)
  }
  line([93,118,2],[x,118,2],mint,3)
  poly([[x,125,1],[x-5,114,1],[x+5,114,1]],mint)
  label([93,82,1],"0",mint)
  label([213,82,1],"+60 mm",mint)
  rect(x+6,145,1,286,180,"#0a161d88")
  solid(x,139,1,285,180,41,"#d6a367","#a06c40","#885329","#f8cc8b")
  for(let i=1;i<57;i++)line([x+5*i,140,42],[x+5*i,318,42],"#ffe3b92b",.8)
  rect(x,214,42.3,285,30,"#efc384")
  line([x,229,42.4],[x+285,229,42.4],"#684425",1.4)
  for(const q of [x+11,x+256]){
    rect(q,139,42.5,18,180,tape)
    poly([[q,319,42],[q+18,319,42],[q+18,319,10],[q,319,10]],"#cf995b")
  }
  for(const q of [x+213,x+232]){
    line([q,167,43],[q+12,167,43],"#7d502c",2)
    line([q+6,161,43],[q+12,167,43],"#7d502c",2)
    line([q+6,173,43],[q+12,167,43],"#7d502c",2)
  }
  // A mouse on its side, the stationary window faces the carton.
  poly([[299,321,24],[285,317,24],[313,317,24]],"#71f6e5")
  for(let j=0;j<11;j++)line([351+j*12,340+17*Math.sin(j*.42),5],[363+j*12,340+17*Math.sin((j+1)*.42),5],"#081419",4)
  solid(252,322,0,102,35,37,"#435260","#101820","#16262f","#7e929b")
  solid(259,324,37,90,30,7,"#263843","#1b2a38","#131f29")
  line([319,324,45],[319,354,45],"#75858e",1)
  line([327,340,45],[338,340,45],"#02090d",7)
  line([327,340,46],[338,340,46],"#5a7583",3)
  for(const u of [264,310])rect(u,320,45,7,41,"#b2d8ed88")
  line([291,323,45],[306,323,45],mint,3)
  label([300,387,4],"FIXED MOUSE",mint)
  // The red area is a projected virtual boundary, not a physical blade.
  const z=44
  rect(zx-band,zy-band,z,zw+2*band,zh+2*band,"#ffb33730",gold)
  rect(zx,zy,z,zw,zh,"#eb473fb0",red)
  for(let i=0;i<zw+zh;i+=13){
    line([zx+Math.max(0,i-zh),zy+Math.min(i,zh),z],[zx+Math.min(i,zw),zy+Math.max(0,i-zw),z],"#ffbfb943",1.5)
  }
  c.setLineDash([4,4])
  for(const u of [zx,zx+zw])for(const v of [zy,zy+zh])line([u,v,0],[u,v,z],"#ff8277",1)
  c.setLineDash([])
  label([zx+zw/2,zy-24,45],"VIRTUAL ZONE","#ffab9b")
  // Rounded, tapered bones with projected joints and lit surfaces. Finger
  // endpoints come from the same 21 points consumed by sc-fusion.
  function bone(A:V,B:V,d:number,t:number,shade:string,light:string,edge:string){
    const [ax,ay]=p(A),[bx,by]=p(B),length=Math.hypot(bx-ax,by-ay)
    c.save();c.translate(ax,ay);c.rotate(Math.atan2(by-ay,bx-ax));c.scale(scale,scale)
    const l=length/scale
    const gradient=c.createLinearGradient(0,-d,0,d)
    gradient.addColorStop(0,shade);gradient.addColorStop(.25,light);gradient.addColorStop(.6,shade);gradient.addColorStop(1,edge)
    c.beginPath();c.moveTo(0,-d);c.lineTo(l,-t);c.arc(l,0,t,-Math.PI/2,Math.PI/2)
    c.lineTo(0,d);c.arc(0,0,d,Math.PI/2,Math.PI*1.5);c.fillStyle=gradient;c.fill();c.restore()
  }
  for(const k of [0,1]){
    const u=mix(r.wrists[k],next.wrists[k]),v=k?281:179,s=k?1:-1
    const point=(i:number,h:number):V=>[u+lesson.hand[i][0],v+s*lesson.hand[i][1],h]
    const loc=(x:number,y:number,h:number):V=>[u+x,v+s*y,h]
    const skin=(A:V,B:V,d:number,t:number)=>bone(A,B,d,t,"#d8976c","#efbb91","#ab644b")
    line(loc(-145,23,44),loc(53,4,44),"#351c1650",51)
    for(const i of [1,5,9,13,17])line(point(i,44),point(i+3,44),"#472a2244",16)
    bone(loc(-195,34,66),loc(-42,4,62),39,28,"#2e4e61","#496c80","#152c39")
    skin(loc(-49,5,63),loc(27,0,58),24,21)
    const cloth=k?["#d09432","#ffd783","#a45d25"]:["#249c90","#72edd0","#136863"]
    bone(loc(-52,6,64),loc(-36,3,63),28,27,cloth[0],cloth[1],cloth[2])
    for(const [i,d] of [[1,10],[5,8],[9,8.3],[13,7.6],[17,6.7]]){
      skin(point(i,58),point(i+1,54),d+1,d)
      skin(point(i+1,54),point(i+2,51),d,d*.87)
      const tip=point(i+3,50),mid=point(i+2,51)
      const len=Math.hypot(tip[0]-mid[0],tip[1]-mid[1])
      const near=(m:number,h:number):V=>[tip[0]+(mid[0]-tip[0])*m/len,tip[1]+(mid[1]-tip[1])*m/len,h]
      skin(mid,near(d*.8,50),d*.88,d*.8)
      bone(near(d*1.4,55),near(d*.8,55),d*.54,d*.49,"#efba9b","#ffe0bd","#d99074")
    }
    skin(loc(10,-5,59),point(1,57),16,10)
    skin(loc(10,0,61),loc(45,1,59),24,33)
    for(const i of [5,9,13,17]){
      const y=lesson.hand[i][1]
      line(loc(40,y*.7,65),loc(59,y*.92,63),"#ffdfb638",2)
    }
    if(u>-15 && view.tilt>28)label(loc(-28,2,86),k?"R":"L",k?gold:mint)
  }
  if(r.ray){
    const [sx,sy,ex,ey]=r.ray
    c.setLineDash([6,4]);line([sx,sy,54],[ex,ey,54],"#fff",2.6);c.setLineDash([])
    c.beginPath();c.arc(...p([ex,ey,54]),5*scale,0,Math.PI*2);c.strokeStyle="#fff";c.stroke()
  }
}
