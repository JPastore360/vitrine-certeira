(()=>{const grid=document.getElementById('productGrid');if(!grid||typeof products==='undefined')return;const section=document.createElement('section');section.className='vc-enhancements';section.innerHTML='<div class="vc-toolrow"><b>Recursos inteligentes da Vitrine</b><label style="color:#aaa;font-size:12px">Ordenar <select class="vc-sort" id="vcSort"><option value="original">Curadoria</option><option value="name">Nome A–Z</option><option value="category">Categoria</option></select></label></div><div class="vc-features"><article class="vc-feature" id="vcDaily"><span class="vc-kicker">✦ ACHADO DO DIA</span><h3>Seleção rotativa do catálogo</h3><p>Uma descoberta da nossa curadoria a cada dia.</p><a href="#achados">Explorar achados ↓</a></article><article class="vc-feature"><span class="vc-kicker">RADAR DA VITRINE</span><h3>Explore o que você procura</h3><p>Atalhos de descoberta por interesse. Não indicam preço monitorado nem desconto confirmado.</p><div style="display:flex;gap:7px;flex-wrap:wrap"><button type="button" class="vc-radar-filter" data-filter="tech">Tecnologia</button><button type="button" class="vc-radar-filter" data-filter="casa">Casa</button><button type="button" class="vc-radar-filter" data-filter="games">Games</button><button type="button" class="vc-radar-filter" data-filter="agro">Agro</button><button type="button" class="vc-radar-filter" data-filter="tools">Ferramentas</button></div></article></div><article class="vc-favs"><h3>♥ Favoritos salvos</h3><p style="color:#999;font-size:12px">Os itens ficam guardados neste navegador.</p><div class="vc-favs-list" id="vcFavList"></div></article>';grid.parentNode.insertBefore(section,grid);section.querySelectorAll('.vc-radar-filter').forEach(b=>b.onclick=()=>document.querySelector('.filter[data-cat="'+b.dataset.filter+'"]')?.click());
const bar=document.createElement('div');bar.id='vcCompareBar';bar.className='vc-comparebar';bar.innerHTML='<span id="vcCount">0/2 para comparar</span><button id="vcOpenCompare">Comparar</button><button id="vcClearCompare" class="secondary">Limpar</button>';document.body.appendChild(bar);
const modal=document.createElement('div');modal.id='vcModal';modal.className='vc-modal';modal.innerHTML='<div class="vc-modal-box"><div class="vc-modal-head"><h2>Comparador</h2><button id="vcClose">Fechar ×</button></div><div id="vcTable"></div></div>';document.body.appendChild(modal);
let chosen=[],saved=[];try{saved=JSON.parse(localStorage.getItem('vc-favorites')||'[]')}catch(e){saved=[]}
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const product=c=>({name:c.querySelector('h3')?.textContent.trim()||'',category:c.querySelector('.catlabel')?.textContent.trim()||'',description:c.querySelector('.desc')?.textContent.trim()||'',price:c.querySelector('.price')?.textContent.trim()||'',url:c.querySelector('a.offer[href]')?.href||''});
function favRender(){const el=document.getElementById('vcFavList');el.innerHTML=saved.length?saved.map((p,i)=>'<span class="vc-fav-chip">'+(p.url?'<a href="'+p.url+'" target="_blank" rel="nofollow sponsored noopener">':'')+esc(p.name)+(p.url?'</a>':'')+' <button data-del="'+i+'">×</button></span>').join(''):'<span style="color:#aaa;font-size:13px">Você ainda não salvou produtos.</span>'}
function sync(){grid.querySelectorAll('.card').forEach(c=>{const p=product(c);let area=c.querySelector('.vc-card-actions');if(!area){area=document.createElement('div');area.className='vc-card-actions';area.innerHTML='<button data-save>♡ Favoritar</button><button data-choose>⇄ Comparar</button>';c.querySelector('.cardbody')?.appendChild(area)}let fav=area.querySelector('[data-save]'),cmp=area.querySelector('[data-choose]');let isSaved=saved.some(x=>x.name===p.name),isChosen=chosen.some(x=>x.name===p.name);fav.classList.toggle('active',isSaved);fav.textContent=isSaved?'♥ Salvo':'♡ Favoritar';cmp.classList.toggle('active',isChosen);cmp.textContent=isChosen?'✓ Selecionado':'⇄ Comparar'});favRender();document.getElementById('vcCount').textContent=chosen.length+'/2 para comparar';bar.classList.toggle('visible',chosen.length>0)}
function daily(){let p=products[Math.floor(Date.now()/86400000)%products.length];document.getElementById('vcDaily').innerHTML='<span class="vc-kicker">✦ ACHADO DO DIA · CURADORIA</span><h3>'+esc(p.name)+'</h3><p>'+esc(p.description||'Produto selecionado para conhecer.')+'</p><p style="color:#ffb34d;font-size:12px">'+esc(p.categoryName||p.category)+' · '+esc(p.price||'Consulte na loja')+'</p>'+(p.affiliateUrl?'<a href="'+p.affiliateUrl+'" target="_blank" rel="nofollow sponsored noopener">Ver oferta na loja ↗</a>':'<a href="#achados">Ver no catálogo ↓</a>')}
grid.addEventListener('click',e=>{let c=e.target.closest('.card');if(!c)return;let p=product(c);if(e.target.closest('[data-save]')){saved=saved.some(x=>x.name===p.name)?saved.filter(x=>x.name!==p.name):[...saved,p];try{localStorage.setItem('vc-favorites',JSON.stringify(saved))}catch(err){}sync()}if(e.target.closest('[data-choose]')){chosen=chosen.some(x=>x.name===p.name)?chosen.filter(x=>x.name!==p.name):chosen.length<2?[...chosen,p]:chosen;sync()}});
document.getElementById('vcFavList').addEventListener('click',e=>{let b=e.target.closest('[data-del]');if(!b)return;saved.splice(Number(b.dataset.del),1);try{localStorage.setItem('vc-favorites',JSON.stringify(saved))}catch(err){}sync()});
document.getElementById('vcOpenCompare').onclick=()=>{if(chosen.length!==2){alert('Selecione dois produtos no botão Comparar.');return}let rows=[['Produto',chosen[0].name,chosen[1].name],['Categoria',chosen[0].category,chosen[1].category],['Descrição',chosen[0].description,chosen[1].description],['Preço cadastrado',chosen[0].price,chosen[1].price],['Link afiliado',chosen[0].url?'Disponível':'Não disponível',chosen[1].url?'Disponível':'Não disponível']];document.getElementById('vcTable').innerHTML='<div class="vc-table">'+rows.map(row=>row.map((v,i)=>'<div class="vc-cell '+(i===0?'label':'')+'">'+esc(v)+'</div>').join('')).join('')+'</div><p style="color:#aaa;font-size:12px">Comparação baseada nos dados cadastrados no catálogo; preços podem mudar na loja.</p>';modal.classList.add('visible')};
document.getElementById('vcClose').onclick=()=>modal.classList.remove('visible');modal.onclick=e=>{if(e.target===modal)modal.classList.remove('visible')};document.getElementById('vcClearCompare').onclick=()=>{chosen=[];sync()};
document.getElementById('vcSort').onchange=e=>{let mode=e.target.value;if(mode==='original'){document.getElementById('search').dispatchEvent(new Event('input'));return}let active=document.querySelector('.filter.active')?.dataset.cat||'all',query=document.getElementById('search').value.toLowerCase();let list=products.filter(p=>(active==='all'||p.category===active)&&(p.name+' '+p.categoryName+' '+p.description).toLowerCase().includes(query));list.sort((a,b)=>mode==='name'?a.name.localeCompare(b.name,'pt-BR'):(a.categoryName||'').localeCompare(b.categoryName||'','pt-BR'));grid.innerHTML=list.map(p=>card(p)).join('');sync()};
new MutationObserver(sync).observe(grid,{childList:true});daily();sync()})();

