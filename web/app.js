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
let docs=[], passages=[];
const simple=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
function renderDocs(){
  const filter=simple($("filter").value);
  $("documents").replaceChildren();
  for (const d of docs) {
    const matches=passages.filter(p=>p.document_id===d.document_id &&
      simple([d.titre,d.document_id,d.fichier,p.section,p.text].join(" ")).includes(filter));
    if(!matches.length) continue;
    const card=details(d.titre,d.document_id+" · v"+d.version+" · "+d.date_publication);
    card.open=!!filter;
    card.append(el("blockquote",d.type+" · "+d.fichier));
    for (const p of matches){
      const quote=el("blockquote");
      quote.append(el("h3",p.section),el("p",p.text),el("small",p.id));
      card.append(quote);
    }
    $("documents").append(card);
  }
  if(!$("documents").children.length) $("documents").append(el("p","Aucun passage trouvé."));
}
$("filter").oninput=renderDocs;
function reference(p,open=false){
  const card=details(p.titre+" · "+p.section,p.id);
  const quote=el("blockquote");
  quote.append(el("p",p.text),el("small",p.fichier+" · v"+p.version+" · "+p.date_publication));
  card.append(quote);
  card.open=open;
  return card;
}
function panel(label,answer,featured=false){
  const div=el("div","","box"+(featured?" featured":""));
  div.append(el("h2",label),el("p",answer));
  return div;
}
function showAnswer(q,data){
  const out=$("result");
  const title=data.mode==="refus"?"Information manquante":data.mode==="extraits"?"Réponse par extraits":"Réponse de l’assistant";
  out.replaceChildren(panel(title,data.answer,true));
  if(data.sources.length){
    out.append(el("h2","Sources citées ("+data.sources.length+")"));
    data.sources.forEach(p=>out.append(reference(p,true)));
  }
  const more=details("Détail de la recherche","Scores de classement");
  for (const p of data.retrieved)
    more.append(el("blockquote",p.id+" · "+p.section+" — "+p.score.toFixed(3)));
  more.append(el("blockquote","Ces scores indiquent une proximité avec la question. Seuls les extraits cités justifient la réponse."));
  out.append(more);
  const compare=action("Comparer avec Qwen3 seul",async()=>{
    compare.disabled=true;
    compare.textContent="Génération sans corpus…";
    try {
      const raw=await api("baseline",q);
      compare.replaceWith(panel("Qwen3 seul · réponse non vérifiée",raw.answer));
    } catch(err) {compare.textContent=err.message+" Réessayer";compare.disabled=false}
  });
  out.append(compare,action("Nouvelle question",()=>{
    $("assistant").classList.remove("compact");
    $("question").value="";
    $("examples").hidden=false;
    out.replaceChildren();
    $("question").focus();
    window.scrollTo(0,0);
  }));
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
  $("status").textContent="Recherche dans le corpus et vérification des sources… Le chargement local peut prendre un moment.";
  for(const x of $("ask").elements)x.disabled=true;
  window.scrollTo(0,0);
  try{
    const data=await api("ask",q);
    $("status").textContent="";
    showAnswer(q,data);
    stats(true);
  }catch(err){$("status").textContent=err.message;$("examples").hidden=false}
  finally{for(const x of $("ask").elements)x.disabled=false}
};
function stats(ready){
  $("stats").replaceChildren(icon("stack",17),docs.length+" documents · "+passages.length+" passages"+(ready?"":" · À indexer"));
}
function comparison(data){
  const panelNode=$("comparison");
  if(!data.results){panelNode.textContent="Lancez python -m app.evaluate pour produire la comparaison.";return}
  const m=data.metrics;
  for (const [label,count,total] of [["Document attendu dans les 3 premiers",m.top3,m.known],
    ["Document attendu cité",m.citations,m.known],["Refus hors sujet",m.refusals,m.unknown]]){
    const box=el("div","","metric");
    box.append(el("strong",count+" / "+total),label);
    $("metrics").append(box);
  }
  panelNode.append(el("p","Ces mesures évaluent les sources et les refus. La justesse du texte reste à vérifier par lecture."));
  const pick=el("select"), content=el("div");
  pick.setAttribute("aria-label","Question de test");
  data.results.forEach((r,i)=>pick.add(new Option(r.question_id+" · "+r.question,i)));
  pick.onchange=()=>{
    const r=data.results[pick.value], row=el("div","","grid");
    row.append(panel("Qwen3 seul",r.baseline),panel("Avec RAG · "+r.mode,r.rag,true));
    content.replaceChildren(el("h2",r.question),row);
    for (const id of r.citations) {
      const p=passages.find(p=>p.id===id);
      if(p) content.append(reference(p));
    }
    const expected=details("Corrigé fourni",r.source_attendue||"Hors sujet");
    expected.append(el("blockquote",r.reponse_attendue));
    content.append(expected);
    if(["Q05","Q09"].includes(r.question_id)) content.append(el("p",r.question_id==="Q05"?
      "Le texte nomme le réseau « Université-X ». Le nom proposé dans la question n’est pas confirmé.":
      "Le texte exige une attestation de travail et parle de revenu mensuel. Le corrigé indique un contrat et la question évoque le revenu familial."));
  };
  pick.onchange();
  panelNode.append(pick,content);
}
async function init(){
  const data=await api("corpus");
  docs=data.documents;
  passages=data.passages;
  stats(data.ready);
  renderDocs();
  comparison(await api("comparison"));
}
init().catch(err=>{$("status").textContent=err.message});
