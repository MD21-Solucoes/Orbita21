(() => {
 const dialog=document.getElementById('fiscal-picker-dialog');
 if(!dialog)return;
 const get=name=>dialog.querySelector(`[data-fiscal-${name}]`);
 const search=get('search'),query=search.querySelector('[name=q]'),results=get('results'),status=get('status'),error=get('error');
 const previous=get('previous'),next=get('next'),pageLabel=get('page'),manage=get('manage'),apply=get('apply'),selectPage=get('select-page');
 let opener=null,field=null,multiple=false,page=1,pages=1,controller=null,requestNumber=0,selected=new Map(),visible=[];
 const isOptions=()=>field?.tagName==='SELECT'&&field.multiple;
 const key=value=>opener?.dataset.fiscalPicker==='ncm'?String(value).replace(/[.\s/-]/g,''):String(value);
 const readSelection=()=>isOptions()?[...field.selectedOptions].map(option=>[option.value,{value:option.value,label:option.textContent}]):field.value.split(/[,;\n]+/).map(value=>value.trim()).filter(Boolean).map(value=>[key(value),{value,label:value}]);
 const updateSummary=target=>{
  const summary=document.querySelector(`[data-fiscal-summary="${target.id}"]`);
  if(!summary)return;
  const options=[...target.selectedOptions];
  summary.textContent=options.length?`${options.length} selecionado(s): ${options.slice(0,3).map(option=>option.textContent).join(', ')}${options.length>3?'…':''}`:'Nenhum item selecionado';
 };
 document.querySelectorAll('select.tax-target-select').forEach(updateSummary);
 const refreshChecks=()=>{
  const checkboxes=[...results.querySelectorAll('[data-fiscal-choice]')];
  checkboxes.forEach(checkbox=>checkbox.checked=selected.has(checkbox.dataset.selectionKey));
  const available=checkboxes.filter(checkbox=>!checkbox.disabled),count=available.filter(checkbox=>checkbox.checked).length;
  selectPage.checked=available.length>0&&count===available.length;selectPage.indeterminate=count>0&&count<available.length;selectPage.disabled=!available.length;
  get('selection-status').textContent=`${selected.size} item(ns) marcado(s). As marcações são mantidas ao buscar e trocar de página. Clique em Aplicar seleção para confirmar.`;
  const chips=get('selected-list');chips.replaceChildren();
  [...selected.entries()].slice(0,30).forEach(([id,item])=>{
   const button=document.createElement('button');button.type='button';button.className='fiscal-selection-chip';button.textContent=item.label+' ×';button.setAttribute('aria-label','Desmarcar '+item.label);
   button.addEventListener('click',()=>{selected.delete(id);refreshChecks();});chips.append(button);
  });
  if(selected.size>30){const text=document.createElement('span');text.textContent=`e mais ${selected.size-30} marcado(s)`;chips.append(text);}
 };
 const writeSelection=()=>{
  if(field.disabled||field.readOnly)return;
  if(isOptions()){
   [...field.options].forEach(option=>option.selected=selected.has(option.value));
   const existing=new Set([...field.options].map(option=>option.value));
   selected.forEach(item=>{if(!existing.has(item.value))field.add(new Option(item.label,item.value,true,true));});
   updateSummary(field);
  }else{
   const value=[...selected.values()].map(item=>{const digits=key(item.value);return /^\d{8}$/.test(digits)?`${digits.slice(0,4)}.${digits.slice(4,6)}.${digits.slice(6)}`:item.value;}).join(', ');
   if(field.maxLength>0&&value.length>field.maxLength){error.textContent='A seleção ultrapassou o limite deste campo. Desmarque alguns itens para continuar.';error.hidden=false;return;}
   field.value=value;
  }
  field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));dialog.close();
 };
 const load=async requestedPage=>{
  const number=++requestNumber;controller?.abort();controller=new AbortController();
  previous.disabled=true;next.disabled=true;selectPage.disabled=true;error.hidden=true;results.replaceChildren();pageLabel.textContent='';status.textContent='Buscando...';visible=[];
  const url=new URL(opener.dataset.lookupUrl,location.origin);url.searchParams.set('q',query.value.trim());url.searchParams.set('page',requestedPage);
  try{
   const response=await fetch(url,{credentials:'same-origin',headers:{Accept:'application/json'},signal:controller.signal});
   if(response.redirected||!response.headers.get('content-type')?.includes('application/json'))throw new Error('Sua sessão pode ter expirado. Atualize a página e tente novamente.');
   const data=await response.json();if(number!==requestNumber||!dialog.open)return;
   if(!response.ok)throw new Error(data.error||'Não foi possível realizar a busca.');
   page=data.page;pages=data.pages;visible=data.results;status.textContent=`${data.total} item(ns) encontrado(s).`;
   visible.forEach(item=>{
    const row=document.createElement('tr'),code=document.createElement('td'),description=document.createElement('td');code.textContent=item.code;description.textContent=item.description||'—';
    if(multiple){
     const cell=document.createElement('td'),checkbox=document.createElement('input');cell.className='fiscal-check-column';checkbox.type='checkbox';checkbox.dataset.fiscalChoice='';checkbox.dataset.selectionKey=key(item.value);checkbox.checked=selected.has(key(item.value));checkbox.disabled=!item.selectable;checkbox.setAttribute('aria-label','Marcar '+item.code);
     if(item.reason)checkbox.title=item.reason;
     checkbox.addEventListener('change',()=>{const id=key(item.value);if(checkbox.checked)selected.set(id,{value:item.value,label:opener.dataset.fiscalPicker==='products'?item.description:item.code});else selected.delete(id);refreshChecks();});cell.append(checkbox);row.append(cell,code,description);
    }else{
     const cell=document.createElement('td'),button=document.createElement('button');button.type='button';button.className='orders-button';button.textContent='Selecionar';button.disabled=!item.selectable;button.setAttribute('aria-label','Selecionar '+item.code);if(item.reason)button.title=item.reason;
     button.addEventListener('click',()=>{if(field.disabled||field.readOnly)return;field.value=item.value;field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));dialog.close();});cell.append(button);row.append(code,description,cell);
    }
    results.append(row);
   });
   if(!visible.length){const row=document.createElement('tr'),cell=document.createElement('td');cell.colSpan=3;cell.textContent='Nenhum item encontrado.';row.append(cell);results.append(row);}
   previous.disabled=page<=1;next.disabled=page>=pages;pageLabel.textContent=`Página ${page} de ${pages}`;
   if(multiple)refreshChecks();
  }catch(failure){if(number!==requestNumber||failure.name==='AbortError')return;status.textContent='';error.textContent=failure.message||'Não foi possível realizar a busca.';error.hidden=false;}
 };
 document.querySelectorAll('[data-fiscal-picker]').forEach(button=>button.addEventListener('click',()=>{
  field=document.getElementById(button.dataset.target);if(!field||field.disabled||field.readOnly)return;
  opener=button;multiple=button.dataset.multiple==='true';selected=new Map(multiple?readSelection():[]);
  const kind=button.dataset.fiscalPicker,label={products:'produtos',families:'famílias de produtos',ncm:'NCM',cest:'CEST'}[kind]||kind.toUpperCase();
  document.getElementById('fiscal-picker-title').textContent=`Buscar ${label}`;
  manage.href=button.dataset.manageUrl;manage.querySelector('[data-fiscal-manage-label]').textContent=kind==='products'||kind==='families'?'Abrir cadastro de produtos':`Abrir cadastro de ${label}`;
  get('code-heading').textContent=kind==='families'?'Família':'Código';get('check-column').hidden=!multiple;get('action-column').hidden=multiple;get('selection-panel').hidden=!multiple;apply.hidden=!multiple;get('close').textContent=multiple?'Cancelar ×':'Fechar ×';
  query.value='';dialog.showModal();query.focus();if(multiple)refreshChecks();load(1);
 }));
 selectPage.addEventListener('change',()=>{const checked=selectPage.checked;visible.filter(item=>item.selectable).forEach(item=>{const id=key(item.value);if(checked)selected.set(id,{value:item.value,label:opener.dataset.fiscalPicker==='products'?item.description:item.code});else selected.delete(id);});refreshChecks();});
 apply.addEventListener('click',writeSelection);search.addEventListener('submit',event=>{event.preventDefault();load(1);});previous.addEventListener('click',()=>load(page-1));next.addEventListener('click',()=>load(page+1));get('close').addEventListener('click',()=>dialog.close());dialog.addEventListener('close',()=>{++requestNumber;controller?.abort();opener?.focus();});
})();
