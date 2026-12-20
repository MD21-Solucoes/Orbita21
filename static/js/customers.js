document.querySelectorAll('[data-customer-url]').forEach(row => {
  row.addEventListener('dblclick', event => { if (!event.target.closest('a,input,button,select')) location.assign(row.dataset.customerUrl); });
  row.addEventListener('keydown', event => { if (event.key === 'Enter' && event.target === row) location.assign(row.dataset.customerUrl); });
});
const selection = document.querySelector('[data-customer-selection]');
if (selection) {
  const boxes = [...selection.querySelectorAll('[name=selected]')];
  const all = selection.querySelector('[data-select-all]');
  const update = () => { const count = boxes.filter(box => box.checked).length; selection.querySelector('.customer-selection-actions').hidden = !count; selection.querySelector('[data-selected-count]').textContent = `${count} cliente(s) selecionado(s)`; all.checked = Boolean(count) && count === boxes.length; all.indeterminate = count > 0 && count < boxes.length; };
  all.addEventListener('change', () => { boxes.forEach(box => { box.checked = all.checked; }); update(); });
  boxes.forEach(box => box.addEventListener('change', update));
}
const form = document.querySelector('[data-customer-form]');
const mapUrl = (lat, lon) => `https://www.openstreetmap.org/?mlat=${encodeURIComponent(lat)}&mlon=${encodeURIComponent(lon)}#map=17/${encodeURIComponent(lat)}/${encodeURIComponent(lon)}`;
document.querySelectorAll('[data-overview-map]').forEach(link => { link.href = mapUrl(link.dataset.mapLat.replace(',', '.'), link.dataset.mapLon.replace(',', '.')); });
if (form) {
  const input = name => form.querySelector(`[name="${name}"]`);
  const setValue = (name, value) => { const field = input(name); if (field && value != null) field.value = value; };
  const sections = form.querySelectorAll('[data-customer-section]');
  sections.forEach(section => { if (section.querySelector('.errorlist')) section.open = true; });
  const contacts = form.querySelector('[data-contacts]');
  const syncContacts = () => contacts.querySelectorAll('[data-contact]').forEach(row => { const removed = row.querySelector('[name$="-DELETE"]').checked; row.hidden = removed; row.querySelectorAll('input:not([type=hidden]):not([name$="-DELETE"]),textarea').forEach(field => { field.disabled = removed; }); });
  syncContacts();
  form.querySelector('[data-add-contact]').addEventListener('click', () => {
    const count = input('contacts-TOTAL_FORMS');
    if (Number(count.value) >= 100) { alert('O limite é de 100 contatos por cliente.'); return; }
    contacts.insertAdjacentHTML('beforeend', form.querySelector('[data-contact-template]').innerHTML.replaceAll('__prefix__', count.value));
    count.value = Number(count.value) + 1;
    contacts.lastElementChild.querySelector('[name$="-name"]').focus();
  });
  form.addEventListener('click', event => { const button = event.target.closest('[data-remove-contact]'); if (button) { button.closest('[data-contact]').querySelector('[name$="-DELETE"]').checked = true; syncContacts(); } });
  form.addEventListener('change', event => { if (event.target.matches('[name$="-is_primary"]') && event.target.checked) contacts.querySelectorAll('[name$="-is_primary"]').forEach(box => { if (box !== event.target) box.checked = false; }); });
  const updateSocials = () => form.querySelectorAll('[data-social-field]').forEach(link => { try { const url = new URL(document.getElementById(link.dataset.socialField).value); if (!['https:', 'http:'].includes(url.protocol)) throw new Error(); link.href = url.href; link.hidden = false; } catch { link.removeAttribute('href'); link.hidden = true; } });
  updateSocials();
  ['linkedin', 'instagram'].forEach(name => input(name).addEventListener('input', updateSocials));
  const updateMap = () => { const link = form.querySelector('[data-open-map]'); const lat = input('latitude').value.replace(',', '.'); const lon = input('longitude').value.replace(',', '.'); link.hidden = !lat || !lon || !Number.isFinite(Number(lat)) || !Number.isFinite(Number(lon)); if (!link.hidden) link.href = mapUrl(lat, lon); };
  updateMap();
  ['latitude', 'longitude'].forEach(name => input(name).addEventListener('input', updateMap));
  ['address_line', 'street_number', 'city', 'state', 'postal_code'].forEach(name => input(name).addEventListener('input', () => { setValue('latitude', ''); setValue('longitude', ''); updateMap(); form.querySelector('[data-location-status]').textContent = 'Endereço alterado. Localize novamente para atualizar as coordenadas.'; }));
  const lookup = async (button, kind, status) => {
    button.disabled = true;
    status.textContent = 'Consultando...';
    const body = new FormData(); body.set('csrfmiddlewaretoken', input('csrfmiddlewaretoken').value); body.set('kind', kind);
    ['tax_id', 'address_line', 'street_number', 'neighborhood', 'city', 'state', 'postal_code'].forEach(name => body.set(name, input(name).value));
    try { const response = await fetch(form.dataset.lookupUrl, { method: 'POST', body, signal: AbortSignal.timeout(20000) }); const result = await response.json(); if (!response.ok) throw new Error(result.error || 'Consulta indisponível. Tente novamente.'); return result; }
    catch (error) { status.textContent = error.name === 'TimeoutError' ? 'A consulta demorou mais que o esperado. Tente novamente.' : error.message; return null; }
    finally { button.disabled = false; }
  };
  form.querySelector('[data-cnpj-search]').addEventListener('click', async event => {
    const status = form.querySelector('[data-cnpj-status]');
    if (input('customer_type').value !== 'company') { status.textContent = 'A consulta automática é apenas para pessoa jurídica.'; return; }
    if (!/^\d{14}$/.test(input('tax_id').value.replace(/\D/g, ''))) { status.textContent = 'Informe um CNPJ numérico com 14 dígitos.'; return; }
    const result = await lookup(event.currentTarget, 'cnpj', status);
    if (!result) return;
    if (['name', 'trading_name', 'address_line'].some(name => input(name).value.trim()) && !confirm('Substituir os dados cadastrais e de endereço pelo resultado da consulta?')) { status.textContent = 'Consulta cancelada. Os dados foram mantidos.'; return; }
    Object.entries(result).forEach(([name, value]) => { if (value) setValue(name, value); });
    if (!input('suggested_name').value) setValue('suggested_name', result.trading_name || result.name || '');
    setValue('latitude', ''); setValue('longitude', ''); updateMap();
    status.textContent = 'Dados consultados via BrasilAPI. Confira as informações antes de salvar.';
  });
  form.querySelector('[data-locate]').addEventListener('click', async event => {
    const status = form.querySelector('[data-location-status]');
    const result = await lookup(event.currentTarget, 'address', status);
    if (result) { setValue('latitude', result.latitude); setValue('longitude', result.longitude); updateMap(); status.textContent = (result.approximate ? 'Localização aproximada. ' : '') + 'Confira o ponto em Ver no mapa.'; }
  });
  input('tax_id').addEventListener('blur', () => { const v = input('tax_id').value.replace(/[\s./-]/g, '').toUpperCase(); if (v.length === 14) input('tax_id').value = `${v.slice(0,2)}.${v.slice(2,5)}.${v.slice(5,8)}/${v.slice(8,12)}-${v.slice(12)}`; else if (v.length === 11) input('tax_id').value = `${v.slice(0,3)}.${v.slice(3,6)}.${v.slice(6,9)}-${v.slice(9)}`; });
}
