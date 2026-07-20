const KEY="appmanu-kanban-v1";let targetColumn=null;
const demo=()=>({columns:[
{id:crypto.randomUUID(),name:"A Fazer",cards:[{id:crypto.randomUUID(),title:"Revisar portão",description:"Verificar ruído e sensores",priority:"Alta"}]},
{id:crypto.randomUUID(),name:"Em Progresso",cards:[{id:crypto.randomUUID(),title:"Limpeza caixa d'água",description:"Acompanhar fornecedor",priority:"Média"}]},
{id:crypto.randomUUID(),name:"Concluído",cards:[]}]});
let data=JSON.parse(localStorage.getItem(KEY)||"null")||demo();
const save=()=>localStorage.setItem(KEY,JSON.stringify(data));
function render(){const board=document.querySelector("#board");board.innerHTML="";
data.columns.forEach(col=>{const el=document.createElement("section");el.className="column";el.dataset.id=col.id;
el.innerHTML=`<div class="column-head"><h2>${col.name}</h2><div class="actions"><button class="add">+</button><button class="del">×</button></div></div><div class="drop"></div>`;
const drop=el.querySelector(".drop");col.cards.forEach(card=>{const c=document.createElement("article");c.className=`card ${card.priority}`;c.draggable=true;c.dataset.id=card.id;
c.innerHTML=`<strong>${card.title}</strong><p>${card.description}</p><small>${card.priority}</small>`;c.ondragstart=e=>e.dataTransfer.setData("text/plain",card.id);drop.appendChild(c)});
drop.ondragover=e=>e.preventDefault();drop.ondrop=e=>{e.preventDefault();moveCard(e.dataTransfer.getData("text/plain"),col.id)};
el.querySelector(".add").onclick=()=>{targetColumn=col.id;document.querySelector("#cardDialog").showModal()};
el.querySelector(".del").onclick=()=>{if(confirm("Excluir coluna e cartões?")){data.columns=data.columns.filter(x=>x.id!==col.id);save();render()}};
board.appendChild(el)});save()}
function moveCard(cardId,toId){let card;data.columns.forEach(c=>{const i=c.cards.findIndex(x=>x.id===cardId);if(i>=0)card=c.cards.splice(i,1)[0]});data.columns.find(c=>c.id===toId).cards.push(card);render()}
document.querySelector("#saveCard").onclick=e=>{e.preventDefault();const title=document.querySelector("#cardTitle").value.trim();if(!title)return;
data.columns.find(c=>c.id===targetColumn).cards.push({id:crypto.randomUUID(),title,description:document.querySelector("#cardDescription").value,priority:document.querySelector("#cardPriority").value});
document.querySelector("#cardDialog").close();document.querySelector("#cardTitle").value="";document.querySelector("#cardDescription").value="";render()};
document.querySelector("#addColumn").onclick=()=>{const name=prompt("Nome da coluna");if(name){data.columns.push({id:crypto.randomUUID(),name,cards:[]});render()}};
document.querySelector("#reset").onclick=()=>{if(confirm("Restaurar dados de exemplo?")){data=demo();render()}};render();
