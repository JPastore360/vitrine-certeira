/* Vitrine Certeira — paginação real do catálogo */
(function(){
  function init(){
    const grid=document.getElementById('productGrid');
    if(!grid || grid.dataset.vcPaginationReady==='1') return;
    grid.dataset.vcPaginationReady='1';
    const pageSize=20;
    let currentPage=1;
    const nav=document.createElement('nav');
    nav.className='vc-pagination';
    nav.setAttribute('aria-label','Paginação dos produtos');
    nav.innerHTML='<button type="button" data-prev aria-label="Página anterior">← Anterior</button><span class="vc-page-status" aria-live="polite"></span><button type="button" data-next aria-label="Próxima página">Próxima →</button>';
    nav.style.cssText='display:flex;align-items:center;justify-content:center;gap:14px;flex-wrap:wrap;margin:24px auto;padding:12px;';
    nav.querySelectorAll('button').forEach(b=>b.style.cssText='border:1px solid #ff922e;border-radius:10px;padding:10px 15px;background:#ff922e;color:#171717;font-weight:800;cursor:pointer;');
    grid.insertAdjacentElement('afterend',nav);
    const status=nav.querySelector('.vc-page-status');
    const prev=nav.querySelector('[data-prev]');
    const next=nav.querySelector('[data-next]');
    function apply(reset){
      if(reset) currentPage=1;
      const cards=Array.from(grid.children).filter(el=>el.matches('.card,.product-card'));
      const total=cards.length;
      const pages=Math.max(1,Math.ceil(total/pageSize));
      currentPage=Math.min(Math.max(1,currentPage),pages);
      cards.forEach((card,i)=>{card.hidden=i<(currentPage-1)*pageSize||i>=currentPage*pageSize;});
      status.textContent=total ? 'Página '+currentPage+' de '+pages+' · '+total.toLocaleString('pt-BR')+' produtos' : 'Nenhum produto encontrado';
      prev.disabled=currentPage<=1;
      next.disabled=currentPage>=pages;
      nav.hidden=total<=pageSize;
      prev.style.opacity=prev.disabled?'.45':'1';
      next.style.opacity=next.disabled?'.45':'1';
    }
    prev.addEventListener('click',()=>{if(currentPage>1){currentPage--;apply(false);grid.scrollIntoView({behavior:'smooth',block:'start'});}});
    next.addEventListener('click',()=>{currentPage++;apply(false);grid.scrollIntoView({behavior:'smooth',block:'start'});});
    let mutationTimer;
    const observer=new MutationObserver(()=>{clearTimeout(mutationTimer);mutationTimer=setTimeout(()=>apply(true),30);});
    observer.observe(grid,{childList:true});
    const style=document.createElement('style');
    style.textContent='#productGrid>[hidden]{display:none!important}';
    document.head.appendChild(style);
    apply(false);
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',init,{once:true});
  else init();
})();