const toggle = document.querySelector('[data-menu]');
const sidebar = document.querySelector('#sidebar');
const smallScreen = window.matchMedia('(max-width: 800px)');
const ordersDesktop = window.matchMedia('(min-width: 1101px)');
const syncSidebar = () => { if (sidebar) sidebar.inert = !(document.body.classList.contains('orders-page') && ordersDesktop.matches) && !document.body.classList.contains('menu-open'); };
ordersDesktop.addEventListener('change', syncSidebar);
const close = () => {
  const wasOpen = document.body.classList.contains('menu-open');
  document.body.classList.remove('menu-open'); toggle?.setAttribute('aria-expanded', 'false');
  if (wasOpen) toggle?.focus();
  syncSidebar();
};
toggle?.addEventListener('click', () => {
  const open = document.body.classList.toggle('menu-open');
  toggle.setAttribute('aria-expanded', String(open));
  syncSidebar();
  if (open) sidebar?.querySelector('a')?.focus();
});
document.querySelectorAll('[data-close-menu]').forEach(button => button.addEventListener('click', close));
smallScreen.addEventListener('change', syncSidebar);
syncSidebar();
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') close(); });
document.querySelectorAll('[data-account-help]').forEach(link => link.addEventListener('click', event => {
  event.preventDefault();
  const dialog = document.querySelector('#account-help');
  const password = link.dataset.accountHelp === 'password';
  dialog.querySelector('h2').textContent = password ? 'Recuperar acesso' : 'Criar sua conta';
  dialog.querySelector('[data-help-copy]').textContent = password
    ? 'Nesta primeira versão, solicite ao administrador do Órbita 21 a redefinição da sua senha.'
    : 'Nesta primeira versão, as contas são criadas pelo administrador do Órbita 21. Solicite seu acesso para começar.';
  dialog.showModal();
}));

const navbarSearch = document.querySelector('[data-navbar-search]');
const searchResults = document.querySelector('#navbar-search-results');
const normalizeSearch = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const hideSearch = () => { if (searchResults) searchResults.hidden = true; navbarSearch?.setAttribute('aria-expanded', 'false'); };
navbarSearch?.addEventListener('input', () => {
  const query = normalizeSearch(navbarSearch.value.trim());
  let count = 0;
  searchResults.querySelectorAll('[data-search-result]').forEach(link => {
    link.hidden = !normalizeSearch(link.textContent).includes(query);
    if (!link.hidden) count++;
  });
  searchResults.querySelector('[data-search-empty]').hidden = count > 0;
  searchResults.hidden = !query;
  navbarSearch.setAttribute('aria-expanded', String(Boolean(query)));
});
navbarSearch?.addEventListener('keydown', event => {
  if (event.key === 'Escape') hideSearch();
  if ((event.key === 'Enter' || event.key === 'ArrowDown') && !searchResults.hidden) {
    const first = searchResults.querySelector('[data-search-result]:not([hidden])');
    if (first) { event.preventDefault(); event.key === 'Enter' ? first.click() : first.focus(); }
  }
});
const navbarPopovers = document.querySelectorAll('.navbar-popover');
navbarPopovers.forEach(popover => popover.addEventListener('toggle', () => {
  if (popover.open) navbarPopovers.forEach(other => { if (other !== popover) other.open = false; });
}));
document.addEventListener('click', event => {
  navbarPopovers.forEach(popover => { if (!popover.contains(event.target)) popover.open = false; });
  if (!event.target.closest('.navbar-search')) hideSearch();
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    hideSearch();
    navbarPopovers.forEach(popover => { if (popover.open) { popover.open = false; popover.querySelector('summary').focus(); } });
  }
});
document.querySelector('[data-navbar-help]')?.addEventListener('click', () => document.querySelector('[data-navbar-help-dialog]').showModal());
