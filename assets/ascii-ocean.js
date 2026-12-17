// Whale artwork, glyph sampling and swimming by Rongsheng Wang.
// Source: https://w-r-s.github.io/assets/ascii-ocean.js
// Each character also steers a fish and takes one position in the night sky.
(() => {
  const water = document.getElementById('whale-water');
  const pen = water?.getContext('2d');
  if (!pen) return;
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const root = document.documentElement;
  const tau = Math.PI * 2;
  const clamp = n => Math.min(1, Math.max(0,n));
  const {sin,cos,min,max,random}=Math;
  const mix=(a,b,t)=>a+(b-a)*t;
  function ease(x) { const t=clamp(x); return t*t*(3-2*t); }
  const isDark=()=>root.dataset.theme==='dark';
  const hold={whale:5.2,fish:8,stars:10};
  const travel={whale:2.8,fish:2.4,stars:2.6};
  let dark=isDark(), ink=Number(dark), stage=dark?'stars':'whale';
  let started=-travel[stage], nextAt=hold[stage], previous=0;
  let mobile, margin, portrait=0, sky, angle=0, bubbles=1;
  let w, h, pods, motes, clock=0, frame=0, last=0;

  // Sample a side profile into stable glyphs once per size, not once per frame.
  function whale(length, direction, phase) {
    const mask=document.createElement('canvas');
    mask.width=400; mask.height=210;
    const g=mask.getContext('2d',{willReadFrequently:true});
    function shape(path,gray) {
      g.fillStyle='rgb('+[gray,gray,gray].join(',')+')';
      g.fill(new Path2D(path));
    }
    shape('M294 108 Q292 151 250 175 Q260 149 254 113Z',112);
    shape('M36 56 C89 94 126 74 174 70 Q188 69 191 50 Q206 54 217 66 C279 54 357 49 390 91 Q402 109 373 133 C311 177 209 141 162 121 Q99 101 39 81Z',185);
    shape('M43 88 C21 85 6 64 3 39 Q24 40 45 62 Q55 26 96 19 Q79 59 53 81Z',191);
    shape('M127 109 C215 118 270 158 389 107 Q344 177 211 139Z',65);
    shape('M249 104 C246 135 196 181 151 181 Q176 162 196 124 Q211 103 249 104Z',150);
    shape('M298 111 Q346 117 395 98 Q367 119 298 116Z',236);
    shape('M278 98 a10 10 0 1 0 20 0 a10 10 0 1 0 -20 0',255);
    const pixels=g.getImageData(0,0,400,210).data;
    const size=Math.max(7,Math.min(10,length/34));
    const scale=length/400, glyphs=[];
    for(let y=0;y<210;y+=size*.92/scale) {
      for(let x=0;x<400;x+=size*.63/scale) {
        const i=4*(Math.floor(y)*400+Math.floor(x));
        if(pixels[i+3]<115) continue;
        const tone=pixels[i],seed=Math.random();
        const set=tone>240?'●':tone>210?'##':tone>175?'WM8#%&':tone>100?'rxSxo+':'·:;~';
        glyphs.push({u:x/400,x:(x-200)*scale,y:(y-100)*scale,
          letter:set[Math.floor(seed*set.length)],alpha:tone>230?1.55:.56+seed*.35});
      }
    }
    return {length,direction,phase,glyphs,size};
  }
  function resize() {
    w=water.clientWidth; h=water.clientHeight;
    const ratio=Math.min(devicePixelRatio||1,2);
    water.width=Math.round(w*ratio); water.height=Math.round(h*ratio);
    pen.setTransform(ratio,0,0,ratio,0,0);
    pen.textAlign='center'; pen.textBaseline='middle';
    mobile=w<=650;
    margin=mobile ? max(56,(w-184)/2) : max(110,(w-800)/2);
    const length=mobile ? min(176,margin*1.82) : min(350,max(215,(w-800)*.48));
    pods=[whale(length,1,0),whale(length*(mobile ? .93 : .81),-1,2.7)];
    motes=Array.from({length:Math.min(125,Math.floor(w*h/11500))},()=>({
      x:Math.random()*w,y:Math.random()*h,v:3+Math.random()*9,letter:Math.random()<.8?'·':'°'
    }));
    pods.forEach(stock);
    if(stage==='stars') chart();
    draw();
  }
  function shade(x,y) {
    const edge=Math.min(x,w-x);
    if(mobile) {
      const open=ease((margin-edge+8)/18)*ease((155-Math.abs(y-225))/50);
      return .046+.36*open*portrait;
    }
    const gutter=Math.max(83,(w-800)/2);
    return .055+.37*clamp((gutter+55-edge)/106);
  }
  function swim(p) {
    const {length:L,direction:d,phase:k,glyphs,size}=p;
    // Each whale swims a tall ellipse in its margin, banking at the turns.
    const angle=clock*(d>0 ? .177 : .212)+(d>0 ? -2.08 : 1.06);
    const lane=Math.max(114,(w-800)/2);
    const dx=lane*.27, dy=h*.275;
    const along=mobile ? margin*(.5+.09*Math.cos(angle)) : lane*.52+dx*Math.cos(angle);
    const cx=d>0?along:w-along;
    const cy=mobile ? 225+24*Math.sin(clock*.46+k) : h*.51-dy*Math.sin(angle);
    const tilt=mobile ? -d*1.57+.18*Math.cos(clock*.46+k) : Math.atan2(-dy*.57*Math.cos(angle),-dx*Math.sin(angle));
    const upright=d;
    const cos=Math.cos(tilt),sin=Math.sin(tilt);
    pen.font='600 '+size+'px ui-monospace, Menlo, monospace';
    for(const q of glyphs) {
      const flex=(1-q.u)**2;
      const beat=clock*2.38+q.u*5.1+k;
      const y=q.y*upright+L*.078*flex*Math.sin(beat);
      const x=q.x+L*.027*flex*Math.cos(beat);
      const px=cx+d*(x*cos-y*sin), py=cy+x*sin+y*cos;
      if(q.fish || q.star) {
        paint(q,px,py);
        continue;
      }
      pen.globalAlpha=shade(px,py)*q.alpha;
      pen.fillText(q.letter,px,py);
    }
    for(let i=0;i<7;i++) {
      const age=(clock*.24+i*.143+k)%1;
      const x=cx+d*L*(.23*cos+.13*sin*upright-age*.1)+5*Math.sin(age*11+i);
      pen.globalAlpha=shade(x,cy)*Math.sin(age*Math.PI)*.83;
      pen.globalAlpha*=bubbles;
      pen.fillText(i%3?'°':'o',x,cy+L*(.23*sin-.13*cos*upright-.38*age));
    }
  }
  // Fish retain their places in the silhouette, even when a click interrupts
  // a transition. Snapshot the weights, so all three destinations can keep moving.
  function enter(target, rest=hold[target]) {
    if(target==='stars' && !skyVisible()) chart();
    for(const pod of pods) for(const q of pod.glyphs) {
      q.fromFish=q.fish;
      q.fromStar=q.star;
    }
    stage=target;
    started=clock-(still.matches ? travel[target] : 0);
    nextAt=started+travel[target]+rest;
    water.dataset.stage=stage;
  }
  function advance() {
    if(stage==='whale') enter('fish');
    else if(stage==='fish' && dark) enter('stars');
    else enter('whale');
  }
  function changeTheme() {
    dark=isDark();
    if(dark) {
      loadSky();
      if(still.matches || stage==='fish') enter('stars');
      else enter('fish',.9);
    } else if(still.matches) enter('whale');
    else if(stage==='stars') enter('fish');
    else nextAt=clock+hold[stage];
  }

  // Loose shoals pass one another at different depths. Each fish has its
  // own place across the current, and can coast or surge along its length.
  const cell=28;
  function current(p,q,t) {
    const a=q.offset+t*q.rate+.065*sin(t*1.8+q.phase);
    const bend=.105*sin(2*a+p.phase+t*.39)+.045*cos(3*a-t*.46);
    return {
      x:p.left+margin*(.49+q.lane*cos(a)+bend+.045*sin(q.phase+t)),
      y:(mobile ? 225 : h*.51)+(mobile ? 94 : h*.39)*(q.reach*sin(a)+q.drift)
    };
  }
  function stock(p) {
    p.left=p.direction>0 ? 0 : w-margin;
    p.time=0;
    p.cols=Math.ceil(margin/cell)+2;
    p.rows=Math.ceil(h/cell)+2;
    p.grid=new Int32Array(p.cols*p.rows);
    p.spacing=min(20,max(7,Math.sqrt(margin*(mobile?210:h)/p.glyphs.length)*.78));
    for(const q of p.glyphs) {
      const seed=random(),group=Math.floor(seed*3);
      q.phase=random()*tau;
      q.depth=random();
      q.offset=p.phase+group*tau/3+(random()+random()-1)*1.36;
      q.lane=.015+.32*random();
      q.reach=.45+.54*random();
      q.drift=(random()-.5)*(1.1-q.reach);
      q.rate=(mobile ? .51 : .32)*(.86+.14*group+.12*q.depth);
      const start=current(p,q,0),ahead=current(p,q,.1);
      q.fx=start.x; q.fy=start.y;
      q.vx=(ahead.x-start.x)*10; q.vy=(ahead.y-start.y)*10;
      q.heading=Math.atan2(q.vy,q.vx);
      q.size=min(p.size,p.spacing*.67);
      q.delay=.13*(1-q.u)+.13*seed;
      q.fromFish=q.fish=Number(stage==='fish');
      q.fromStar=q.star=Number(stage==='stars');
    }
  }
  function shoal(p,dt) {
    const {grid,cols,rows,glyphs,left,spacing}=p;
    p.time+=dt;
    grid.fill(-1);
    for(let i=0;i<glyphs.length;i++) {
      const q=glyphs[i];
      const col=max(1,min(cols-2,1+Math.floor((q.fx-left)/cell)));
      const row=max(1,min(rows-2,1+Math.floor(q.fy/cell)));
      q.bin=col+row*cols;
      q.next=grid[q.bin];
      grid[q.bin]=i;
    }
    for(const q of glyphs) {
      let ax=0,ay=0,near=0,mx=0,my=0;
      for(let row=q.bin-cols;row<=q.bin+cols;row+=cols) {
        for(let k=row-1;k<=row+1;k++) {
          for(let i=grid[k];i!==-1;i=glyphs[i].next) {
            const other=glyphs[i];
            if(other===q) continue;
            const x=other.fx-q.fx,y=other.fy-q.fy,r2=x*x+y*y;
            if(r2>cell*cell) continue;
            const r=Math.sqrt(r2)+.01;
            if(r<spacing) {
              const force=340*(1-r/spacing)/r;
              ax-=x*force;
              ay-=y*force;
            }
            // Match nearby swimmers heading the same way. No centre pull.
            if(other.vx*q.vx+other.vy*q.vy<0) continue;
            const influence=1-r/cell;
            mx+=influence*(other.vx-q.vx);
            my+=influence*(other.vy-q.vy);
            near+=influence;
          }
        }
      }
      const guide=current(p,q,p.time+.42);
      const pull=3.1/max(near,1);
      ax+=mx*pull+7*(guide.x-q.fx)-3.2*q.vx;
      ay+=my*pull+7*(guide.y-q.fy)-3.2*q.vy;
      // Turn before hitting the window edge or crossing into the text.
      const pad=mobile?8:16;
      ax+=24*(max(0,left+pad-q.fx)-max(0,q.fx-left-margin+pad));
      ay+=24*(max(0,(mobile?120:54)-q.fy)-max(0,q.fy-(mobile?334:h-36)));
      q.ax=ax; q.ay=ay;
    }
    for(const q of glyphs) {
      q.vx+=q.ax*dt; q.vy+=q.ay*dt;
      q.fx+=q.vx*dt; q.fy+=q.vy*dt;
      // Limit the turn rate when slowing down to avoid flipping in place.
      const turn=Math.atan2(q.vy,q.vx)-q.heading;
      q.heading+=dt*max(-5,min(5,Math.atan2(sin(turn),cos(turn))*10));
    }
  }

  // Load the same catalogue as Life on the first night only (ESA I/239,
  // HIPPARCOS-NOTICE.md). A slow or offline load must not stop the cycle.
  let requested=false;
  function loadSky() {
    if(requested || window.HipparcosSky) return;
    requested=true;
    const script=document.createElement('script');
    script.src='assets/hipparcos-stars.js?v=20261202-guandong';
    script.onload=()=>{
      if(stage==='stars' && (still.matches || clock<.5 || clock-started<.55)) {
        chart();
        draw();
      }
    };
    document.head.append(script);
  }
  function skyVisible() {
    return pods.some(p=>p.glyphs.some(q=>q.star>0));
  }
  // Local tangent-plane views of Orion and the Big Dipper, in thousandths
  // of a unit sphere. Preprojected from Life's Hipparcos records so the
  // patterns also survive an offline start. The enclosing field still turns.
  const patterns=[
    {
      points:[[3,-167],[-84,-124],[46,-105],[-21,39],[-2,26],[17,10],[-51,173],[92,148]],
      edges:[[0,1],[0,2],[1,3],[2,5],[3,4],[4,5],[3,6],[5,7]],
      light:[.55,1,.81,.74,.76,.68,.67,1]
    },
    {
      points:[[-233,90],[-149,11],[-73,6],[20,-9],[78,45],[194,-27],[162,-115]],
      edges:[[0,1],[1,2],[2,3],[3,4],[4,5],[5,6],[6,3]],
      light:[.86,.73,.76,.62,.72,.73,.92]
    }
  ];
  function constellation(side,ca,sa) {
    const {points,edges,light}=patterns[side];
    const tilt=side ? (mobile ? -.83 : -.58) : .08;
    const xs=points.map(([x,y])=>x*cos(tilt)-y*sin(tilt));
    const ys=points.map(([x,y])=>y*cos(tilt)+x*sin(tilt));
    const scale=min(margin*.63/(max(...xs)-min(...xs)),
      (mobile ? 147 : h*.46)/(max(...ys)-min(...ys)));
    const cx=(side ? 1 : -1)*(w/2-margin*.5);
    const cy=mobile ? 228-h/2 : h*(side ? .07 : -.07);
    const nodes=points.map((_,i)=>{
      const x=cx+(xs[i]-(max(...xs)+min(...xs))/2)*scale;
      const y=cy+(ys[i]-(max(...ys)+min(...ys))/2)*scale;
      return {x:x*ca+y*sa,y:y*ca-x*sa,light:light[i],warm:side===0 && i===1,primary:true};
    });
    return {nodes,edges};
  }
  function chart() {
    const catalog=window.HipparcosSky;
    const scale=max(w,h)*.55, ca=cos(angle), sa=sin(angle);
    const slots=pods.map(()=>[]);
    const dust=[];
    // Stereographic view centred on the north celestial pole.
    if(catalog) {
      const {directions:v,magnitudes,colorIndices}=catalog;
      const limit=min(5400,Math.ceil(w*h/252));
      for(let i=0;i<catalog.count && dust.length<limit;i++) {
        const k=scale/(1+v[i*3+1]);
        const x=-k*v[i*3],y=k*v[i*3+2];
        const px=x*ca-y*sa,py=y*ca+x*sa;
        const edge=w/2-Math.abs(px);
        if(edge<-60 || Math.abs(py)>h*.5+80) continue;
        const side=px<0 ? 0 : 1;
        const light=clamp((6.8-magnitudes[i])/4.5);
        const warm=colorIndices[i]>.75;
        const open=mobile ? Math.abs(py+h/2-225)<142 : Math.abs(py)<h*.45;
        if(slots[side].length<pods[side].glyphs.length && edge>min(28,margin*.12)
          && edge<margin*.94 && open) {
          slots[side].push({x,y,light,warm});
        } else dust.push({x,y,light,warm,alpha:.18+.36*random()});
      }
    }
    const figures=pods.map((_,side)=>constellation(side,ca,sa));
    sky={dust,ca,sa,figures,nextPulse:clock};
    pods.forEach((p,side)=>{
      const stars=slots[side];
      const {nodes}=figures[side];
      for(const [i,q] of p.glyphs.entries()) {
        // Fallback for an unavailable catalogue or an exceptionally thin viewport.
        const x=p.left+random()*margin-w/2;
        const y=mobile ? 98+random()*255-h/2 : (random()-.5)*h*.92;
        q.point=nodes[i] || stars.pop() || {x:x*ca+y*sa,y:y*ca-x*sa,light:random()**3,warm:random()<.22};
        q.fire=-10;
        q.hops=0;
      }
      // Outside the main figures, show local connections only through pulses.
      for(const q of p.glyphs) {
        const nearest=[];
        for(const n of p.glyphs) {
          if(q===n) continue;
          const d=(n.point.x-q.point.x)**2+(n.point.y-q.point.y)**2;
          if(nearest.length===4 && d>=nearest[3].d) continue;
          nearest.push({n,d});
          nearest.sort((a,b)=>a.d-b.d);
          if(nearest.length>4) nearest.pop();
        }
        q.links=nearest;
      }
    });
  }
  function pulse() {
    if(clock>=sky.nextPulse) {
      for(const p of pods) {
        const q=p.glyphs[Math.floor(random()*p.glyphs.length)];
        if(q) { q.fire=clock; q.hops=5; }
      }
      sky.nextPulse=clock+.58+random()*.38;
    }
    for(const p of pods) for(const q of p.glyphs) {
      if(!q.hops || clock<q.fire) continue;
      let branches=random()<.52 ? 2 : 1;
      for(const {n,d} of q.links) {
        if(clock-n.fire<1.35) continue;
        n.fire=clock+.06+min(.16,Math.sqrt(d)/240);
        n.hops=q.hops-1;
        if(!--branches) break;
      }
      q.hops=0;
    }
  }
  // Draw the faint background separately. The brighter foreground consists
  // only of the original fish, with their own magnitude and pulse envelopes.
  function skyBackground(amount,settled) {
    sky.ca=cos(angle); sky.sa=sin(angle);
    pulse();
    pen.save();
    pen.translate(w/2,h/2);
    pen.rotate(angle);
    for(const s of sky.dust) {
      const x=w/2+s.x*sky.ca-s.y*sky.sa;
      const y=h/2+s.y*sky.ca+s.x*sky.sa;
      const r=1+s.light;
      pen.fillStyle=s.warm?'#ffd6a4':'#aacbff';
      pen.globalAlpha=clamp(shade(x,y)*2.25)*amount*s.alpha*(.84+.16*sin(1.6*clock+s.x));
      pen.fillRect(s.x-r/2,s.y-r/2,r,r);
    }
    // Trace only after every fish has reached its star. A slow wave travels
    // between the brightest stars while the fainter field flickers behind it.
    pen.strokeStyle='#a7d5ff';
    pen.lineWidth=mobile ? .85 : 1.05;
    for(const {nodes,edges} of sky.figures) {
      for(const [i,[a,b]] of edges.entries()) {
        const start=nodes[a],end=nodes[b];
        const x=w/2+start.x*sky.ca-start.y*sky.sa;
        const y=h/2+start.y*sky.ca+start.x*sky.sa;
        const wave=.5+.5*cos(clock*1.4-i*.82);
        pen.globalAlpha=shade(x,y)*settled*(.76+.66*wave);
        pen.beginPath();
        pen.moveTo(start.x,start.y);
        pen.lineTo(end.x,end.y);
        pen.stroke();
      }
    }
    pen.restore();
  }
  function glowSprite() {
    const buffer=document.createElement('canvas');
    buffer.width=buffer.height=48;
    const ctx=buffer.getContext('2d');
    const glow=ctx.createRadialGradient(24,24,0,24,24,24);
    glow.addColorStop(0,'#ffffff');
    glow.addColorStop(.12,'#c4e9ffaf');
    glow.addColorStop(.33,'#68b8ff48');
    glow.addColorStop(1,'#5195ff00');
    ctx.fillStyle=glow;
    ctx.fillRect(0,0,48,48);
    return buffer;
  }
  const glow=glowSprite();
  const body=new Path2D('M6 0 Q3 -3 -4 0 Q3 3 6 0Z');
  const tail=new Path2D('M0 0 L-3 -1.9 Q-2 0 -3 1.9Z');
  function starlight(q,x,y,opacity) {
    const {light,warm,primary}=q.point;
    const age=clock-q.fire;
    const flash=age<0 ? 0 : ease(age/.095)*Math.exp(-age*3.3);
    const shimmer=.85+.15*sin(clock*(1.8+q.depth*2)+q.phase);
    const radius=primary ? (mobile ? 10 : 16)*shimmer : 2+light*4+flash*6;
    if(primary || flash>.12) {
      pen.globalAlpha=clamp(opacity*(primary ? .85 : .24+flash));
      pen.drawImage(glow,x-radius,y-radius,2*radius,2*radius);
    }
    pen.globalAlpha=clamp(opacity*((primary ? 1.08 : .31+light*.56)*shimmer+flash*1.3));
    pen.fillStyle=warm ? '#ffce99' : primary || flash>.5 ? '#fff' : '#c4e4ff';
    const r=(primary ? 1.65+light*1.25 : .65+light*.9+flash*1.5)*(mobile ? .76 : 1);
    pen.beginPath();
    pen.arc(x,y,r,0,tau);
    pen.fill();
  }

  function paint(q,wx,wy) {
    const f=q.fish, s=q.star, b=1-f-s;
    const sx=s ? w/2+sky.ca*q.point.x-sky.sa*q.point.y : 0;
    const sy=s ? h/2+sky.sa*q.point.x+sky.ca*q.point.y : 0;
    // Each destination moves underneath the interpolation. Flecks lead and
    // trail the turn along a small arc rather than expanding in straight lines.
    const bend=4*(b*f+b*s+f*s);
    const x=wx*b+q.fx*f+sx*s+sin(q.phase)*bend*min(48,margin*.14);
    const y=wy*b+q.fy*f+sy*s+cos(q.phase)*bend*56;
    const alpha=shade(x,y);
    pen.save();
    const fish=ease((f-.06)/.6);
    const star=ease((s-.21)/.56);
    if(fish && star<1) {
      const scale=q.size*.125*(.76+q.depth*.58)*(.66+.34*fish);
      const beat=sin(q.phase+clock*(7+q.depth*3));
      pen.translate(x,y);
      pen.rotate(q.heading+.075*beat);
      pen.scale(scale,scale);
      pen.globalAlpha=clamp(alpha*(.54+.65*q.depth)*fish*(1-star));
      pen.fill(body);
      pen.translate(-3.65,0);
      pen.rotate(.52*beat);
      pen.fill(tail);
    }
    pen.restore();
    if(star) {
      pen.save();
      starlight(q,x,y,alpha*2.42*star);
      pen.restore();
    }
    if(b>.1 && fish<1 && star<1) {
      pen.globalAlpha=alpha*q.alpha*(1-fish)*(1-star);
      pen.fillText(q.letter,x,y);
    }
  }
  function draw() {
    if(!w || !h) return;
    portrait=mobile ? ease(1-scrollY/105) : 0;
    const dt=clock-previous;
    previous=clock;
    if(!still.matches && clock>=nextAt) advance();
    const t=(clock-started)/travel[stage];
    let stars=0,loose=0,count=0,settled=1;
    for(const p of pods) {
      for(const q of p.glyphs) {
        const progress=still.matches || t>=1 ? 1 : ease((t-q.delay)/.74);
        q.fish=mix(q.fromFish,Number(stage==='fish'),progress);
        q.star=mix(q.fromStar,Number(stage==='stars'),progress);
        stars+=q.star;
        settled=min(settled,q.star);
        loose+=q.fish;
        count++;
      }
    }
    if(!count) return;
    if(loose && dt>0) {
      const steps=Math.ceil(dt/.035);
      for(const p of pods) for(let i=0;i<steps;i++) shoal(p,dt/steps);
    }
    bubbles=1-ease((loose+stars)*2/count);
    pen.clearRect(0,0,w,h);
    if(stars) {
      // Time-lapse rotation, bounded in screen pixels to keep the figures
      // in the margins even on ultrawide screens.
      if(!still.matches) angle-=dt*min(.008,9/w,margin*.022/h);
      const reveal=stage==='stars' && !still.matches ? ease((t-1)*3) : 1;
      skyBackground(stars/count,reveal*ease((settled-.97)/.03));
    }
    ink=still.matches ? Number(dark) : clamp(ink+(dark?dt:-dt)/.65);
    const u=ease(ink);
    pen.fillStyle='rgb('+[mix(33,137,u),mix(101,213,u),mix(137,255,u)].join(',')+')';
    pen.font='12px monospace';
    for(const m of motes) {
      const y=(m.y-clock*m.v%h+h)%h;
      pen.globalAlpha=shade(m.x,y)*.55*(1-stars/count);
      pen.fillText(m.letter,m.x+6*sin(clock*.4+m.v),y);
    }
    pods.forEach(swim);
    pen.globalAlpha=1;
  }
  function animate(now) {
    if(now-last>=1000/25) {
      if(last) clock+=Math.min(.1,(now-last)/1000);
      last=now;
      draw();
    }
    frame=requestAnimationFrame(animate);
  }
  function play() {
    cancelAnimationFrame(frame);
    last=0;
    if(isDark()!==dark) changeTheme();
    if(document.hidden || document.querySelector('dialog[open]')) return;
    draw();
    if(!still.matches) frame=requestAnimationFrame(animate);
  }
  window.addEventListener('click', e=>{
    if(e.button!==0 || e.defaultPrevented || !window.getSelection().isCollapsed ||
       e.target.closest('a,button,nav,dialog,input,select,textarea,label,summary,[role="button"],[contenteditable],.pet-wrapper,.summon-menu')) return;
    advance();
    if(still.matches) draw();
  });
  window.addEventListener('resize',resize);
  document.addEventListener('visibilitychange',play);
  still.addEventListener('change',play);
  const watch=new MutationObserver(play);
  watch.observe(root,{attributes:true,attributeFilter:['data-theme']});
  document.querySelectorAll('dialog').forEach(el=>watch.observe(el,{attributes:true,attributeFilter:['open']}));
  water.dataset.stage=stage;
  if(dark) loadSky();
  resize();
  play();
})();
