/* Paginação acessível do catálogo da Vitrine Certeira */
(function () {
  function initPagination() {
    var grid = document.getElementById('productGrid');
    if (!grid || grid.dataset.vcPaginationReady === 'true') return;
    grid.dataset.vcPaginationReady = 'true';

    var search = document.getElementById('search');
    var searchSection = search ? search.closest('.sectionhead') : null;
    var header = document.querySelector('header.topbar');
    function placeSearch() {
      if (!search || !searchSection || !header) return;
      if (window.matchMedia('(max-width: 900px)').matches) {
        search.classList.add('vc-header-search');
        header.appendChild(search);
      } else {
        search.classList.remove('vc-header-search');
        searchSection.appendChild(search);
      }
    }
    placeSearch();
    window.addEventListener('resize', placeSearch, { passive: true });

    var page = 1;
    var pageSize = 20;
    var cards = [];
    var nav = document.createElement('nav');
    nav.className = 'vc-pagination';
    nav.setAttribute('aria-label', 'Paginação dos produtos');
    nav.innerHTML = '<button class="vc-page-button" type="button" data-page-prev>Anterior</button><span data-page-numbers></span><button class="vc-page-button" type="button" data-page-next>Próxima</button><span class="vc-page-status" aria-live="polite"></span>';
    grid.insertAdjacentElement('afterend', nav);

    var numbers = nav.querySelector('[data-page-numbers]');
    var prev = nav.querySelector('[data-page-prev]');
    var next = nav.querySelector('[data-page-next]');
    var status = nav.querySelector('.vc-page-status');

    function getPageSize() {
      return window.matchMedia('(max-width: 620px)').matches ? 12 : 20;
    }

    function button(label, target, current) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'vc-page-number';
      b.textContent = label;
      b.dataset.page = String(target);
      if (target === current) b.setAttribute('aria-current', 'page');
      b.setAttribute('aria-label', 'Página ' + target);
      return b;
    }

    function draw() {
      pageSize = getPageSize();
      var total = Math.max(1, Math.ceil(cards.length / pageSize));
      page = Math.min(Math.max(1, page), total);

      cards.forEach(function (card, index) {
        card.hidden = index < (page - 1) * pageSize || index >= page * pageSize;
      });

      numbers.replaceChildren();
      var visible = new Set([1, total, page - 1, page, page + 1]);
      var ordered = Array.from(visible).filter(function (n) { return n >= 1 && n <= total; }).sort(function (a, b) { return a - b; });
      var last = 0;
      ordered.forEach(function (n) {
        if (n - last > 1) {
          var dots = document.createElement('span');
          dots.textContent = '…';
          dots.setAttribute('aria-hidden', 'true');
          dots.style.cssText = 'padding:0 3px;color:#999';
          numbers.appendChild(dots);
        }
        numbers.appendChild(button(String(n), n, page));
        last = n;
      });

      prev.disabled = page === 1 || cards.length === 0;
      next.disabled = page === total || cards.length === 0;
      nav.hidden = cards.length <= pageSize;
      status.textContent = cards.length
        ? 'Página ' + page + ' de ' + total + ' · ' + cards.length + ' produtos encontrados'
        : '';
    }

    function refresh(reset) {
      if (reset) page = 1;
      cards = Array.prototype.filter.call(grid.children, function (node) {
        return node.classList && (node.classList.contains('card') || node.classList.contains('product-card'));
      });
      draw();
    }

    nav.addEventListener('click', function (event) {
      var target = event.target.closest('[data-page], [data-page-prev], [data-page-next]');
      if (!target) return;
      if (target.hasAttribute('data-page-prev')) page--;
      else if (target.hasAttribute('data-page-next')) page++;
      else page = Number(target.dataset.page) || 1;
      draw();
      var heading = document.querySelector('#achados h2');
      if (heading) heading.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    var search = document.getElementById('search');
    if (search) search.addEventListener('input', function () { page = 1; });
    document.querySelectorAll('.filter').forEach(function (filter) {
      filter.addEventListener('click', function () { page = 1; });
    });

    var observer = new MutationObserver(function () { refresh(false); });
    observer.observe(grid, { childList: true });
    window.addEventListener('resize', function () { draw(); }, { passive: true });

    refresh(true);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initPagination, { once: true });
  } else {
    initPagination();
  }
})();