/* Vitrine Certeira: Telegram channel CTA in the site footer. */
(() => {
  const footer = document.querySelector(".footer");
  if (!footer || footer.querySelector(".vc-telegram-link")) return;

  const links = footer.querySelector(".wrap[style*='display:flex']");
  if (!links) return;

  const link = document.createElement("a");
  link.className = "vc-telegram-link";
  link.href = "https://t.me/vitrinecerteiraoficial";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = "🔥 Descobrir achados no Telegram";
  link.setAttribute("aria-label", "Descobrir ofertas e achados selecionados no canal da Vitrine Certeira no Telegram");
  link.title = "Acompanhe os achados e ofertas selecionados da Vitrine Certeira pelo Telegram";
  link.style.cssText = "display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;width:100%;max-width:280px;min-height:46px;padding:10px 16px;border-radius:999px;background:linear-gradient(135deg,#229ED9,#147DB2);color:#fff;font-family:inherit;font-size:14px;font-weight:800;letter-spacing:.15px;line-height:1.25;text-align:center;text-decoration:none;white-space:normal;box-shadow:0 5px 16px rgba(34,158,217,.28);transition:transform .18s ease,box-shadow .18s ease";
  links.appendChild(link);
})();
 
/* J.Pastore creator credit: open the official Instagram profile. */
(() => {
  const credit = document.querySelector(".creator-credit");
  if (!credit || credit.querySelector(".creator-credit-link")) return;

  const link = document.createElement("a");
  link.className = "creator-credit-link";
  link.href = "https://www.instagram.com/juliopastoreoficial/";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.setAttribute("aria-label", "Visitar o Instagram de J.Pastore");

  while (credit.firstChild) {
    link.appendChild(credit.firstChild);
  }
  credit.appendChild(link);

  const style = document.createElement("style");
  style.textContent = [
    ".creator-credit-link{display:inline-flex;align-items:center;gap:4px;color:inherit;text-decoration:none;cursor:pointer;transition:opacity .2s ease}",
    ".creator-credit-link:hover{opacity:.82;text-decoration:underline;text-underline-offset:4px}",
    ".creator-credit-link:focus-visible{outline:2px solid #ff941f;outline-offset:5px;border-radius:3px}"
  ].join("");
  document.head.appendChild(style);
})();

