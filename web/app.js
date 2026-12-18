"use strict";
const $ = id => document.getElementById(id);
const paths = {
  arrow: "M4 12h16m-7-7 7 7-7 7",
  open: "M6 18 18 6M7 6h11v11",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  cap: "M2 9 12 4 22 9 12 14ZM6 11v6q6 5 12 0v-6m4-2v8",
  calendar: "M3 6h18v15H3zM7 3v6m10-6v6M3 11h18M7 15h2m4 0h4",
  case: "M2 7h20v13H2zM8 7V4h8v3M2 11q10 5 20 0m-10 1v4",
  stack: "M2 7 12 2 22 7 12 12ZM2 12l10 5 10-5M2 17l10 5 10-5"
};
function icon(name,size=20) {
  const node=document.createElementNS("http://www.w3.org/2000/svg","svg");
  for(const [key,value] of Object.entries({width:size,height:size,viewBox:"0 0 24 24",fill:"none",
    stroke:"currentColor","stroke-width":1.7,"stroke-linejoin":"round","stroke-linecap":"round","aria-hidden":"true"}))
    node.setAttribute(key,value);
  const path=document.createElementNS(node.namespaceURI,"path");
  path.setAttribute("d",paths[name]);
  node.append(path);
  return node;
}
function el(tag,text="",cls="") {
  const node=document.createElement(tag);
  node.className=cls;
  node.textContent=text;
  return node;
}
function details(label,desc="") {
  const box=el("details"), summary=el("summary",label);
  if(desc) summary.append(el("small","  ·  "+desc));
  box.append(summary);
  return box;
}
function action(label, fn) {
  const b=el("button",label,"secondary");
  b.type="button";
  b.onclick=fn;
  return b;
}
async function api(route,question) {
  const res=await fetch("/api/"+route,question ? {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question})
  } : {});
  if(!res.ok) throw new Error((await res.json().catch(()=>({}))).error || "Erreur du serveur local.");
  return res.json();
}
function route(){
  const hash=location.hash.slice(1);
  const page=["corpus","comparaison"].includes(hash) ? hash : "assistant";
  for (const s of document.querySelectorAll("main>section")) s.hidden=s.id!==page;
  for (const a of document.querySelectorAll("nav a")) {
    a.classList.toggle("active",a.hash==="#"+page);
    if(a.hash==="#"+page) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  }
  window.scrollTo(0,0);
}
window.addEventListener("hashchange",route);
route();
document.querySelector("[data-icon]").append(icon("arrow"));
const examples=[
  ["calendar","Inscriptions","Puis-je m’inscrire après le 15 septembre ?"],
  ["cap","Bourses","Quels justificatifs faut-il pour une bourse sociale ?"],
  ["book","Bibliothèque","La bibliothèque est-elle ouverte le 3 octobre 2026 ?"],
  ["case","Stages","Quelle est la durée minimale d’un stage de licence ?"]
];
for (const [name,topic,q] of examples){
  const b=el("button","","example"),tile=el("span","","tile"),copy=el("span");
  tile.append(icon(name,22));
  copy.append(el("small",topic),q);
  b.append(tile,copy,icon("open",17));
  b.onclick=()=>{$("question").value=q;$("question").focus()};
  $("suggestions").append(b);
}
let version, docs=[], passages=[];
const recent = new Map();
const simple=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/’/g,"'");
function highlight(node,text,filter){
  node.textContent="";
  const start=simple(text).indexOf(filter);
  if(!filter||start<0){node.textContent=text;return}
  node.append(text.slice(0,start),el("mark",text.slice(start,start+filter.length)),text.slice(start+filter.length));
}
function locationText(p){
  const lines=p.line_start ? " · l. "+p.line_start+(p.line_end!==p.line_start?"–"+p.line_end:""):"";
  return p.fichier+lines+" · v"+p.version+" · "+p.date_publication;
}
function renderDocs(){
  const filter=simple($("filter").value.trim());
  $("documents").replaceChildren();
  let count=0;
  for (const d of docs) {
    const matches=passages.filter(p=>p.document_id===d.document_id &&
      simple([d.titre,d.document_id,d.fichier,p.id,p.section,p.text].join(" ")).includes(filter));
    if(!matches.length) continue;
    count+=matches.length;
    const card=details(d.titre,d.document_id+" · "+matches.length+" passage"+(matches.length===1?"":"s"));
    card.open=!!filter;
    card.append(el("blockquote",d.type+" · "+d.fichier+" · v"+d.version+" · "+d.date_publication));
    for (const p of matches){
      const quote=el("blockquote"), heading=el("h3"), body=el("p");
      quote.id="passage-"+p.id;
      quote.tabIndex=-1;
      highlight(heading,p.section,filter);
      highlight(body,p.text,filter);
      quote.append(heading,body,el("small",p.id+(p.line_start?" · ligne "+p.line_start:"")));
      card.append(quote);
    }
    $("documents").append(card);
  }
  $("count").textContent=count?count+" passage"+(count===1?"":"s")+" sur "+passages.length:"Aucun passage trouvé.";
}
$("filter").oninput=renderDocs;
function openText(p){
  $("reader").showModal();
  $("readerTitle").textContent=p.titre;
  $("readerText").replaceChildren(el("small",locationText(p)));
  for(const item of passages.filter(x=>x.document_id===p.document_id)){
    const section=el("div","",item.id===p.id?"selected":"");
    section.append(el("h3",item.section),el("p",item.text));
    $("readerText").append(section);
  }
  $("readerText").querySelector(".selected")?.scrollIntoView({block:"center"});
}
$("closeReader").onclick=()=>$("reader").close();
function reference(p,i){
  const card=details("["+i+"] "+p.titre+" · "+p.section,p.id);
  const quote=el("blockquote"), read=action("Lire dans le document",()=>openText(p));
  read.className="link";
  quote.append(el("p",p.text),el("small",locationText(p)),read);
  card.append(quote);
  return card;
}
function panel(label,answer,featured=false){
  const div=el("div","","box"+(featured?" featured":""));
  div.append(el("h2",label),el("p",answer));
  return div;
}
function sourcePanel(box,container,sources,segments,expand){
  if(!sources.length) return;
  const cards=sources.map((p,i)=>reference(p,i+1));
  if(segments?.length){
    const body=box.querySelector("p");
    body.replaceChildren();
    for(const segment of segments){
      body.append(segment.text+" ");
      for(const id of segment.ids){
        const i=sources.findIndex(p=>p.id===id);
        if(i<0)continue;
        const link=action(String(i+1),()=>{
          cards[i].open=true;
          cards[i].querySelector("summary").focus();
          cards[i].scrollIntoView({block:"nearest",behavior:"smooth"});
        });
        link.className="cite";
        link.title=sources[i].titre+" · "+sources[i].section;
        link.setAttribute("aria-label","Voir la source "+(i+1)+" · "+link.title);
        body.append(link);
      }
      body.append(" ");
    }
  }
  if(expand) cards[0].open=true;
  container.append(el("h2","Sources citées ("+sources.length+")"),...cards);
}
function reset(){
  $("assistant").classList.remove("compact");
  $("question").value="";
  $("examples").hidden=false;
  $("result").replaceChildren();
  $("status").textContent="";
  $("question").focus();
  window.scrollTo(0,0);
}
function recall(){
  const list=$("history");
  list.replaceChildren();
  if(!recent.size) return;
  const log=details("Questions récentes","Dans cet onglet uniquement");
  for(const [q,data] of [...recent].reverse()){
    const b=action(q,()=>{
      if($("question").disabled)return;
      $("question").value=q;
      $("assistant").classList.add("compact");
      $("status").textContent="";
      $("examples").hidden=true;
      showAnswer(q,data,true);
      window.scrollTo(0,0);
    });
    b.className="link";
    log.append(b);
  }
  log.append(action("Effacer l’historique",()=>{recent.clear();recall()}));
  list.append(log);
}
function showAnswer(q,data,cached=false){
  const out=$("result");
  const title=data.mode==="refus"?"Information manquante":data.mode==="extraits"?"Réponse par extraits":"Réponse de l’assistant";
  const box=panel(title,data.answer,true);
  const timing=data.timing;
  const stamp=cached?"Résultat mémorisé dans cet onglet":timing?"Recherche "+timing.search+" s · Traitement "+timing.generation+" s":"";
  box.prepend(el("small",q));
  if(stamp)box.append(el("small",stamp));
  out.replaceChildren(box);
  sourcePanel(box,out,data.sources,data.segments,true);
  if(data.mode==="refus")box.append(el("small","Précisez le service ou la démarche. Vous pouvez aussi consulter le corpus."));
  const more=details("Détail de la recherche",data.sent_to_model===false?"Aucun extrait transmis au modèle":"Passages examinés");
  for (const p of data.retrieved){
    const match=el("blockquote");
    match.append(el("h3",p.section+" · "+p.id+" · "+p.score.toFixed(3)));
    if(p.lexical!==undefined)match.append(el("small","Section "+p.cosine.toFixed(3)+" × 67 %   +   contexte "+p.context_score.toFixed(3)+" × 13 %   +   vocabulaire "+p.lexical.toFixed(3)+" × 20 %"));
    if(p.shared?.length)match.append(el("p","Termes communs après normalisation · "+p.shared.join(", ")));
    more.append(match);
  }
  more.append(el("blockquote","Ces scores indiquent une proximité avec la question. Seuls les extraits cités justifient la réponse."));
  out.append(more);
  const buttons=el("div","","actions"),control=el("div");
  const compare=action("Comparer avec Qwen3 seul",async()=>{
    if(data.baseline){control.hidden=!control.hidden;compare.textContent=control.hidden?"Afficher la comparaison":"Masquer la comparaison";return}
    compare.disabled=true;
    compare.textContent="Génération sans corpus…";
    try {
      const raw=await api("baseline",q);
      data.baseline=raw.answer;
      control.append(panel("Qwen3 seul · réponse non vérifiée",raw.answer));
      compare.textContent="Masquer la comparaison";
    } catch(err) {control.textContent=err.message;compare.textContent="Réessayer"}
    finally{compare.disabled=false}
  });
  if(data.baseline){
    control.append(panel("Qwen3 seul · réponse non vérifiée",data.baseline));
    compare.textContent="Masquer la comparaison";
  }
  const download=action("Exporter la réponse",()=>{
    const lines=[q,data.answer,...data.sources.map((p,i)=>"["+(i+1)+"] "+p.titre+" — "+p.section+"\n"+locationText(p)+"\n"+p.text)];
    const a=el("a");
    a.href=URL.createObjectURL(new Blob(["\uFEFF"+lines.join("\n\n")],{type:"text/plain;charset=utf-8"}));
    a.download="campus-x.txt";
    a.click();
    URL.revokeObjectURL(a.href);
  });
  buttons.append(compare,download,action("Nouvelle question",reset));
  out.append(buttons,control);
}
$("question").onkeydown=e=>{
  if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("ask").requestSubmit()}
};
$("ask").onsubmit=async e=>{
  e.preventDefault();
  const q=$("question").value.trim();
  if(q.length<3){$("status").textContent="Précisez votre question.";return}
  $("assistant").classList.add("compact");
  $("result").replaceChildren();
  $("examples").hidden=true;
  $("status").textContent="Recherche dans le corpus…";
  for(const x of $("ask").elements)x.disabled=true;
  window.scrollTo(0,0);
  const start=Date.now();
  let busy=true, polling=false;
  const timer=setInterval(async()=>{
    if(!version||polling)return;
    polling=true;
    try{
      const s=await api("status");
      if(busy && s.stage)$("status").textContent=s.stage+"… "+Math.floor((Date.now()-start)/1000)+" s";
    }catch{}finally{polling=false}
  },1800);
  try{
    if(version && (await api("status")).corpus!==version)await init();
    const cached=recent.has(q);
    const data=cached?recent.get(q):await api("ask",q);
    if(data.corpus && data.corpus!==version)await init();
    $("status").textContent="";
    showAnswer(q,data,cached);
    if(version){
      recent.delete(q);
      recent.set(q,data);
      if(recent.size>10)recent.delete(recent.keys().next().value);
      recall();
    }
    stats(true);
  }catch(err){$("status").textContent=err.message;$("examples").hidden=false}
  finally{busy=false;clearInterval(timer);for(const x of $("ask").elements)x.disabled=false}
};
function stats(ready){
  $("stats").replaceChildren(icon("stack",17),docs.length+" documents · "+passages.length+" passages"+(ready?"":" · À indexer"));
}
function comparison(data){
  const panelNode=$("comparison");
  panelNode.replaceChildren();
  $("metrics").replaceChildren();
  if(!data.results){panelNode.textContent="Lancez python -m app.evaluate pour produire la comparaison.";return}
  const m=data.metrics;
  for (const [label,count,total] of [[m.complete_sources===undefined?"Document dans les 3 premiers":"Tous les passages requis cités",m.complete_sources??m.top3,m.known],
    ["Document attendu cité",m.citations,m.known],["Refus hors sujet",m.refusals,m.unknown]]){
    const box=el("div","","metric");
    box.append(el("strong",count+" / "+total),label);
    $("metrics").append(box);
  }
  if(data.results.every(r=>r.checks)){
    const compare=el("div","","box markers");
    compare.append(el("h2","Éléments attendus dans les réponses"));
    for(const [key,label] of [["baseline","Qwen3 seul"],["rag","Avec RAG"]]){
      const values=data.results.flatMap(r=>r.checks[key]);
      const bar=el("progress"),line=el("div","","barline");
      bar.max=values.length;
      bar.value=values.filter(Boolean).length;
      bar.setAttribute("aria-label",label);
      line.append(el("span",label),bar,el("strong",bar.value+" / "+bar.max));
      compare.append(line);
    }
    compare.append(el("small","La grille recherche des expressions et des valeurs dans le texte. Une négation ou une paraphrase peut fausser ce comptage. Vérifiez les extraits."));
    panelNode.append(compare);
  }
  const pick=el("select"), content=el("div");
  pick.setAttribute("aria-label","Question de test");
  data.results.forEach((r,i)=>pick.add(new Option(r.question_id+" · "+r.question,i)));
  pick.onchange=()=>{
    const r=data.results[pick.value], row=el("div","","grid");
    const generated=panel("Avec RAG · "+r.mode,r.rag,true);
    const baseline=panel("Qwen3 seul",r.baseline);
    row.append(baseline,generated);
    if(r.checks){
      for(const [div,key] of [[generated,"rag"],[baseline,"baseline"]]){
        const marks=r.checks[key];
        div.append(el("small","Éléments repérés · "+marks.filter(Boolean).length+" / "+marks.length));
      }
    }
    content.replaceChildren(el("h2",r.question),row);
    sourcePanel(generated,content,r.citations.map(id=>passages.find(p=>p.id===id)).filter(Boolean),r.segments,false);
    const expected=details("Corrigé fourni",r.source_attendue||"Hors sujet");
    expected.append(el("blockquote",r.reponse_attendue));
    if(r.checks?.expected.length)expected.append(el("blockquote","Passages de référence pour la vérification · "+r.checks.expected.join(", ")));
    content.append(expected);
    content.append(action("Tester cette question dans l’assistant",()=>{
      if($("question").disabled)return;
      reset();
      $("question").value=r.question;
      location.hash="assistant";
      $("question").focus();
    }));
    if(["Q05","Q09"].includes(r.question_id)) content.append(el("p",r.question_id==="Q05"?
      "Le texte nomme le réseau « Université-X ». Le nom proposé dans la question n’est pas confirmé.":
      "Le texte exige une attestation de travail et parle de revenu mensuel. Le corrigé indique un contrat et la question évoque le revenu familial."));
  };
  pick.onchange();
  panelNode.append(pick,content);
}
async function init(){
  const data=await api("corpus");
  recent.clear();recall();
  version=data.corpus;
  docs=data.documents;
  passages=data.passages;
  stats(data.ready);
  renderDocs();
  if(!version)$("status").textContent="Une ancienne instance du serveur est active. Relancez lancer.bat pour bénéficier de la nouvelle version.";
  try{comparison(await api("comparison"))}catch(err){$("comparison").textContent=err.message}
}
init().catch(err=>{$("status").textContent=err.message});
