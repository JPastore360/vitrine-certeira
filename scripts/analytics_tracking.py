"""Shared GA4 tracking snippet for affiliate outbound links."""

GA4_MEASUREMENT_ID = "G-ZRZ9ZCZJEH"


def analytics_tracking_script(page_type: str = "site") -> str:
    """Return a guarded GA4 tag that records one enriched affiliate_click per link click."""
    safe_page_type = str(page_type or "site").replace('"', "").replace("'", "")
    script = r"""
<script async src="https://www.googletagmanager.com/gtag/js?id=G-ZRZ9ZCZJEH"></script>
<script>
window.dataLayer = window.dataLayer || [];
function gtag(){ window.dataLayer.push(arguments); }
gtag('js', new Date());
gtag('config', 'G-ZRZ9ZCZJEH');
(function(){
  if (window.__vcAffiliateTrackingBound) return;
  window.__vcAffiliateTrackingBound = true;
  document.addEventListener('click', function(event){
    const target = event.target;
    const link = target && target.closest ? target.closest('a[href]') : null;
    const card = link ? link.closest('[data-vc-product-id],.product-card,.ai-result') : null;
    const isAffiliateLink = Boolean(link && link.matches('a[rel~="sponsored"]'));
    const isProductLink = Boolean(link && card);
    if (!link || (!isAffiliateLink && !isProductLink) || link.dataset.vcTracked === '1' || typeof window.gtag !== 'function') return;
    link.dataset.vcTracked = '1';
    const title = card?.dataset?.vcProductName
      || card?.querySelector('h1,h2,h3,strong')?.textContent?.trim()
      || link.getAttribute('aria-label')
      || link.textContent.trim()
      || 'Produto';
    const category = card?.dataset?.vcProductCategory
      || card?.querySelector('.product-category,.catlabel,.eyebrow')?.textContent?.trim()
      || 'Não informada';
    const host = new URL(link.href, location.href).hostname.toLowerCase();
    const marketplace = /shopee/.test(host) ? 'Shopee'
      : /(mercadolivre|mercadolibre|meli\.la)/.test(host) ? 'Mercado Livre'
      : /amazon/.test(host) ? 'Amazon' : 'Outro';
    const productId = card?.dataset?.vcProductId || '';
    const sales = Number(card?.dataset?.vcProductSales);
    const rating = Number(card?.dataset?.vcProductRating);
    const children = card?.parentElement
      ? Array.from(card.parentElement.children).filter(el => el.matches('[data-vc-product-id],.product-card,.card,.panel,.ai-result'))
      : [];
    const position = card ? children.indexOf(card) + 1 : 0;
    const placement = card?.classList.contains('ai-result') ? 'certinho_recommendation'
      : link.classList.contains('product-photo') || link.classList.contains('product-image') ? 'product_image'
      : link.classList.contains('product-button') || link.classList.contains('cta') || link.classList.contains('offer') ? 'product_button'
      : 'other';
    const eventParams = {
      product_id: productId,
      product_name: title,
      product_category: category,
      link_placement: placement,
      product_position: position > 0 ? position : undefined,
      link_url: link.href,
      link_text: link.textContent.trim(),
      page_path: location.pathname,
      page_title: document.title,
      event_source: card?.classList.contains('ai-result') ? 'certinho' : '__PAGE_TYPE__',
      transport_type: 'beacon'
    };
    if (isProductLink) {
      window.gtag('event', 'product_click', {
        ...eventParams,
        interaction_type: 'product_selection'
      });
    }
    if (isAffiliateLink) {
      window.gtag('event', 'affiliate_click', {
        ...eventParams,
        affiliate_network: marketplace,
        marketplace: marketplace,
        product_sales: Number.isFinite(sales) && sales > 0 ? sales : undefined,
        product_rating: Number.isFinite(rating) && rating > 0 ? rating : undefined,
        link_domain: host,
        outbound: true
      });
    }
  });
})();
</script>
"""
    return script.replace("__PAGE_TYPE__", safe_page_type)
