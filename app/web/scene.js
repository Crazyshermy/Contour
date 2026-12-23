// Draws the desk. Everything still is painted once; only light is redrawn.
const W=1240,H=500,TAU=Math.PI*2;
const hill=(x,y,t=0)=>Math.sin(x*.31+t*.33)+Math.sin(y*.62-t*.27+x*.13)+Math.sin((x+y)*.23+t*.19)+Math.sin(Math.hypot(x-14,y*1.7-3)*.42-t*.4);
function contours(w,h,n,f,step,wob=0){const p=new Path2D();for(let L=-4;L<4;L+=step)for(let y=0;y<h;y+=n)for(let x=0;x<w;x+=n){const v=[f(x,y),f(x+n,y),f(x+n,y+n),f(x,y+n)],c=[[x,y],[x+n,y],[x+n,y+n],[x,y+n]],q=[];for(let i=0;i<4;i++){const a=v[i]-L,j=(i+1)%4,b=v[j]-L;if(a*b<0){const k=a/(a-b);q.push(c[i][0]+(c[j][0]-c[i][0])*k,c[i][1]+(c[j][1]-c[i][1])*k)}}for(let i=0;i+3<q.length;i+=4){p.moveTo(q[i],q[i+1]);p.lineTo(q[i+2],q[i+3])}}return p}
const cv=(w,h)=>{const c=document.createElement("canvas");c.width=Math.ceil(w);c.height=Math.ceil(h);return c};
const rr=(g,x,y,w,h,r)=>{g.beginPath();g.roundRect(x,y,w,h,r)};
const lin=(g,x0,y0,x1,y1,...s)=>{const q=g.createLinearGradient(x0,y0,x1,y1);s.forEach(([o,c])=>q.addColorStop(o,c));return q};
const NAMES={"Escape":"esc","Backspace":"backspace","Tab":"tab","Caps Lock":"caps","Enter":"enter","Left Shift":"shift","Right Shift":"shift","Left Control":"ctrl","Right Control":"ctrl","Left Alt":"alt","Right Alt":"alt","Left Windows":"win","Right Windows":"win","Menu":"menu","Space":"","Print Screen":"prt","Scroll Lock":"scr","Pause/Break":"brk","Insert":"ins","Delete":"del","Home":"home","End":"end","Page Up":"pgup","Page Down":"pgdn","Num Lock":"num","Up Arrow":"↑","Down Arrow":"↓","Left Arrow":"←","Right Arrow":"→","\\ (ANSI)":"\\"};
const KX=40,KY=152,U=34.4,MX=926,MY=164,MS=.98,GX=880,GY=20;
const BODY=new Path2D("M58 14C70 6 78 5 84 5L118 5C146 3 164 18 170 46C178 84 173 122 174 152C177 184 192 204 189 240C185 294 150 327 107 327C68 327 42 302 29 264C19 238 11 222 13 196C16 168 27 152 27 120C27 78 32 30 58 14Z");
const SIDE=new Path2D("M27 108C31 172 42 244 67 314C48 303 36 284 29 264C19 238 11 222 13 196C16 168 27 152 27 108Z");
const SPINE=new Path2D("M83 0H119L121 158C121 184 81 184 81 158Z");
class Scene{
 constructor(c){this.c=c;this.g=c.getContext("2d");this.a=cv(W/8,H/8);this.b=cv(W/8,H/8);this.k=cv(W/3,H/3);this.dev=[];this.rest=[];new ResizeObserver(()=>this.fit()).observe(c)}
 fit(){const r=this.c.getBoundingClientRect(),d=Math.min(2,devicePixelRatio||1);if(!r.width)return;this.c.width=r.width*d;this.c.height=r.height*d;this.s=Math.min(this.c.width/W,this.c.height/H);this.ox=(this.c.width-W*this.s)/2;this.oy=(this.c.height-H*this.s)/2;this.bake();this.draw()}
 set(dev){this.dev=dev;this.px={};this.spots=[];
  const kb=this.kb=dev.find(d=>d.kind=="keyboard"),ms=this.ms=dev.find(d=>d.kind=="mouse"),gp=this.gp=dev.find(d=>d.kind=="gpu");
  this.rest=dev.filter(d=>d!=kb&&d!=ms&&d!=gp&&d.leds.length);
  if(kb)kb.box=kb.keys.map(k=>k&&[KX+k[0]*U,KY+k[1]*U,k[2]*U,k[3]*U,k[1]<0||(k[0]>=18.4&&k[1]==0)]);
  if(ms){let l=0,r=0;const nl=ms.leds.filter(n=>/^left/i.test(n)).length,nr=ms.leds.filter(n=>/^right/i.test(n)).length;ms.at=ms.leds.map(n=>{const L=/^left/i.test(n),R=/^right/i.test(n);if(L||R){const i=L?l++:r++,q=i/Math.max(1,(L?nl:nr)-1);return{side:L?0:1,q,...rib(L?0:1,q)}}return{part:/scroll|wheel/i.test(n)?"wheel":"dpi",x:101,y:/scroll|wheel/i.test(n)?64:142}})}
  this.fit()}
 lay(){const c=cv(this.c.width,this.c.height),g=c.getContext("2d");g.setTransform(this.s,0,0,this.s,this.ox,this.oy);g.lineJoin="round";return[c,g]}
 bake(){
  const s=this.s,x0=-this.ox/s,y0=-this.oy/s,w=this.c.width/s,h=this.c.height/s;
  let[c,g]=this.lay();this.lines=c;g.translate(x0,y0);g.strokeStyle="#fff";g.lineWidth=2.1;g.lineCap="round";g.stroke(contours(w,h,9,(x,y)=>hill((x+x0)/40,(y+y0)/58,4),.62));
  [c,g]=this.lay();this.under=c;
  if(this.kb){const X=KX-15,Y=KY-52,w=22.5*U+30,h=7.55*U+38;
   g.save();g.shadowColor="rgba(0,0,0,.75)";g.shadowBlur=34*s;g.shadowOffsetY=14*s;rr(g,X,Y,w,h,9);g.fillStyle="#777";g.fill();g.restore();
   rr(g,X,Y,w,h,9);g.fillStyle=lin(g,0,Y,0,Y+h,[0,"#d9dbdb"],[.02,"#a9adaf"],[.13,"#8d9194"],[.15,"#6f7376"],[.86,"#7d8184"],[.9,"#a4a8aa"],[.985,"#85898c"],[1,"#4e5154"]);g.fill();
   g.save();g.clip();for(let i=0;i<260;i++){g.fillStyle=i%2?"rgba(255,255,255,.05)":"rgba(0,0,0,.06)";g.fillRect(X,Y+((i*73.13)%h),w,.7)}
   g.fillStyle=lin(g,X,0,X+w,0,[0,"rgba(0,0,0,.35)"],[.25,"rgba(255,255,255,.12)"],[.6,"rgba(0,0,0,.08)"],[1,"rgba(0,0,0,.4)"]);g.fillRect(X,Y,w,h);g.restore();
   rr(g,X+9,KY-7,w-18,6.3*U+12,5);g.fillStyle="#202326";g.fill();
   // volume roller
   rr(g,KX+20*U,KY-40,2.4*U,13,4);g.fillStyle="#25282b";g.fill();for(let i=0;i<17;i++){g.fillStyle=i%2?"#c9cccd":"#6b6f72";g.fillRect(KX+20.15*U+i*4.3,KY-38,3,9)}}
  if(this.gp){g.save();g.translate(GX,GY);g.save();g.shadowColor="rgba(0,0,0,.8)";g.shadowBlur=26*s;g.shadowOffsetY=10*s;rr(g,0,0,320,116,8);g.fillStyle="#15171a";g.fill();g.restore();
   rr(g,0,0,320,116,8);g.fillStyle=lin(g,0,0,320,116,[0,"#34383d"],[.45,"#1b1e21"],[1,"#101214"]);g.fill();g.strokeStyle="rgba(255,255,255,.14)";g.lineWidth=1;g.stroke();
   rr(g,9,7,302,20,4);g.fillStyle="#0b0c0e";g.fill();
   for(let i=0;i<3;i++){const x=58+i*102,y=71;g.beginPath();g.arc(x,y,40,0,TAU);g.fillStyle="#08090a";g.fill();g.strokeStyle="#3b4045";g.lineWidth=1.6;g.stroke();
    for(let b=0;b<11;b++){g.save();g.translate(x,y);g.rotate(b/11*TAU+i*.3);g.beginPath();g.moveTo(10,-3);g.quadraticCurveTo(26,-13,37,-7);g.quadraticCurveTo(32,3,11,6);g.closePath();g.fillStyle=lin(g,10,-8,34,6,[0,"#3a3f44"],[1,"#15181a"]);g.fill();g.restore()}
    g.beginPath();g.arc(x,y,12.5,0,TAU);g.fillStyle=lin(g,x-10,y-10,x+10,y+12,[0,"#4a5056"],[1,"#17191c"]);g.fill()}
   g.restore()}
  if(this.ms){g.save();g.translate(MX,MY);g.scale(MS,MS);
   g.strokeStyle="#0a0b0c";g.lineWidth=9;g.lineCap="round";g.beginPath();g.moveTo(101,8);g.bezierCurveTo(100,-14,112,-22,150,-20);g.bezierCurveTo(260,-16,300,20,420,-10);g.stroke();g.strokeStyle="rgba(255,255,255,.08)";g.lineWidth=2;g.stroke();
   g.save();g.shadowColor="rgba(0,0,0,.85)";g.shadowBlur=34*s;g.shadowOffsetY=15*s;g.fillStyle="#555";g.fill(BODY);g.restore();
   // black thumb rest peeking out on the left
   g.fillStyle="#141618";g.beginPath();g.moveTo(17,178);g.bezierCurveTo(4,190,2,222,16,246);g.lineTo(30,262);g.lineTo(24,190);g.fill();
   g.fillStyle=lin(g,20,0,190,0,[0,"#6e767b"],[.35,"#8d969a"],[.7,"#838c91"],[1,"#565d62"]);g.fill(BODY);g.restore()}
  [c,g]=this.lay();this.over=c;
  if(this.kb){const topo=contours(22.6*U,6.4*U,3.4,(x,y)=>hill(x/9.5+3,y/11,2),.78);
   this.kb.leds.forEach((n,i)=>{const b=this.kb.box[i];if(!b||b[4])return;const[x,y,w,h]=b,nm=n.slice(5);
    rr(g,x+2,y+1.6,w-4,h-3.4,5);g.fillStyle=lin(g,0,y,0,y+h,[0,"#d6d1c6"],[.7,"#b9b4a9"],[1,"#8b877e"]);g.fill();
    const tx=x+4.6,ty=y+2.6,tw=w-9.2,th=h-12.4;rr(g,tx,ty,tw,th,4);g.fillStyle=lin(g,0,ty,0,ty+th,[0,"#f4f0e7"],[1,"#e2ddd2"]);g.fill();
    if(nm!="Space"){g.save();g.clip();g.translate(KX,KY);g.strokeStyle="rgba(58,54,50,.62)";g.lineWidth=.85;g.stroke(topo);g.restore()}
    const t=NAMES[nm]??nm.replace("Number Pad ","").toLowerCase().replace("enter","ent");g.fillStyle="#1d1f22";g.font=/[←-↓]/.test(t)?`700 11px "Segoe UI Symbol","DejaVu Sans",sans-serif`:`650 ${t.length>4?7:t.length>1?8:9.5}px Saira`;g.textAlign="center";g.textBaseline="middle";g.fillText(t,x+w/2,y+h-6.2)})}
  if(this.ms){g.save();g.translate(MX,MY);g.scale(MS,MS);
   g.save();g.clip(BODY);
   // form: bright crown, falling away at the edges
   let q=g.createRadialGradient(92,150,20,104,175,165);q.addColorStop(0,"rgba(255,255,255,.2)");q.addColorStop(.5,"rgba(255,255,255,.03)");q.addColorStop(.78,"rgba(0,0,0,.16)");q.addColorStop(1,"rgba(0,0,0,.62)");g.fillStyle=q;g.fillRect(0,0,200,335);
   g.strokeStyle="rgba(0,0,0,.38)";g.lineWidth=1.4;g.stroke(new Path2D("M172 96C166 190 176 250 150 312"));g.strokeStyle="rgba(255,255,255,.2)";g.lineWidth=1;g.stroke(new Path2D("M173.6 96C167.6 190 177.6 250 151.6 312"));
   g.strokeStyle="rgba(0,0,0,.3)";g.lineWidth=1.3;g.stroke(new Path2D("M29 118C50 124 66 122 80 118M122 118C142 123 158 122 174 116"));
   g.filter=`blur(${5*s}px)`;g.strokeStyle="rgba(255,255,255,.42)";g.lineWidth=7;g.lineCap="round";g.stroke(new Path2D("M146 26C156 50 157 80 154 104"));g.filter="none";
   g.restore();
   g.fillStyle=lin(g,10,120,62,290,[0,"#f7f4ee"],[.55,"#dcd8d0"],[1,"#918d86"]);g.fill(SIDE);g.strokeStyle="rgba(0,0,0,.42)";g.lineWidth=1.1;g.stroke(new Path2D("M27 108C31 172 42 244 67 314"));
   const btn=(p)=>{const P=new Path2D(p);g.fillStyle=lin(g,14,0,42,0,[0,"#0c0d0f"],[.5,"#363b40"],[1,"#111315"]);g.fill(P);g.strokeStyle="rgba(255,255,255,.16)";g.lineWidth=.8;g.stroke(P)};
   btn("M29 62C24 64 23 90 24 101C25 106 34 106 35 101C36 88 37 74 36 65C35 60 32 60 29 62Z");btn("M24 118C20 124 17 150 19 163C21 170 31 170 33 163C34 148 35 132 33 121C32 115 27 114 24 118Z");
   g.fillStyle=lin(g,81,0,121,0,[0,"#08090a"],[.3,"#24282b"],[.6,"#1a1d20"],[1,"#060708"]);g.fill(SPINE);g.strokeStyle="rgba(255,255,255,.13)";g.lineWidth=1;g.stroke(SPINE);
   rr(g,86,36,30,58,12);g.fillStyle="#020303";g.fill();
   rr(g,91,41,20,48,7);g.fillStyle=lin(g,0,41,0,89,[0,"#0d0e10"],[.42,"#5a6067"],[.6,"#3b4045"],[1,"#090a0b"]);g.fill();for(let i=0;i<10;i++){g.fillStyle="rgba(0,0,0,.62)";g.fillRect(91,44+i*4.6,20,1.7)}
   rr(g,90,116,22,48,11);g.fillStyle=lin(g,0,116,0,164,[0,"#32373b"],[1,"#131517"]);g.fill();g.strokeStyle="rgba(255,255,255,.2)";g.stroke();
   g.strokeStyle="rgba(255,255,255,.38)";g.lineWidth=1.1;g.stroke(BODY);g.restore()}
 }
 paint(p){this.px=p;this.draw()}
 rgb(id,i,k=1){const h=this.px?.[id];return h?lift([0,2,4].map(o=>parseInt(h.substr(i*6+o,2),16)),k):[0,0,0]}
 css(id,i,k=1,a=1){const c=this.rgb(id,i,k);return`rgba(${c[0]|0},${c[1]|0},${c[2]|0},${a})`}
 draw(){if(!this.s||!this.under||document.hidden)return;const g=this.g,s=this.s,C=this.c;
  // small light map -> soft light on the desk
  const a=this.a.getContext("2d"),b=this.b.getContext("2d"),k=this.k.getContext("2d");
  a.globalCompositeOperation="source-over";a.fillStyle="#000";a.fillRect(0,0,200,100);a.save();a.scale(1/8,1/8);
  k.setTransform(1,0,0,1,0,0);k.clearRect(0,0,500,200);k.scale(1/3,1/3);
  if(this.kb)this.kb.box.forEach((q,i)=>{if(!q)return;a.fillStyle=k.fillStyle=this.css(this.kb.id,i);a.fillRect(q[0]-4,q[1]-4,q[2]+8,q[3]+8);if(!q[4])k.fillRect(q[0],q[1],q[2],q[3])});
  if(this.ms)this.ms.at.forEach((q,i)=>{a.fillStyle=this.css(this.ms.id,i);const x=q.part?q.x:q.side?q.x+34:q.x-34;a.fillRect(MX+x*MS-22,MY+q.y*MS-16,44,34)});
  if(this.gp)this.gp.leds.forEach((n,i)=>{a.fillStyle=this.css(this.gp.id,i);a.fillRect(GX+i*320/this.gp.leds.length,GY-10,320/this.gp.leds.length,70)});
  a.restore();b.globalCompositeOperation="copy";b.filter="blur(7px)";b.drawImage(this.a,0,0);b.filter="none";
  const full=(im)=>g.drawImage(im,0,0,C.width,C.height);
  g.setTransform(1,0,0,1,0,0);g.globalCompositeOperation="copy";g.imageSmoothingQuality="high";
  // map lines, lit by whatever is near them
  full(this.b);g.globalCompositeOperation="lighter";full(this.b);g.fillStyle="#2f3337";g.fillRect(0,0,C.width,C.height);
  g.globalCompositeOperation="destination-in";g.drawImage(this.lines,0,0);
  g.globalCompositeOperation="destination-over";g.globalAlpha=.8;full(this.b);g.globalAlpha=1;g.fillStyle="#0f1113";g.fillRect(0,0,C.width,C.height);
  g.globalCompositeOperation="source-over";g.drawImage(this.under,0,0);
  g.setTransform(s,0,0,s,this.ox,this.oy);
  if(this.kb){const id=this.kb.id;this.kb.box.forEach((q,i)=>{if(!q)return;const[x,y,w,h,sm]=q;
    if(sm){const up=this.kb.keys[i][1]<0;rr(g,x+3,y+(up?13:8),w-6,up?11:17,4);g.fillStyle="#17191c";g.fill();g.save();g.shadowColor=g.fillStyle=this.css(id,i);g.shadowBlur=9*s;rr(g,x+7,y+(up?17:14),w-14,up?3.2:5,1.6);g.fill();g.restore();return}
    g.fillStyle=this.css(id,i);rr(g,x,y,w,h,5);g.fill()});
   g.globalCompositeOperation="lighter";g.globalAlpha=.75;g.filter="none";g.drawImage(this.k,0,0,500*0+this.k.width*3,this.k.height*3);g.globalAlpha=1;g.globalCompositeOperation="source-over"}
  if(this.gp){const n=this.gp.leds.length;this.gp.leds.forEach((_,i)=>{const w=290/n,x=GX+15+i*w;g.save();g.shadowColor=this.css(this.gp.id,i);g.shadowBlur=22*s;g.fillStyle=this.css(this.gp.id,i);rr(g,x+2,GY+13,w-6,8,3);g.fill();g.fill();g.restore();
    const r=g.createLinearGradient(0,GY+20,0,GY+110),q=this.rgb(this.gp.id,i).map(v=>v|0);r.addColorStop(0,`rgba(${q},.34)`);r.addColorStop(1,`rgba(${q},0)`);g.globalCompositeOperation="lighter";g.fillStyle=r;g.fillRect(GX+i*160*2/n,GY+27,320/n,86);g.globalCompositeOperation="source-over"})}
  if(this.ms){const id=this.ms.id;g.save();g.translate(MX,MY);g.scale(MS,MS);g.save();g.clip(BODY);
   // light soaking through the frosted shell
   g.globalCompositeOperation="source-over";this.ms.at.forEach((q,i)=>{if(q.part)return;const c=this.rgb(id,i).map(v=>v|0),R=54,r=g.createRadialGradient(q.x,q.y,0,q.x,q.y,R);r.addColorStop(0,`rgba(${c},.8)`);r.addColorStop(.45,`rgba(${c},.46)`);r.addColorStop(1,`rgba(${c},0)`);g.fillStyle=r;g.fillRect(q.x-R,q.y-R,2*R,2*R)});
   g.globalCompositeOperation="lighter";g.lineCap="butt";
   for(const side of[0,1]){const L=this.ms.at.map((q,i)=>[q,i]).filter(([q])=>!q.part&&q.side==side);if(L.length<2)continue;
    for(let r=-1;r<=1;r++){const f=(q)=>rib(side,q,r),A=f(0),Z=f(1),gr=g.createLinearGradient(0,A.y,0,Z.y);L.forEach(([q,i])=>gr.addColorStop(Math.min(1,q.q),this.css(id,i)));
     g.beginPath();for(let q=0;q<=1.001;q+=.05){const o=f(q);q?g.lineTo(o.x,o.y):g.moveTo(o.x,o.y)}g.strokeStyle=gr;g.lineCap="round";g.lineWidth=9;g.globalAlpha=.28;g.stroke();g.lineWidth=3.4;g.globalAlpha=.95;g.stroke();g.globalAlpha=1}}
   g.restore();g.restore()}
  g.setTransform(1,0,0,1,0,0);g.drawImage(this.over,0,0);g.setTransform(s,0,0,s,this.ox,this.oy);
  if(this.kb){g.globalCompositeOperation="multiply";const id=this.kb.id;g.globalAlpha=.3;this.kb.box.forEach((q,i)=>{if(!q||q[4])return;const c=this.rgb(id,i).map(v=>150+v*.41|0);g.fillStyle=`rgb(${c})`;rr(g,q[0]+2,q[1]+1.6,q[2]-4,q[3]-3.4,5);g.fill()});g.globalAlpha=.2;g.globalCompositeOperation="screen";g.drawImage(this.k,0,0,this.k.width*3,this.k.height*3);g.globalAlpha=1;g.globalCompositeOperation="source-over"}
  if(this.ms){g.save();g.translate(MX,MY);g.scale(MS,MS);this.ms.at.forEach((q,i)=>{if(!q.part)return;const c=this.css(this.ms.id,i);g.shadowColor=c;g.shadowBlur=14*s;g.fillStyle=c;if(q.part=="wheel"){rr(g,87.5,44,3,42,1.5);g.fill();rr(g,111.5,44,3,42,1.5);g.fill()}else{rr(g,98.7,127,4.6,26,2.3);g.fill();g.fill()}});g.restore()}
  let y=H-22;this.rest.forEach(d=>{d.leds.forEach((_,i)=>{g.fillStyle=this.css(d.id,i);g.fillRect(KX+i*(790/d.leds.length),y,Math.max(1,790/d.leds.length-1),6)});y-=12});
 }
}
// screens show dim LEDs darker than eyes do: raise the brightness but keep the hue
function lift(c,k=1){const m=Math.max(...c);if(!m)return[0,0,0];const f=255*Math.pow(m/255,.58)*k;return c.map(v=>f*Math.pow(v/m,1.12))}
// three light ribs each side of the palm, bowing outwards like the real shell
function rib(side,q,r=0){const y=54+q*214,b=Math.sin(q*2.7+.2),x=side?139+b*13+r*8.5:62-b*2+q*13+r*8.5-2;return{x:side?x-q*10:x,y}}
