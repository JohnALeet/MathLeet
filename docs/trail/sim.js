// Design model; no student files or saves. node sim.js /path/to/game
'use strict';
const T=require("./treasure.json"), B=require("./bestiary.json");
const C = {runs:2000, seed:531, stride:1009, rates:[3,10,25], weeks:[1,4,12], days:5,
  hero:'pen', fights:3, studyXP:T.study.starterXPPerDistinctFind, winXP:2, greatXP:3, bossXP:4, cap:60, cost:60, exponent:1,
  greatEvery:5, bossEvery:T.boss.everyFights, greatHP:1.6, greatPower:1.25,
  hillCap:15, retreat:4, baseHP:12,hpStep:4,hpGrowth:1.06,basePower:3,powerStep:.8,powerGrowth:1.05,
  ordinary:T.ordinary.chanceOnWin,great:T.great.chanceOnWin,boss:T.boss.chanceOnWin, maxDry:T.maxDryWins, favorite:T.affinityChance, greatFine:T.great.qualityWeights.Fine/(T.great.qualityWeights.Common+T.great.qualityWeights.Fine), chooseEvery:3, fits:["pen","cord"],
  guardScale:4, percent:100, slice:2, normalDivisor:4,reverseDivisor:8,
  workFloor:T.study.least,rankFloor:2, byType:[100,70,50,40],studyCost:100, oldWaveDivisor:2,
  // Time assumptions in seconds, not telemetry. At normal speed; skip optional forks in both arms.
  beat:.420, victory:1.100, shownBlows:3, readStop:10, inspectWork:4,
  lcgA:1664525,lcgB:1013904223,lcgMod:4294967296};
const G=require(require('path').resolve(process.argv[2]||'.','home/gear.js'));
const assert=require('node:assert/strict');
const rng=s=>()=>((s=(Math.imul(s,C.lcgA)+C.lcgB)>>>0)/C.lcgMod);
const needs=l=>Math.round(C.cost*l**C.exponent);
const checkpoints=new Set(C.weeks), last=Math.max(...C.weeks), slots=Object.keys(G.SLOTS);
const totals={}, extrema={}, perLeg={};
const pieces=Object.fromEntries(T.newPieces.map(p=>[p.id,p]));
assert.deepEqual(B.slips.map(s=>[s.name,s.slot]),T.slips.map(s=>[s.name,s.slot]));
assert.deepEqual(B.slips.map(s=>s.name),G.SLIPS.map(s=>s.name));
assert.deepEqual(B.bosses.map(b=>T.boss.sources[b.name]),T.boss.cycle);
for(const slot of slots) assert.deepEqual(T.kindsBySlot[slot].slice().sort(),Object.keys(G.KINDS).filter(k=>G.KINDS[k].slot===slot).sort());
const pick=(a,r)=>a[Math.floor(r()*a.length)];
const others=Object.fromEntries(slots.map(k=>[k,slots.filter(s=>s!==k)]));
// Same attack RNG and blow limit as gear.fight; apply traits before clipping damage.
function trailFight(me,hp,f,rule,rnd){
 let left=f.max,count=0,replies=0,pocket=0;const soften=100/(100+C.guardScale*me.guard),near=n=>Math.max(1,Math.round(n*(.85+.3*rnd())));
 const strike=n=>{count++;left-=near(n)};
 if(me.shot)strike(me.shot);
 while(left>0&&hp>0&&count<200){strike(me.power);if(left>0&&rnd()*100<me.swift)strike(me.power);if(left<=0)break;
   count++;if(rnd()*100<me.block)continue;
   const raw=near(f.power*soften),k=raw<=Math.round(f.power*100/(100+C.guardScale*me.guard))?0:Math.min(C.slice,Math.floor(raw/(rule==='reverse'?C.reverseDivisor:C.normalDivisor)));
   let n=raw;if(++replies===1){if(rule==='reverse')n-=2*k;if(rule==='omit'||rule==='carry')n-=k;if(rule==='carry')pocket=k}
   if(replies===2)n+=rule==='echo'?k:pocket;hp=Math.max(0,hp-n);
 }return {won:left<=0,hp,count};
}
// A signature keeps its own effect and identity, only the stock slot stat roll survives.
function signature(id,level,rnd){const p=pieces[id],stock=G.roll({slot:p.slot,quality:0,level,rnd});
 const value=G.worth(stock)-Number(!!G.KINDS[stock.kind].does)+Number(!!p.does);
 return {item:{...stock,kind:id},value};}
