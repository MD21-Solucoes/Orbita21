(() => {
  document.querySelectorAll('form[data-tax-confirm]').forEach(form => form.addEventListener('submit', event => {
    if (!window.confirm(form.dataset.taxConfirm)) event.preventDefault();
  }));
  const form = document.getElementById('tax-rule-form');
  if (!form) return;
  const tabs = [...form.querySelectorAll('[data-tax-tab]')];
  const activate = name => tabs.forEach(tab => {
    const active = tab.dataset.taxTab === name;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    document.getElementById('tax-panel-' + tab.dataset.taxTab).hidden = !active;
  });
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => activate(tab.dataset.taxTab));
    tab.addEventListener('keydown', event => {
      let next;
      if (event.key === 'ArrowRight') next = (index+1)%tabs.length;
      if (event.key === 'ArrowLeft') next = (index+tabs.length-1)%tabs.length;
      if (event.key === 'Home') next = 0;
      if (event.key === 'End') next = tabs.length-1;
      if (next !== undefined) { event.preventDefault(); activate(tabs[next].dataset.taxTab); tabs[next].focus(); }
    });
  });
  activate(form.dataset.activeTab || 'general');
  const field = name => form.elements.namedItem(name);
  const update = () => {
    const advanced = field('calculation_mode').value === 'advanced';
    const unit = field('calculation_type').value === 'unit';
    const hide = (name, condition) => { const wrapper = form.querySelector(`[data-tax-field="${name}"]`); wrapper.hidden = condition && !wrapper.querySelector('.errorlist'); };
    const scope = field('application_scope').value;
    const targets = {product:['product'],family:['product_family'],ncm:['ncms'],combined:['product','product_family','ncms']}[scope] || [];
    ['product','product_family','ncms'].forEach(name => {
      const visible = targets.includes(name);
      hide(name, !visible);
      field(name).disabled = !visible;
    });
    const guided = ['calculation_type','include_freight','include_insurance','include_other','subtract_discount'];
    guided.forEach(name => hide(name, advanced));
    ['base_formula','amount_formula'].forEach(name => hide(name, !advanced));
    ['rate','reduction'].forEach(name => hide(name, !advanced && unit));
    hide('unit_amount', !advanced && !unit);
    let base = 'VALOR_PRODUTOS';
    [['include_freight','FRETE'],['include_insurance','SEGURO'],['include_other','OUTRAS_DESPESAS']].forEach(([flag,name]) => { if (field(flag).checked) base += ' + '+name; });
    if (field('subtract_discount').checked) base += ' - DESCONTO';
    document.getElementById('tax-base-preview').textContent = advanced ? field('base_formula').value || 'Informe a fórmula da base.' : base;
    document.getElementById('tax-amount-preview').textContent = advanced ? field('amount_formula').value || 'Informe a fórmula do imposto.' : unit ? 'QUANTIDADE * VALOR_UNIDADE' : 'BASE_REDUZIDA * ALIQUOTA / 100';
  };
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  form.querySelectorAll('[data-tax-template]').forEach(button => button.addEventListener('click', () => {
    if (!window.confirm('Aplicar este modelo de cálculo? O modo e os componentes da base serão ajustados. As alíquotas informadas serão mantidas.')) return;
    field('calculation_mode').value = 'guided';
    field('calculation_type').value = button.dataset.taxTemplate;
    ['include_freight','include_insurance','include_other','subtract_discount'].forEach(name => field(name).checked = true);
    update();
  }));
  update();
  const productsElement = document.getElementById('tax-simulation-products');
  const products = productsElement ? (JSON.parse(productsElement.textContent) || {}) : {};
  const simulationProduct = field('sim-product');
  const simulationFamily = field('sim-product_family');
  const simulationNcm = field('sim-ncm');
  const syncProduct = () => {
    const product = products[simulationProduct.value];
    if (product) {
      simulationFamily.value = product.family;
      simulationNcm.value = product.ncm.replace(/\D/g, '');
    }
    simulationFamily.disabled = Boolean(product);
    simulationNcm.readOnly = Boolean(product);
    const picker=form.querySelector(`[data-fiscal-picker][data-target="${simulationNcm.id}"]`);
    if(picker)picker.disabled=Boolean(product);
  };
  simulationProduct.addEventListener('change', syncProduct);
  syncProduct();
  const stale = form.querySelector('.tax-result');
  if (stale) {
    let changed = false;
    const mark = () => { if (!changed) { changed = true; const note = document.createElement('p'); note.className = 'tax-info'; note.textContent = 'O formulário foi alterado após esta simulação. Simule novamente para atualizar o resultado.'; stale.prepend(note); } };
    form.addEventListener('input', mark); form.addEventListener('change', mark);
    form.querySelectorAll('[data-tax-template]').forEach(button => button.addEventListener('click', mark));
  }
})();
