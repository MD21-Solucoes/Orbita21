(() => {
 const setup=document.getElementById('tax-setup-form');
 if(setup){
  const update=()=>{const scope=setup.elements.namedItem('application_scope').value;const keep={product:['products'],family:['families'],ncm:['ncms'],combined:['products','families','ncms']}[scope]||[];['products','families','ncms'].forEach(name=>{const wrapper=setup.querySelector(`[data-tax-field="${name}"]`);wrapper.hidden=!keep.includes(name)&&!wrapper.querySelector('.errorlist');setup.elements.namedItem(name).disabled=!keep.includes(name);});};
  setup.addEventListener('change',update);update();
 }
 const component=document.getElementById('tax-component-form');
 if(!component)return;
 const field=name=>component.elements.namedItem(name);
 const stateScope=field('state_scope'),statePanel=component.querySelector('[data-state-field="destination_states"]');
 if(stateScope&&statePanel){
  const boxes=[...statePanel.querySelectorAll('[name="destination_states"]')];
  const updateStates=()=>{
   const selected=stateScope.value==='selected';
   statePanel.hidden=!selected&&!statePanel.querySelector('.errorlist');
   boxes.forEach(box=>box.disabled=!selected);
   statePanel.querySelector('[data-states-count]').textContent=`${boxes.filter(box=>box.checked).length} de ${boxes.length} UFs marcadas`;
  };
  component.querySelector('[data-state-field="state_scope"]').addEventListener('change',updateStates);
  statePanel.addEventListener('change',updateStates);
  statePanel.querySelector('[data-states-all]').addEventListener('click',()=>{boxes.forEach(box=>box.checked=true);updateStates();statePanel.dispatchEvent(new Event('change',{bubbles:true}));});
  statePanel.querySelector('[data-states-clear]').addEventListener('click',()=>{boxes.forEach(box=>box.checked=false);updateStates();statePanel.dispatchEvent(new Event('change',{bubbles:true}));});
  updateStates();
 }
 const update=()=>{
  if(!field('calculation_mode'))return;
  const advanced=field('calculation_mode').value==='advanced',unit=field('calculation_type').value==='unit';
  const hide=(name,value)=>{const wrapper=component.querySelector(`[data-tax-field="${name}"]`);if(wrapper)wrapper.hidden=value&&!wrapper.querySelector('.errorlist');};
  ['calculation_type','include_freight','include_insurance','include_other','subtract_discount'].forEach(name=>hide(name,advanced));
  ['base_formula','amount_formula'].forEach(name=>hide(name,!advanced));hide('unit_amount',!advanced&&!unit);['rate','reduction'].forEach(name=>hide(name,!advanced&&unit));
  if(['difal','ibpt'].includes(component.dataset.componentKind))hide('rate',!advanced);
 };
 component.addEventListener('change',update);update();
 const products=JSON.parse(document.getElementById('tax-simulation-products').textContent)||{};
 const product=field('sim-product'),family=field('sim-product_family'),ncm=field('sim-ncm');
 const sync=()=>{const item=products[product.value];if(item){family.value=item.family;ncm.value=item.ncm.replace(/\D/g,'');}family.disabled=Boolean(item);ncm.readOnly=Boolean(item);const picker=component.querySelector(`[data-target="${ncm.id}"]`);if(picker)picker.disabled=Boolean(item);};
 product.addEventListener('change',sync);sync();
 const result=component.querySelector('.tax-result');
 if(result){let changed=false;component.addEventListener('change',()=>{if(changed)return;changed=true;const message=document.createElement('p');message.className='tax-info';message.textContent='Os parâmetros foram alterados após a simulação. Simule novamente para atualizar o resultado.';result.prepend(message);});}
})();
