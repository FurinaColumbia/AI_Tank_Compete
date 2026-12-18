'use strict';
const el = id => document.getElementById(id);
const {clips, names, stats, hz, label} = JSON.parse(el('data').textContent);
const colors = ['#1761e6', '#dc4b31'];
const paint = ['#3584ff', '#ff5a3a'];
const types = {open:'开阔', mixed:'混合', maze:'迷宫', lanes:'长廊'};
const items = {burst:'裂解', rapid:'速射', fan:'散射', seek:'追踪', beam:'光束',
               boost:'加速', shield:'护盾', basic:'普通弹', shard:'碎片'};
const seconds = t => (t/hz).toFixed(2);
const idText = c => '#' + String(c.id).padStart(3, '0');
const team = (c, seat) => seat ^ Number(c.swap);
const put = (id, text) => { el(id).textContent = text; };
function node(parent, type, text='', cls='') {
  const child = document.createElement(type);
  child.textContent = text;
  child.className = cls;
  parent.append(child);
  return child;
}
function dot(ctx, x, y, r, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI*2);
  ctx.fill();
}
function tank(ctx, x, y, a, side, alive=1, power='') {
  const dark = '#182232';
  ctx.save();
  ctx.translate(x,y);
  ctx.rotate(a);
  if (!alive) ctx.globalAlpha = .18;
  if (power === 'shield') {
    dot(ctx,0,0,.245,'#14bbbc33');
    ctx.lineWidth = .023;
    ctx.strokeStyle = '#099a93';
    ctx.stroke();
  }
  function block(x,y,w,h,color) {
    ctx.fillStyle=color;
    ctx.fillRect(x,y,w,h);
  }
  for (const j of [-1,1]) {
    block(-.207, .123*j-.044,.401,.088, dark);
    for (let i=0; i<5; i++) block(-.171+i*.075,.123*j-.027,.043,.054,'#495467');
  }
  block(-.182,-.122,.355,.244,dark);
  block(-.162,-.104,.319,.208,colors[side]);
  block(-.14,-.092,.026,.184,paint[side]);
  block(.02,-.049,.296,.098,dark);
  block(.06,-.029,.225,.058,paint[side]);
  dot(ctx,0,0,.122,dark);
  dot(ctx,0,0,.099,paint[side]);
  if (alive && power && power !== 'shield') dot(ctx,0,0,.045,'#fff3a6');
  if (!alive) {
    ctx.globalAlpha=.65;
    ctx.rotate(.78-a);
    block(-.13,-.016,.26,.032,dark);
    block(-.016,-.13,.032,.26,dark);
  }
  ctx.restore();
}
function draw(canvas,c,t,mini=false) {
  const ctx = canvas.getContext('2d');
  if (!mini) {
    const ratio = Math.max(2,window.devicePixelRatio);
    const wd = Math.round(canvas.clientWidth*ratio), ht = Math.round(canvas.clientHeight*ratio);
    if (wd !== canvas.width || ht !== canvas.height) {
      canvas.width=wd;
      canvas.height=ht;
    }
  }
  const W=canvas.width, H=canvas.height;
  const b=c.board, k=Math.min(W/(b.width+.55), H/(b.height+.55));
  const [tanks,bullets,drops]=c.frames[t];
  ctx.setTransform(1,0,0,1,0,0);
  ctx.fillStyle='#edf0f3';
  ctx.fillRect(0,0,W,H);
  ctx.save();
  ctx.translate((W-b.width*k)/2,(H-b.height*k)/2);
  ctx.scale(k,k);
  ctx.fillStyle='#e0e3e6';
  ctx.fillRect(0,0,b.width,b.height);
  ctx.fillStyle='#454e5b';
  ctx.beginPath();
  for (const [x,y,u,v] of b.walls) ctx.rect(x,y,u-x,v-y);
  ctx.fill('nonzero');
  for (const [x,y,kind] of drops) {
    ctx.save();
    ctx.translate(x,y);
    ctx.rotate(Math.PI/4);
    ctx.fillStyle='#975900';
    ctx.fillRect(-.15,-.15,.30,.30);
    ctx.fillStyle='#ffd358';
    ctx.fillRect(-.128,-.128,.256,.256);
    ctx.rotate(-Math.PI/4);
    ctx.fillStyle='#503100';
    ctx.textAlign='center';
    ctx.textBaseline='middle';
    ctx.font='bold 18px sans-serif';
    ctx.scale(.011,.011);
    ctx.fillText({rapid:'R',shield:'S',fan:'F',boost:'+',seek:'T',burst:'B',beam:'L'}[kind],0,1);
    ctx.restore();
  }
  if (!mini && trails) {
    ctx.lineCap='round';
    ctx.lineJoin='round';
    for (const [id,seat,x,y] of bullets) {
      const points=[[x,y]];
      for (let j=t-1; j>=Math.max(0,t-24); j--) {
        const shot=c.frames[j][1].find(s=>s[0]===id);
        if (!shot) break;
        points.push([shot[2],shot[3]]);
      }
      ctx.strokeStyle=colors[team(c,seat)];
      ctx.lineWidth=.032;
      for (let j=1; j<points.length; j++) {
        ctx.globalAlpha=.72*(1-j/25);
        ctx.beginPath();
        ctx.moveTo(...points[j-1]);
        ctx.lineTo(...points[j]);
        ctx.stroke();
      }
    }
    ctx.globalAlpha=1;
  }
  for (const [seat,[x,y,a,alive,power]] of tanks.entries()) {
    const side=team(c,seat);
    if (mini) dot(ctx,x,y,.38,colors[side]);
    else tank(ctx,x,y,a,side,alive,power);
  }
  for (const [,seat,x,y,kind] of bullets) {
    dot(ctx,x,y,.054,'#172130');
    dot(ctx,x,y,.035,kind==='basic'?paint[team(c,seat)]:'#ffd14f');
  }
  for (const e of c.events) {
    const age=t-e.t;
    if (mini || age<0 || age>18) continue;
    ctx.globalAlpha=1-age/19;
    if (e.op==='beam' && age<8) {
      ctx.strokeStyle=paint[team(c,e.seat)];
      ctx.lineWidth=.045;
      ctx.beginPath();
      e.path.forEach(([x,y],j)=>j===0?ctx.moveTo(x,y):ctx.lineTo(x,y));
      ctx.stroke();
    }
    if (['hit','block','split'].includes(e.op)) {
      ctx.lineWidth=.04;
      ctx.strokeStyle=e.op==='block'?'#19abac':'#df7e10';
      ctx.beginPath();
      ctx.arc(e.x,e.y,.085+age*.019,0,2*Math.PI);
      ctx.stroke();
    }
    ctx.globalAlpha=1;
  }
  ctx.restore();
}
function table(id,heads,rows) {
  for (const [n,values] of [heads,...rows].entries()) {
    const tr=node(el(id),'tr');
    values.forEach(text=>node(tr,n?'td':'th',text));
  }
}
function summary() {
  put('meta',label+'  ·  '+stats.games/2+' 张地图  /  '+stats.games+' 局');
  put('draws',stats.draws+' 平');
  names.forEach((name,i)=>{
    put('name'+i,name);
    put('wins'+i,stats.wins[i]+' 胜  ·  '+stats.wins[1-i]+' 负');
    put('score'+i,stats.score[i]);
    const ctx=el('avatar'+i).getContext('2d');
    ctx.scale(215,215);
    tank(ctx,.30,.23,i?Math.PI+.13:-.13,i);
  });
  const labels=[names[0]+' 胜','平局',names[1]+' 胜'];
  [stats.wins[0],stats.draws,stats.wins[1]].forEach((n,i)=>{
    const color=[colors[0],'#a5afbd',colors[1]][i];
    if (n) {
      const bar=node(el('bar'),'div');
      bar.style.background=color;
      bar.style.flex=n;
    }
    node(el('legend'),'span',labels[i]+' '+n+' ('+(100*n/stats.games).toFixed(1)+'%)').style.color=i===1?'#5c6b7e':color;
  });
  const ci=stats.a_score_interval_pct;
  put('details','每局平均 '+stats.mean_seconds+' 秒。'+(ci ? names[0]+' 的得分率为 '+
    (100*stats.score[0]/stats.games).toFixed(2)+'%，按地图成对重采样估计的 95% 区间为 '+ci.join('% ～ ')+'%。':''));
  const metrics={shots:'发射弹数',hits:'命中对手',bank_hits:'反弹命中',self_hits:'自伤',pickups:'拾取道具',
                 faults:'技术故障',timeouts:'决策超时',crashes:'异常或退出',illegal:'无效动作',mean_us:'平均决策 (μs)'};
  table('players',['项目',...names],Object.entries(metrics).map(([key,title])=>[title,...stats.players.map(p=>p[key])]));
  table('families',['类型',...names,'平局'],Object.entries(stats.maps).map(([k,v])=>[types[k]+' · '+v.games+' 局',...v.score,v.draws]));
  table('sizes',['宽 × 高','局数','平均秒数','平局','拾取道具'],Object.entries(stats.sizes)
    .sort(([a],[b])=>a.split('×').reduce((x,y)=>x*y)-b.split('×').reduce((x,y)=>x*y))
    .map(([k,v])=>[k,v.games,v.mean_seconds,v.draws,v.pickups]));
}
let current, visible, isPreview=false, tick=0, playing=false, trails=true, last=0, clock=0, raf=0;
function note(e) {
  const who=names[team(current,e.seat)];
  if (e.op==='spawn') return '补给出现 · '+items[e.kind];
  if (e.op==='pickup') return who+' 拾取了'+items[e.kind];
  if (e.op==='block') return who+' 的护盾挡住了一发'+items[e.kind];
  if (e.op==='hit') {
    const source=names[team(current,e.by)];
    return source+' · '+items[e.kind]+(e.bounces?'反弹 '+e.bounces+' 次后':'')+
      (e.by===e.seat?'击中自己':'命中'+who);
  }
  if (e.op==='beam') return who+' 发射了光束';
  if (e.op==='split') return '裂解弹分裂成 6 枚碎片';
  return '';
}
function seek(n) {
  if (!current) return;
  isPreview=false;
  tick=Math.min(current.ticks,Math.max(0,n));
  el('seek').value=tick;
  el('fill').style.width=(100*tick/current.ticks)+'%';
  put('time',seconds(tick)+' / '+seconds(current.ticks)+' s');
  const recent = current.events.filter(e=>e.t<=tick && e.t>tick-hz*1.3);
  let message=recent.length ? note(recent[recent.length-1]) : '';
  if (tick===current.ticks) {
    message={survived:'存活判胜',timeout:'时间到，双方存活',double:'双方阵亡，平局'}[current.reason];
    const hits=current.events.filter(e=>e.op==='hit');
    if (hits.length) message+=' · '+note(hits[hits.length-1]);
  }
  if (!message) {
    const powers=current.frames[tick][0].map((tank,i)=>tank[3] && tank[4] ?
      names[team(current,i)]+' · '+items[tank[4]]+' '+(tank[5]/hz).toFixed(1)+'s':'').filter(Boolean);
    message=powers.join('   /   ') || '空格播放或暂停 · ← → 逐帧 · 黄色标记为拾取，红色标记为命中';
  }
  put('notice',message);
  draw(el('field'),current,tick);
}
function pause() {
  cancelAnimationFrame(raf);
  playing=false;
  el('play').firstChild.className='play';
  el('play').setAttribute('aria-label','播放');
}
function animate(now) {
  if (!playing) return;
  clock+=Math.max(0,now-last)*hz*Number(el('speed').value)/1000;
  last=now;
  if (Math.floor(clock)!==tick) seek(Math.floor(clock));
  if (tick>=current.ticks) pause();
  else raf=requestAnimationFrame(animate);
}
function toggle() {
  if (playing) return pause();
  if (isPreview || tick>=current.ticks) seek(0);
  clock=tick;
  last=performance.now();
  playing=true;
  el('play').firstChild.className='pause';
  el('play').setAttribute('aria-label','暂停');
  raf=requestAnimationFrame(animate);
}
function preview(c) {
  const hit=c.events.find(e=>e.op==='hit');
  return Math.max(0,(hit ? hit.t : Math.floor(c.ticks/2))-Math.floor(hz*.35));
}
function choose(c, previewFrame=false) {
  pause();
  current=c;
  const b=c.board;
  put('gameid','第 '+c.id+' 局');
  put('map',types[b.kind]+' · '+b.width+'×'+b.height);
  put('outcome',c.winner===-1?'平局':names[c.winner]+' 胜');
  el('outcome').style.color=colors[c.winner]||'#647181';
  el('markers').replaceChildren();
  for (const e of c.events) {
    if (e.op!=='hit' && e.op!=='pickup') continue;
    const m=node(el('markers'),'i','',e.op);
    m.style.left=(100*e.t/c.ticks)+'%';
  }
  el('seek').max=c.ticks;
  for (const row of el('list').children) {
    const selected=Number(row.dataset.id)===c.id;
    row.classList.toggle('selected',selected);
    row.setAttribute('aria-current',selected?'true':'false');
    if (selected) {
      const list=el('list');
      const a=row.getBoundingClientRect(), b=list.getBoundingClientRect();
      if (a.top<b.top) list.scrollTop+=a.top-b.top;
      else if (a.bottom>b.bottom) list.scrollTop+=a.bottom-b.bottom;
    }
  }
  seek(previewFrame?preview(c):0);
  if (previewFrame) {
    isPreview=true;
    put('notice','精彩瞬间预览 · 点击播放从开局观看，或拖动时间轴');
  }
}
function list() {
  const filter=el('filter').value;
  visible=clips.filter(c=>filter==='all'||c.tags.includes(filter));
  el('list').replaceChildren();
  put('count',visible.length);
  const shown={};
  for (const c of visible) {
    const row=node(el('list'),'button','','row');
    row.dataset.id=c.id;
    row.title=c.tags.join(' · ');
    const thumb=node(row,'canvas','','thumb');
    thumb.width=240;
    thumb.height=168;
    draw(thumb,c,preview(c),true);
    const text=node(row,'div','','row-text');
    const top=node(text,'div','','row-top');
    const caption=filter==='all' ? [...c.tags].sort((a,b)=>(shown[a]||0)-(shown[b]||0))[0] : filter;
    shown[caption]=(shown[caption]||0)+1;
    node(top,'span',caption);
    node(top,'small',idText(c));
    const bottom=node(text,'div','','row-bottom');
    node(bottom,'span',c.winner===-1?'平局':names[c.winner]+' 胜').style.color=colors[c.winner]||'';
    node(bottom,'span',c.board.width+'×'+c.board.height+' · '+seconds(c.ticks)+'s');
    row.onclick=()=>choose(c);
  }
  el('advance').disabled=visible.length<2;
  choose(visible[0], true);
}
function tab(show) {
  pause();
  el('watch').classList.toggle('active',show);
  el('analysis').classList.toggle('active',!show);
  el('replays').hidden=!show;
  el('stats').hidden=show;
  if (show) draw(el('field'),current,tick);
}
el('analysis').onclick=()=>tab(false);
el('watch').onclick=()=>tab(true);
el('play').onclick=toggle;
el('trail').onclick=()=>{
  trails=!trails;
  el('trail').setAttribute('aria-pressed',String(trails));
  draw(el('field'),current,tick);
};
el('seek').oninput=e=>{pause();seek(Number(e.target.value));};
el('start').onclick=()=>{pause();seek(0);};
el('back').onclick=()=>{pause();seek(tick-1);};
el('next').onclick=()=>{pause();seek(tick+1);};
el('advance').onclick=()=>{choose(visible[(visible.indexOf(current)+1)%visible.length]);toggle();};
el('filter').onchange=list;
window.addEventListener('resize',()=>{ if (current && !el('replays').hidden) draw(el('field'),current,tick); });
document.addEventListener('visibilitychange',()=>{if (document.hidden) pause();});
document.addEventListener('keydown',e=>{
  if (el('replays').hidden || e.target.matches('select,input') || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.code==='Space') toggle();
  else if (e.code==='ArrowLeft' || e.code==='ArrowRight') {
    pause();
    seek(tick+(e.code==='ArrowLeft'?-1:1));
  } else return;
  e.preventDefault();
});
summary();
if (!clips.length) {
  el('watch').disabled=true;
  el('watch').title='全部对局均为技术判定，无可播放轨迹';
  tab(false);
} else {
  for (const tag of new Set(clips.flatMap(c=>c.tags))) node(el('filter'),'option',tag).value=tag;
  list();
}
