const fs=require('fs');const f=process.argv[2];
const els={};
function mk(){return {style:{},dataset:{},children:[],addEventListener(){},setAttribute(){},querySelector(){return null},tHead:{innerHTML:'',addEventListener(){},querySelector(){return null}},tBodies:[{innerHTML:'',addEventListener(){}}],value:'',textContent:'',innerHTML:'',checked:false,focus(){}}}
global.document={getElementById(id){return els[id]||(els[id]=mk())}};
global.fetch=()=>Promise.resolve({json:()=>JSON.parse(fs.readFileSync(f,'utf8'))});
global.navigator={};
let js=fs.readFileSync('chk.js','utf8');
js=js.replace('bind();','bind();global.__st=()=>({DATA,CUR,st});');
eval(js);
setTimeout(()=>{
 const {DATA}=global.__st();const out={};
 DATA.forEach(o=>{out[o.m+'.'+o.c]={c:o.c,m:o.m,n:o.n,mc:o.mc,cp:o.cp!=null?o.cp:o.px,d1:o.d1,r20:o.r20,r60:o.r60,rsi:o.rsi,dm60:o.dm60,buy:o.buy,strong:o.strong,watch:o.watch,sell:o.sell,up:o.up60,edges:o.edges,sp:o.sp,why:o.why,e:[o.e1,o.e2,o.e3].map(Math.round),score:o.score}});
 fs.writeFileSync(process.argv[3],JSON.stringify(out));
},300);
