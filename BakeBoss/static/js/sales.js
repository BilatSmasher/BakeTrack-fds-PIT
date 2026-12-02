(function () {
  const token = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const money = value => '₱' + Number(value || 0).toFixed(2);
  let saleItems = [];

  window.filterSales = function () {
    const q = (document.getElementById('saleSearch')?.value || '').toLowerCase();
    document.querySelectorAll('#salesTable tbody tr').forEach(row => {
      row.style.display = row.innerText.toLowerCase().includes(q) ? '' : 'none';
    });
  };

  window.openSaleForm = function () {
    const modal = document.getElementById('saleModal');
    if (modal) { modal.style.display = 'flex'; if (!saleItems.length) window.addSaleItem(); }
  };
  window.closeSaleForm = function () {
    const modal = document.getElementById('saleModal');
    if (modal) modal.style.display = 'none';
  };
  window.addSaleItem = function () {
    const products = window.BAKEBOSS?.productDetails || [];
    if (!products.length) { alert('Add products before recording a sale.'); return; }
    saleItems.push({ product_id: products[0].id, quantity: 1 });
    renderSaleItems();
  };
  function renderSaleItems() {
    const host = document.getElementById('saleItems');
    if (!host) return;
    host.innerHTML = saleItems.map((item, index) => {
      const options = (window.BAKEBOSS?.productDetails || []).map(p => `<option value="${escapeHtml(p.id)}" ${String(p.id) === String(item.product_id) ? 'selected' : ''}>${escapeHtml(p.name)} — ${money(p.price)}</option>`).join('');
      return `<div class="form-grid sale-line"><label>Product<select class="field" data-index="${index}" data-field="product_id">${options}</select></label><label>Quantity<input class="field" type="number" min="1" step="1" value="${item.quantity}" data-index="${index}" data-field="quantity"></label><button class="btn" type="button" data-remove="${index}">Remove</button></div>`;
    }).join('');
    host.querySelectorAll('[data-field]').forEach(el => el.addEventListener('change', () => {
      const i = Number(el.dataset.index); saleItems[i][el.dataset.field] = el.dataset.field === 'quantity' ? Number(el.value) : el.value; updateTotal();
    }));
    host.querySelectorAll('[data-remove]').forEach(el => el.addEventListener('click', () => { saleItems.splice(Number(el.dataset.remove), 1); renderSaleItems(); }));
    updateTotal();
  }
  function updateTotal() {
    const total = saleItems.reduce((sum, item) => {
      const product = window.BAKEBOSS?.productDetails?.find(p => String(p.id) === String(item.product_id));
      return sum + (product ? product.price * Number(item.quantity || 0) : 0);
    }, 0);
    const output = document.getElementById('saleTotal'); if (output) output.textContent = money(total);
  }
  function escapeHtml(value) { return String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
  window.fillCustomer = function () {
    const id = document.getElementById('customerId')?.value;
    const customer = (window.BAKEBOSS?.customers || []).find(c => String(c.id) === String(id));
    if (customer) { document.getElementById('customerName').value = customer.name; document.getElementById('contactNumber').value = customer.phone; }
  };
  window.toggleCustomerFields = function () {};
  window.submitSale = async function () {
    const button = document.querySelector('#saleModal .modal-foot .btn.primary');
    if (button) button.disabled = true;
    const payload = {
      order_type: document.getElementById('orderType').value,
      payment_method: document.getElementById('paymentMethod').value,
      customer_id: document.getElementById('customerId').value || null,
      customer_name: document.getElementById('customerName').value,
      contact_number: document.getElementById('contactNumber').value,
      items: saleItems
    };
    try {
      const response = await fetch('/api/sales', {method:'POST', headers:{'Content-Type':'application/json','X-CSRFToken':token}, body:JSON.stringify(payload)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Unable to record sale.');
      alert(`Sale ${result.order_number} recorded successfully.`); window.location.reload();
    }catch(error) { alert(error.message); if (button) button.disabled = false; }
  };
})();
