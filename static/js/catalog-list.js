document.querySelectorAll('[data-product-url],[data-service-url]').forEach(row=>{
 const open=()=>location.assign(row.dataset.productUrl||row.dataset.serviceUrl);
 row.addEventListener('dblclick',event=>{if(!event.target.closest('a,button,input,select'))open();});
 row.addEventListener('keydown',event=>{if(event.key==='Enter'&&event.target===row){event.preventDefault();open();}});
});
