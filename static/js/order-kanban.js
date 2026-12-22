"use strict";
(() => {
 const board=document.querySelector('[data-order-kanban]');
 if(!board)return;
 const error=document.getElementById('order-kanban-error');
 let dragged=null,busy=false;
 board.querySelectorAll('[data-order-card]').forEach(card=>{
  const interactive=target=>target.closest('a,button,input,select,label');
  card.addEventListener('dblclick',event=>{if(!interactive(event.target))window.location.assign(card.dataset.editUrl);});
  card.addEventListener('keydown',event=>{if(event.key==='Enter'&&event.target===card){event.preventDefault();window.location.assign(card.dataset.editUrl);}});
  card.addEventListener('dragstart',event=>{
   if(busy||interactive(event.target)){event.preventDefault();return;}
   dragged=card;event.dataTransfer.effectAllowed='move';event.dataTransfer.setData('text/plain',card.dataset.editUrl);card.classList.add('is-dragging');
  });
  card.addEventListener('dragend',()=>{dragged=null;card.classList.remove('is-dragging');board.querySelectorAll('.is-drop-target').forEach(lane=>lane.classList.remove('is-drop-target'));});
 });
 board.querySelectorAll('[data-column]').forEach(lane=>{
  lane.addEventListener('dragover',event=>{if(dragged&&!busy){event.preventDefault();event.dataTransfer.dropEffect='move';lane.classList.add('is-drop-target');}});
  lane.addEventListener('dragleave',event=>{if(!lane.contains(event.relatedTarget))lane.classList.remove('is-drop-target');});
  lane.addEventListener('drop',async event=>{
   event.preventDefault();lane.classList.remove('is-drop-target');
   if(!dragged||busy)return;
   const form=dragged.querySelector('form');if(!form)return;
   const body=new FormData(form);body.set('column',lane.dataset.column);
   if(body.get('expected_column')===body.get('column'))return;
   busy=true;board.setAttribute('aria-busy','true');error.hidden=true;
   try{
    const response=await fetch(form.action,{method:'POST',body,credentials:'same-origin',headers:{'X-Requested-With':'XMLHttpRequest'}});
    const result=await response.json();
    if(!response.ok)throw new Error(result.error||'Não foi possível mover o pedido.');
    window.location.reload();
   }catch(failure){error.textContent=failure instanceof SyntaxError?'Sua sessão pode ter expirado. Atualize a página e tente novamente.':failure.message;error.hidden=false;error.scrollIntoView({block:'nearest'});busy=false;board.removeAttribute('aria-busy');}
  });
 });
})();
