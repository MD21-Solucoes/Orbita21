(() => {
  const form = document.querySelector('[data-company-details]');
  if (!form) return;
  const field = name => form.elements.namedItem(name);
  const button = form.querySelector('[data-company-cnpj-search]');
  const status = form.querySelector('[data-company-cnpj-status]');
  const documentNumber = () => field('tax_id').value.replace(/\D/g, '');
  button.addEventListener('click', async () => {
    if (button.disabled) return;
    const cnpj = documentNumber();
    if (!/^\d{14}$/.test(cnpj)) { status.textContent = 'Informe um CNPJ numérico com 14 dígitos.'; return; }
    if (!confirm('Gostaria de cadastrar os dados desse CNPJ?')) { status.textContent = 'Consulta cancelada. Os dados foram mantidos.'; return; }
    button.disabled = true;
    status.textContent = 'Consultando...';
    const body = new FormData();
    body.set('csrfmiddlewaretoken', field('csrfmiddlewaretoken').value);
    body.set('kind', 'cnpj'); body.set('tax_id', cnpj);
    try {
      const response = await fetch(form.dataset.lookupUrl, {method: 'POST', body, signal: AbortSignal.timeout(20000)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Consulta indisponível. Tente novamente.');
      if (documentNumber() !== cnpj) { status.textContent = 'O CNPJ foi alterado durante a consulta. Consulte novamente.'; return; }
      const values = {legal_name: result.name, name: result.trading_name || result.name};
      ['postal_code','address_line','street_number','complement','neighborhood','city','state','main_cnae'].forEach(name => { values[name] = result[name]; });
      const updates = Object.entries(values).filter(([name,value]) => field(name) && typeof value === 'string' && value.trim());
      if (updates.some(([name]) => field(name).value.trim()) && !confirm('Já existem dados preenchidos neste cadastro. Deseja sobrescrevê-los com os dados desse CNPJ?')) { status.textContent = 'Consulta cancelada. Os dados foram mantidos.'; return; }
      updates.forEach(([name,value]) => {
        if (name === 'main_cnae' && /^\d{7}$/.test(value)) value = `${value.slice(0,4)}-${value.slice(4,5)}/${value.slice(5)}`;
        field(name).value = value;
        field(name).dispatchEvent(new Event('change', {bubbles: true}));
      });
      status.textContent = 'Dados consultados via BrasilAPI. Confira as informações e clique em Salvar dados para gravar.';
    } catch (error) {
      status.textContent = error.name === 'TimeoutError' ? 'A consulta demorou mais que o esperado. Tente novamente.' : error.message;
    } finally { button.disabled = false; }
  });
})();
