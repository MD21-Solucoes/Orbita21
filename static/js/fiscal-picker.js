(() => {
 const dialog=document.getElementById('fiscal-picker-dialog');
 if(!dialog)return;
 const search=dialog.querySelector('[data-fiscal-search]');
 const query=search.querySelector('[name=q]');
 const results=dialog.querySelector('[data-fiscal-results]');
 const status=dialog.querySelector('[data-fiscal-status]');
 const error=dialog.querySelector('[data-fiscal-error]');
 const previous=dialog.querySelector('[data-fiscal-previous]');
 const next=dialog.querySelector('[data-fiscal-next]');
 const pageLabel=dialog.querySelector('[data-fiscal-page]');
 const manage=dialog.querySelector('[data-fiscal-manage]');
 let opener=null,page=1,pages=1,controller=null,requestNumber=0;
 const load=async requestedPage=>{
  const number=++requestNumber;
  controller?.abort();controller=new AbortController();
  previous.disabled=true;next.disabled=true;error.hidden=true;
  results.replaceChildren();pageLabel.textContent='';status.textContent='Buscando códigos...';
  const url=new URL(opener.dataset.lookupUrl,location.origin);
  url.searchParams.set('q',query.value.trim());url.searchParams.set('page',requestedPage);
  try{
   const response=await fetch(url,{credentials:'same-origin',headers:{'Accept':'application/json'},signal:controller.signal});
   if(response.redirected||!response.headers.get('content-type')?.includes('application/json'))throw new Error('Sua sessão pode ter expirado. Atualize a página e tente novamente.');
   const data=await response.json();
   if(number!==requestNumber||!dialog.open)return;
   if(!response.ok)throw new Error(data.error||'Não foi possível consultar os códigos.');
   page=data.page;pages=data.pages;
   status.textContent=`${data.total} código(s) encontrado(s).`;
   data.results.forEach(item=>{
    const row=document.createElement('tr');
    const code=document.createElement('td');code.textContent=item.code;
    const description=document.createElement('td');description.textContent=item.description||'—';
    const action=document.createElement('td');
    const select=document.createElement('button');select.type='button';select.className='orders-button';
    const field=document.getElementById(opener.dataset.target);
    const multiple=opener.dataset.multiple==='true';
    const key=value=>value.replace(/[.\s/-]/g,'');
    const alreadyAdded=multiple&&item.selectable&&field.value.split(/[,;\n]+/).filter(value=>value.trim()).some(value=>key(value)===key(item.value));
    select.textContent=multiple?(alreadyAdded?'Adicionado':'Adicionar'):'Selecionar';
    select.disabled=!item.selectable||alreadyAdded;
    select.setAttribute('aria-label',`Selecionar ${item.code}`);
    if(item.reason)select.title=item.reason;
    select.addEventListener('click',()=>{
     const field=document.getElementById(opener.dataset.target);
     if(field.disabled||field.readOnly)return;
     if(multiple){
      const entries=field.value.split(/[,;\n]+/).map(value=>value.trim()).filter(Boolean);
      if(!entries.some(value=>key(value)===key(item.value)))entries.push(item.value);
      const normalized=entries.map(value=>{const digits=key(value);return /^\d{8}$/.test(digits)?`${digits.slice(0,4)}.${digits.slice(4,6)}.${digits.slice(6)}`:value;});
      const value=[...new Map(normalized.map(value=>[key(value)||value,value])).values()].join(', ');
      if(field.maxLength>0&&value.length>field.maxLength){error.textContent='O limite de códigos deste campo foi atingido. Remova algum código antes de adicionar outro.';error.hidden=false;return;}
      field.value=value;select.textContent='Adicionado';select.disabled=true;
      dialog.querySelector('[data-fiscal-selection-status]').textContent=`${item.value} adicionado à regra. Você pode selecionar outros códigos ou concluir a busca.`;
     }else{field.value=item.value;}
     field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));
     if(!multiple){dialog.close();field.focus();}
    });
    action.append(select);row.append(code,description,action);results.append(row);
   });
   if(!data.results.length){const row=document.createElement('tr');const cell=document.createElement('td');cell.colSpan=3;cell.className='empty-row';cell.textContent='Nenhum código encontrado. Cadastre os códigos em Parâmetros fiscais.';row.append(cell);results.append(row);}
   previous.disabled=page<=1;next.disabled=page>=pages;
   pageLabel.textContent=`Página ${page} de ${pages}`;
  }catch(failure){
   if(number!==requestNumber||failure.name==='AbortError')return;
   status.textContent='';error.textContent=failure.message||'Não foi possível consultar os códigos.';error.hidden=false;
  }
 };
 document.querySelectorAll('[data-fiscal-picker]').forEach(button=>button.addEventListener('click',()=>{
  const field=document.getElementById(button.dataset.target);
  if(!field||field.disabled||field.readOnly)return;
  opener=button;
  const selectionStatus=dialog.querySelector('[data-fiscal-selection-status]');
  selectionStatus.textContent=button.dataset.multiple==='true'?'Selecione os NCMs que devem fazer parte desta regra. Os códigos serão adicionados sem substituir os atuais.':'';
  selectionStatus.hidden=button.dataset.multiple!=='true';
  dialog.querySelector('[data-fiscal-close]').textContent=button.dataset.multiple==='true'?'Concluir ×':'Fechar ×';
  const kind=button.dataset.fiscalPicker.toUpperCase();
  dialog.querySelector('#fiscal-picker-title').textContent=`Buscar ${kind}`;
  manage.href=button.dataset.manageUrl;manage.textContent=`Abrir cadastro de ${kind} ↗`;
  query.value='';dialog.showModal();query.focus();load(1);
 }));
 search.addEventListener('submit',event=>{event.preventDefault();load(1);});
 previous.addEventListener('click',()=>load(page-1));next.addEventListener('click',()=>load(page+1));
 dialog.querySelector('[data-fiscal-close]').addEventListener('click',()=>dialog.close());
 dialog.addEventListener('close',()=>{++requestNumber;controller?.abort();opener?.focus();});
})();