function trial(rate,next,index,observe){
 const rnd=rng(C.seed+index*C.stride+rate),on={weapon:G.roll({level:1,quality:0,kind:C.hero,rnd})};
 let l=1,xp=0,s=G.sum(l,on),study=0,sl=1,cut=0,ordinal=0,hill=1,dry=0;
 let wins=0,road=0,paper=0,pval=0,rval=0,fx=0,seconds=0,maxDay=0,day=0,cnt=0,loss=0,dayStart=0,choices=0;
 const add=v=>{xp+=v;while(l<C.cap && xp-cut >= (next?needs(l):G.needs(l))){cut+=next?needs(l):G.needs(l);l++;s=G.sum(l,on)}};
 function equip(g){const slot=(pieces[g.kind]||G.KINDS[g.kind]).slot;if(!on[slot]){on[slot]=g;s=G.sum(l,on)}}
 function give(opt,source){const g=G.roll({...opt,rnd});equip(g);paper++;const v=G.worth(g);if(source==='work')pval+=v;return v;}
 function walk(demo,ticket){let hp=s.energy;const gearCount=Object.keys(on).length;const pending=[],loan=next&&demo,entryXP=xp,entryRoad=road,gearBefore=loan?{...on}:null;
 for(let w=1;w<=C.fights;w++){
   ordinal++;const boss=next&&ordinal%C.bossEvery===0, big=next&&ordinal%C.greatEvery===0;
   const f=next?{kind:Math.floor(rnd()*G.SLIPS.length),big,max:Math.round((C.baseHP+C.hpStep*hill)*C.hpGrowth**hill*(big?C.greatHP:1)),power:Math.round((C.basePower+C.powerStep*hill)*C.powerGrowth**hill*(big?C.greatPower:1))}:G.slipAt(w,rnd);
   const bossId=boss?(ordinal/C.bossEvery-1)%B.bosses.length:0;
   const result=next?trailFight(s,hp,f,boss?B.bosses[bossId].rule:B.slips[f.kind].rule,rnd):G.fight(s,hp,f,rnd);hp=result.hp;
   seconds+=C.beat*(1+(next?Math.min(C.shownBlows,result.count):result.blows.length));
   if(!result.won){loss++;if(!next)break;hp=s.energy;hill=Math.max(1,hill-C.retreat);continue}
   seconds+=C.victory;const prev=l,luck=s.luck;
   if(next)hill=Math.min(C.hillCap,hill+1);
   const gain=next?{xp:boss?C.bossXP:big?C.greatXP:C.winXP,chance:boss?C.boss:big?C.great:C.ordinary}:G.spoils(w,f.big);
   if(!loan){wins++;add(gain.xp);fx+=gain.xp;}if(l>prev)hp=s.energy;
   const rollR=next?ticket.reward[w-1]:rnd;
   if(rollR()<gain.chance || next&&dry>=C.maxDry){dry=0;let item,value;
     if(boss)({item,value}=signature(T.boss.cycle[bossId],ticket.level,rollR));
     else if(next){const favored=T.slips[f.kind].slot,slot=rollR()<C.favorite?favored:pick(others[favored],rollR);
       item=G.roll({level:ticket.level,kind:pick(T.kindsBySlot[slot],rollR),quality:Number(big&&rollR()<C.greatFine),rnd:rollR});}
     else item=G.roll({level:Math.max(1,Math.round((l+w)/C.oldWaveDivisor)),luck:G.runLuck({wave:w,right:0},luck),rnd});
     if(!loan){road++;rval+=value??G.worth(item);if(next)pending.push(item);else equip(item)}
   }else if(next){dry++;assert.ok(dry<=C.maxDry)}
 }
 if(next)assert.equal(Object.keys(on).length,gearCount);
 pending.forEach(equip);if(loan){dry=0;assert.equal(xp,entryXP);assert.equal(road,entryRoad);assert.deepEqual(on,gearBefore)}
 seconds+=C.readStop;
 }
 const fund=()=>({level:l,reward:Array.from({length:C.fights},()=>rng(Math.imul(rnd()*C.lcgMod,2654435761)))});
 for(let week=1;week<=last;week++){
 const startChoices=choices,startLevel=l;
 for(let d=1;d<=C.days;d++){
 dayStart=seconds;day=Math.floor(rate*d/C.days)-Math.floor(rate*(d-1)/C.days);
 if(day&&cnt===0)walk(true,next&&fund());
 for(let i=0;i<day;i++){
   if(next)add(C.studyXP);const ticket=next&&fund();study+=C.byType[Math.min(cnt++,C.byType.length-1)];
   while(study>=C.studyCost*sl*(sl+1)/2){sl++;give({level:l,least:C.rankFloor,luck:s.luck},'rank')}
   const empty=slots.filter(k=>!on[k]);
   const wornWeapon=on.weapon;
   const slot=next?pick(empty.length?empty:slots,rnd):undefined;
   const floor=next?(T.chestFloors[slot].filter(([at])=>at<=l).at(-1)?.[1]??C.workFloor):C.workFloor;
   const value=give({level:l,least:floor,luck:s.luck,slot},'work');seconds+=C.inspectWork;
   // Optional fitting at settlement: same rolled weapon stats for either move. Both alternatives
   // share one entitlement; the cohort keeps the default item. No extra piece/XP for inspecting.
   if(next&&cnt%C.chooseEvery===0){const alt=G.roll({level:l,least:C.workFloor,kind:C.fits[0],luck:s.luck,rnd:rng(C.seed+index*C.stride+cnt)});
     const base=wornWeapon.quality>=C.workFloor&&G.worth(wornWeapon)>G.worth(alt)?wornWeapon:alt;
     const pair=C.fits.map(kind=>({...base,kind}));assert.equal(G.worth(pair[0]),G.worth(pair[1]));
     assert.ok(G.KINDS[pair[0].kind].hit({deep:false})>G.KINDS[pair[1].kind].hit({deep:false})&&G.KINDS[pair[0].kind].hit({deep:true})<G.KINDS[pair[1].kind].hit({deep:true}));choices++;}
   const before=rval, bossLeg=Math.floor((ordinal+C.fights)/C.bossEvery)>Math.floor(ordinal/C.bossEvery);walk(false,ticket);
   if(next){const e=extrema[[rate,bossLeg]]||=[0,0,0];e[0]+=value;e[1]+=rval-before;e[2]++;const by=perLeg[[rate,cnt]]||=[0,0];by[0]+=value;by[1]+=rval-before}
 }
 maxDay=Math.max(maxDay,seconds-dayStart);
 }
 if(next&&rate===C.chooseEvery)assert.ok(choices>startChoices||l>startLevel);
 if(checkpoints.has(week)&&observe)observe({week,l,road,paper,sl,fx,xp,wins,seconds,on});
 if(checkpoints.has(week)){const a=totals[[rate,week,+next]]||={};for(const [k,v] of Object.entries({l,road,paper,pval,rval,fx,xp,seconds,loss,sl,wins}))a[k]=(a[k]||0)+v/C.runs;a.maxDay=Math.max(a.maxDay||0,maxDay);if(next){assert.equal(ordinal,C.fights*(1+cnt));assert.equal(xp-fx,C.studyXP*cnt);assert.ok(dry<=C.maxDry)}}
 }
}
if(require.main===module){
console.log('rate week | now/trail: mean starter level, mob pieces, study pieces (including rank), cumulative min | trail study XP%, result/leg worth, peak day min');
for(const rate of C.rates){for(let i=0;i<C.runs;i++){trial(rate,false,i);trial(rate,true,i)}
 for(const w of C.weeks){const [a,b]=[0,1].map(j=>totals[[rate,w,j]]),fmt=x=>x.toFixed(2);
 const direct=C.studyXP*rate*w;let closed=1,remaining=direct;while(closed<C.cap&&remaining>=needs(closed))remaining-=needs(closed++);assert.equal(closed,Math.min(C.cap,Math.floor((1+Math.sqrt(1+8*direct/C.cost))/2)));assert.ok(b.pval>b.rval);assert.equal(Math.round(a.paper),Math.round(b.paper));
 console.log(rate,w,...[a,b].map(x=>[x.l,x.road,x.paper,x.seconds/60].map(fmt).join('/')),fmt(100*(1-b.fx/b.xp)),fmt(b.pval/(rate*w)),fmt(b.rval/(rate*w)),fmt(b.maxDay/60),'studyLevel',Math.round(b.sl),'closed now/trail',`1/${closed}`,'worth ratio',fmt(b.pval/b.rval),'drops/100 wins',fmt(100*a.road/a.wins),fmt(100*b.road/b.wins));}}
for(const [k,[chest,mob,n]] of Object.entries(extrema)){console.log('rate,bossLeg',k,'chest/leg worth',chest/n,mob/n,'ratio',chest/mob);assert.ok(chest>mob)}
const ratios=Object.values(perLeg).map(([work,road])=>work/road);assert.ok(Math.min(...ratios)>1);console.log('smallest chest/leg mean worth ratio by rate and leg ordinal',Math.min(...ratios));
console.log('modeled light weeks with a fitting or level',Math.max(...C.weeks)*C.runs);
console.log('first level costs',Array.from({length:6},(_,i)=>needs(i+1))); console.log('upper bound seconds per full trail leg incl chest', C.inspectWork+C.readStop+C.fights*(C.beat*(1+C.shownBlows)+C.victory));

const legSeconds=C.readStop+C.fights*(C.beat*(1+C.shownBlows)+C.victory);
console.log('all heavy solves on one day, maximum modeled minutes including welcome',
  (legSeconds+Math.max(...C.rates)*(C.inspectWork+legSeconds))/60);
}
module.exports={trial,signature,trailFight};
