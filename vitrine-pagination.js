/* Vitrine Certeira — paginação real do catálogo */
(function(){
  const grid=document.getElementById('productGrid');
  if(!grid || typeof window.render!=='function') return;
  const pageSize=20;
  let currentPage=1;
  const nav=document.createElement('nav');
  nav.className='vc-pagination';
  nav.setAttribute('aria-label','Paginação dos produtos');
  nav.innerHTML='<button type="button" data-prev aria-label="Página anterior">← Anterior</button><span class="vc-page-status" aria-live="polite"></span><button type="button" data-next aria-label="Próxima página">Próxima →</button>';
  grid.insertAdjacentElement('afterend',nav);
  const status=nav.querySelector('.vc-page-status');
  const prev=nav.querySelector('[data-prev]');
  const next=nav.querySelector('[data-next]');
  function apply(){
    const cards=Array.from(grid.children).filter(el=>el.matches('.card,.product-card'));
    const total=cards.length;
    const pages=Math.max(1,Math.ceil(total/pageSize));
    currentPage=Math.min(Math.max(1,currentPage),pages);
    cards.forEach((card,i)=>{card.hidden=i<(currentPage-1)*pageSize||i>=currentPage*pageSize;});
    status.textContent=total ? 'Página '+currentPage+' de '+pages+' · '+total.toLocaleString('pt-BR')+' produtos' : 'Nenhum produto encontrado';
    prev.disabled=currentPage<=1;
    next.disabled=currentPage>=pages;
    nav.hidden=total<=pageSize;
  }
  const originalRender=window.render;
  window.render=function(){currentPage=1;const result=originalRender.apply(this,arguments);apply();return result;};
  prev.addEventListener('click',()=>{if(currentPage>1){currentPage--;apply();grid.scrollIntoView({behavior:'smooth',block:'start'});}});
  next.addEventListener('click',()=>{currentPage++;apply();grid.scrollIntoView({behavior:'smooth',block:'start'});}});
  apply();
  const observer=new MutationObserver(()=>apply());
  observer.observe(grid,{childList:true});
})();