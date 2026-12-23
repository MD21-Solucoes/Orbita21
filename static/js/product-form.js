(() => {
  const uppercaseFields = document.querySelectorAll('[data-product-uppercase]');
  const uppercase = (field) => {
    const start = field.selectionStart;
    const end = field.selectionEnd;
    field.value = field.value.toLocaleUpperCase('pt-BR');
    if (start !== null && document.activeElement === field) field.setSelectionRange(start, end);
  };
  uppercaseFields.forEach((field) => {
    uppercase(field);
    field.addEventListener('input', () => uppercase(field));
  });
  document.getElementById('product-form').addEventListener('submit', () => uppercaseFields.forEach(uppercase));
  const tabs = [...document.querySelectorAll('[data-product-tab]')];
  const activate = (tab) => tabs.forEach((item) => {
    const active = item === tab;
    item.classList.toggle('is-active', active);
    item.setAttribute('aria-selected', String(active));
    item.tabIndex = active ? 0 : -1;
    document.getElementById(item.dataset.productTab).hidden = !active;
  });
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => activate(tab));
    tab.addEventListener('keydown', (event) => {
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === 'Home' ? tabs[0] : event.key === 'End' ? tabs.at(-1) : tabs[(index + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
      activate(next); next.focus();
    });
  });
  const reveal = (field) => {
    const panel = field.closest('[role="tabpanel"]');
    const tab = tabs.find((item) => item.dataset.productTab === panel?.id);
    if (tab) activate(tab);
  };
  document.getElementById('product-form').addEventListener('invalid', (event) => reveal(event.target), true);
  const error = document.querySelector('.errorlist');
  if (error) reveal(error);
  let previewUrl;
  const imageInput = document.getElementById('id_image');
  document.getElementById('product-edit-photo').addEventListener('click', () => imageInput.click());
  document.getElementById('product-delete-photo').addEventListener('click', () => {
    imageInput.value = '';
    const clear = document.getElementById('image-clear_id');
    if (clear) clear.checked = true;
    if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = undefined; }
    const preview = document.getElementById('product-image-preview');
    preview.hidden = true;
    preview.removeAttribute('src');
    document.getElementById('product-image-placeholder').hidden = false;
  });
  document.getElementById('id_image').addEventListener('change', (event) => {
    const file = event.target.files[0];
    if (!file) return;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    const preview = document.getElementById('product-image-preview');
    preview.src = previewUrl; preview.hidden = false;
    document.getElementById('product-image-placeholder').hidden = true;
    const clear = document.getElementById('image-clear_id');
    if (clear) clear.checked = false;
  });
})();

(() => {
 const dialog=document.getElementById('product-fiscal-dialog');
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
    const select=document.createElement('button');select.type='button';select.className='secondary-action';select.textContent='Selecionar';
    select.disabled=!item.selectable;
    select.setAttribute('aria-label',`Selecionar ${item.code}`);
    if(item.reason)select.title=item.reason;
    select.addEventListener('click',()=>{
     const field=document.getElementById(opener.dataset.target);
     field.value=item.value;field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));dialog.close();field.focus();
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
  opener=button;
  const kind=button.dataset.fiscalPicker.toUpperCase();
  dialog.querySelector('#product-fiscal-title').textContent=`Buscar ${kind}`;
  manage.href=button.dataset.manageUrl;manage.textContent=`Abrir cadastro de ${kind} ↗`;
  query.value='';dialog.showModal();query.focus();load(1);
 }));
 search.addEventListener('submit',event=>{event.preventDefault();load(1);});
 previous.addEventListener('click',()=>load(page-1));next.addEventListener('click',()=>load(page+1));
 dialog.querySelector('[data-fiscal-close]').addEventListener('click',()=>dialog.close());
 dialog.addEventListener('close',()=>{++requestNumber;controller?.abort();opener?.focus();});
})();
