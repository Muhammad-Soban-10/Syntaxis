"use strict";
const $ = id => document.getElementById(id);
function closeMenus(){
  document.body.classList.remove("openNav");
  if ($("notifications")) $("notifications").open=false;
}
$("menu")?.addEventListener("click",()=>document.body.classList.toggle("openNav"));
$("shade")?.addEventListener("click",closeMenus);
$("period")?.addEventListener("change",e=>e.target.form.submit());
$("print")?.addEventListener("click",()=>window.print());
document.addEventListener("keydown",e=>{
  if(e.key==="Escape")closeMenus();
  if(e.key==="/" && !e.ctrlKey && !e.metaKey && !e.target.matches("input,textarea,select")){
    e.preventDefault();document.querySelector(".search input")?.focus();
  }
});
document.addEventListener("click",e=>{
  const row=e.target.closest("tr[data-link]");
  if(row && !e.target.closest("a") && !window.getSelection().toString()) location.assign(row.dataset.link);
  if(!e.target.closest("#notifications") && $("notifications"))$("notifications").open=false;
});
if($("chart")){
  const data=JSON.parse($("chart").textContent);
  const colors=["#ff7390","#ffa765","#e8d76f","#c2a3ff"];
  const total=data.severities.reduce((a,b)=>a+b,0);
  const circle='<circle r="64" cx="80" cy="80" stroke-width="17" fill="none" pathLength="100" ';
  let ring=circle+'stroke="#ffffff0c"/>',offset=0;
  data.severities.forEach((value,i)=>{
    if(!value)return;
    const share=100*value/total;
    const gap=share===100?0:Math.min(1.55,share/3);
    ring+=circle+'stroke="'+colors[i]+'" stroke-dasharray="'+(share-gap)+' 100" stroke-dashoffset="'+(-offset)+'" transform="rotate(-90 80 80)"/>';
    offset+=share;
  });
  $("ring").innerHTML=ring;
  const el=$("trend"),tip=$("tip");
  function draw(){
    el.querySelector("svg")?.remove();
    const w=Math.max(210,el.clientWidth),h=196,bottom=h-28,step=(w-52)/(data.dates.length-1);
    const max=4*Math.ceil(Math.max(4,...data.reported,...data.resolved)/4);
    const x=i=>29+step*i,y=v=>bottom-v*(bottom-14)/max;
    let s='<svg viewBox="0 0 '+w+' '+h+'" role="img" aria-label="Daily incident counts">';
    for(let j=0;j<=4;j++){
      const n=max*j/4;
      s+='<path d="M28 '+y(n)+' H'+(w-18)+'" stroke="#c0e8c626" stroke-dasharray="4 5"/><text x="0" y="'+(y(n)+4)+'" fill="#94aa9c" font-size="11">'+n+'</text>';
    }
    const every=Math.ceil((data.dates.length-1)/Math.max(2,Math.floor((w-50)/60)));
    data.dates.forEach((d,i)=>{
      const last=data.dates.length-1;
      if(i===last||(i%every===0 && last-i>=every))s+='<text x="'+x(i)+'" y="191" text-anchor="middle" fill="#a7bbae" font-size="11">'+d+'</text>';
    });
    ["reported","resolved"].forEach((key,k)=>{
      const col=k?"#efc475":"#5cf2a0",list=data[key];
      let path="M"+x(0)+" "+y(list[0]);
      for(let i=1;i<list.length;i++){
        const mid=(x(i-1)+x(i))/2;
        path+=" C"+mid+" "+y(list[i-1])+" "+mid+" "+y(list[i])+" "+x(i)+" "+y(list[i]);
      }
      s+='<defs><linearGradient id="'+key+'" x2="0" y2="1"><stop stop-color="'+col+'" stop-opacity=".32"/><stop offset="1" stop-color="'+col+'" stop-opacity=".01"/></linearGradient></defs>';
      s+='<path d="'+path+' L'+x(list.length-1)+' '+bottom+' H29Z" fill="url(#'+key+')"/><path d="'+path+'" stroke="'+col+'" stroke-width="2.8" fill="none"/>';
      if(list.length<15)list.forEach((v,i)=>s+='<circle cx="'+x(i)+'" cy="'+y(v)+'" r="3.7" fill="'+col+'" stroke="#091d12" stroke-width="1.6"/>');
    });
    data.dates.forEach((date,i)=>{
      s+='<rect data-idx="'+i+'" x="'+Math.max(0,x(i)-step/2)+'" width="'+Math.min(step,w-x(i)+step/2,i===0?29+step/2:step)+'" height="180" fill="transparent" tabindex="0" aria-label="'+date+' reported '+data.reported[i]+' resolved '+data.resolved[i]+'"/>';
    });
    el.insertAdjacentHTML("beforeend",s+"</svg>");
    el.querySelectorAll("[data-idx]").forEach(node=>{
      const i=node.dataset.idx;
      function show(){tip.hidden=false;tip.textContent=data.dates[i]+" · Reported "+data.reported[i]+" · Resolved "+data.resolved[i];}
      node.onpointerenter=show;node.onfocus=show;
      node.onpointerleave=node.onblur=()=>tip.hidden=true;
    });
  }
  new ResizeObserver(draw).observe(el);
}
