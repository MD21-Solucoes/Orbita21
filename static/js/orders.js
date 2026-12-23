document.querySelectorAll('[data-order-url]').forEach(row => {
  row.addEventListener('dblclick', event => { if (!event.target.closest('a,button,input,select')) location.assign(row.dataset.orderUrl); });
  row.addEventListener('keydown', event => { if (event.key === 'Enter' && event.target === row) location.assign(row.dataset.orderUrl); });
});
const orderForm = document.querySelector('[data-order-form]');
if (orderForm) {
  const tabs = [...document.querySelectorAll('[data-order-tab]')];
  const activate = tab => { tabs.forEach(item => { const selected = item === tab; item.setAttribute('aria-selected', String(selected)); item.tabIndex = selected ? 0 : -1; document.getElementById('panel-' + item.dataset.orderTab).hidden = !selected; }); };
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => activate(tab));
    tab.addEventListener('keydown', event => { let next; if (event.key === 'ArrowRight') next = tabs[(index + 1) % tabs.length]; if (event.key === 'ArrowLeft') next = tabs[(index + tabs.length - 1) % tabs.length]; if (event.key === 'Home') next = tabs[0]; if (event.key === 'End') next = tabs[tabs.length - 1]; if (next) { event.preventDefault(); activate(next); next.focus(); } });
  });
  const money = value => new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(value);
  const number = input => Number((input?.value || '0').replace(',', '.')) || 0;
  const recalculate = () => {
    const totals = {};
    ['product', 'service'].forEach(kind => {
      let total = 0, count = 0;
      document.querySelectorAll(`[data-items="${kind}"] [data-item-row]`).forEach(row => {
        const removed = row.querySelector('[name$="-DELETE"]').checked;
        row.hidden = removed;
        row.querySelectorAll('input:not([type=hidden]):not([name$="-DELETE"])').forEach(input => { input.disabled = removed; });
        if (removed) return;
        count++;
        const value = Math.round((number(row.querySelector('[name$="-quantity"]')) * number(row.querySelector('[name$="-unit_price"]')) + Number.EPSILON) * 100) / 100;
        row.querySelector('[data-line-total]').textContent = money(value);
        total += value;
      });
      totals[kind] = total;
      document.querySelector(`[data-item-panel="${kind}"] [data-empty-items]`).hidden = count > 0;
    });
    document.querySelector('[data-products-total]').textContent = money(totals.product);
    document.querySelector('[data-services-total]').textContent = money(totals.service);
    document.querySelector('[data-grand-total]').textContent = money(totals.product + totals.service + number(document.getElementById('id_freight_amount')) - number(document.getElementById('id_discount')));
  };
  document.querySelectorAll('[data-add-item]').forEach(button => button.addEventListener('click', () => {
    const kind = button.dataset.addItem;
    const totalInput = document.getElementById(`id_${kind}-TOTAL_FORMS`);
    const index = Number(totalInput.value);
    if (index >= 200) { alert('O limite é de 200 itens por tipo.'); return; }
    const html = document.querySelector(`[data-item-template="${kind}"]`).innerHTML.replaceAll('__prefix__', String(index));
    const tbody = document.querySelector(`[data-items="${kind}"]`);
    tbody.insertAdjacentHTML('beforeend', html);
    totalInput.value = index + 1;
    recalculate();
    tbody.lastElementChild.querySelector('[name$="-description"]').focus();
  }));
  orderForm.addEventListener('click', event => { const button = event.target.closest('[data-remove-item]'); if (button) { const row = button.closest('[data-item-row]'); row.querySelector('[name$="-DELETE"]').checked = true; row.querySelectorAll('input').forEach(input => { input.required = false; }); recalculate(); } });
  orderForm.addEventListener('input', recalculate);
  orderForm.addEventListener('invalid', event => { const panel = event.target.closest('[role=tabpanel]'); if (panel?.hidden) { const tab = tabs.find(tab => tab.getAttribute('aria-controls') === panel.id); if (tab) activate(tab); } }, true);
  recalculate();
  const invalidPanel = orderForm.querySelector('[role=tabpanel] .errorlist')?.closest('[role=tabpanel]');
  if (invalidPanel) activate(tabs.find(tab => tab.getAttribute('aria-controls') === invalidPanel.id));
}
