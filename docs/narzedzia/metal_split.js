process.chdir(__dirname);
const H=require('./hit20.js'), B=require('./backtest.js');
const fs=require('fs');
const per=(sym,tf,s,k,from,to)=>{const f=`data/${sym}_${tf}.csv`; if(!fs.existsSync(f)) return null; const c=B.loadCsv(f).filter(b=>b.h>b.l); const O=[H.outcomes(c,s,1),H.outcomes(c,s,-1)];
  let n=0,sum=0,hit=0,sl=0,ss=0; const key=k===10?'R10':'R20', hk=k===10?'h10':'h20';
  for(let i=220;i<c.length-1;i++){ if(c[i].t<from||c[i].t>=to) continue; for(const o of O){ n++; sum+=o[key][i]; hit+=o[hk][i]; } }
  return n? {n, mean:sum/n, p:hit/n}:null; };
const Y=y=>Date.UTC(y,0,1), HY=(y,m)=>Date.UTC(y,m,1);
const periods=[['2024H2',HY(2024,6),Y(2025)],['2025H1',Y(2025),HY(2025,6)],['2025H2',HY(2025,6),Y(2026)],['2026H1',Y(2026),HY(2026,6)],['2026H2',HY(2026,6),Y(2027)]];
for (const tf of ['1H','4H']) for (const k of [10,20]) {
  console.log(`\n--- ${tf}, stop 1,0%, cel ${k}R, losowe wejścia obie strony: śr. R po opłacie (trafność; fair ${(100/(k+1)).toFixed(1)}%) ---`);
  for (const sym of ['PAXGUSDT','XAUUSDT','XAGUSDT','BTCUSDT','ETHUSDT']) {
    const row=periods.map(([nm,a,b])=>{const r=per(sym,tf,0.01,k,a,b); return r? `${nm}: ${r.mean.toFixed(2)} (${(r.p*100).toFixed(1)}%)`:`${nm}: –`;});
    console.log(sym.padEnd(9), row.join(' | '));
  }
}
