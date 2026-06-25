/* VERITAS logo SVG — injected into every nav */
const VERITAS_LOGO = `
<svg width="26" height="30" viewBox="0 0 26 30" fill="none" xmlns="http://www.w3.org/2000/svg">
  <polygon points="13,0 26,7 26,18 13,30 0,18 0,7"
           fill="none" stroke="#00e676" stroke-width="1.5" opacity="0.6"/>
  <polygon points="13,4 22,9 22,17 13,26 4,17 4,9"
           fill="none" stroke="#00e676" stroke-width="1" opacity="0.3"/>
  <polygon points="5,10 13,26 21,10 17.5,10 13,19 8.5,10"
           fill="#00e676"/>
</svg>`;

const VERITAS_NAV_BRAND = `
<a href="/static/index.html" class="nav-brand">
  ${VERITAS_LOGO}
  <div>
    <div>VERITAS</div>
    <div class="nav-tagline">TRUST. VERIFY. <span>ALLOCATE.</span></div>
  </div>
</a>`;

// Replace the static nav-brand on each page
document.addEventListener('DOMContentLoaded', () => {
  const brand = document.querySelector('.nav-brand');
  if (brand) {
    const wrapper = document.createElement('div');
    wrapper.innerHTML = VERITAS_NAV_BRAND;
    brand.replaceWith(wrapper.firstElementChild);
  }
});
