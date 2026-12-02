(function () {
  const config = window.BAKEBOSS || {};
  const products = config.productDetails || [];
  const customers = config.customers || [];
  let itemCount = 0;

  function toast(message) {
    const el = document.getElementById('toast');
    if (!el) { alert(message); return; }
    el.textContent = message;
    el.classList.add('show');
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => el.classList.remove('show'), 3500);
  }

  window.filterSales = function () {
    const query = (document.getElementById('saleSearch')?.value || '').toLowerCase();
    document.querySelectorAll('#salesTable tbody tr').forEach(row => {
      row.hidden = !row.innerText.toLowerCase().includes(query);
    });
  };

  window.openSaleForm = function () {
    const modal = document.getElementById('saleModal');
    if (!modal) return;
    modal.classList.add('open');
    const items = document.getElementById('saleItems');
    if (items && !items.children.length) window.addSaleItem();
  };

  window.closeSaleForm = function () {
    document.getElementById('saleModal')?.classList.remove('open');
  };

  window.addSaleItem = function () {
    const container = document.getElementById('saleItems');
    if (!container) return;
    const id = ++itemCount;
    const row = document.createElement('div');
    row.className = 'sale-item-row';
    const options = products.map(p => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)} — ₱${Number(p.price).toFixed(2)}</option>`).join('');
    row.innerHTML = `<label>Product<select class="field sale-product" required><option value="">Choose product</option>${options}</select></label><label>Quantity<input class="field sale-quantity" type="number" min="1" step="1" value="1" required></label><label>Line total<input class="field sale-line-total" value="₱0.00" readonly></label><button type="button" class="btn sale-remove">Remove</button>`;
    row.dataset.item = String(id);
    container.appendChild(row);
    row.querySelector('.sale-product').addEventListener('change', updateTotal);
    row.querySelector('.sale-quantity').addEventListener('input', updateTotal);
    row.querySelector('.sale-remove').addEventListener('click', () => { row.remove(); updateTotal(); });
    updateTotal();
  };

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  }

  function updateTotal() {
    let total = 0;
    document.querySelectorAll('#saleItems .sale-item-row').forEach(row => {
      const product = products.find(p => String(p.id) === row.querySelector('.sale-product').value);
      const quantity = Math.max(0, parseInt(row.querySelector('.sale-quantity').value, 10) || 0);
      const line = product ? Number(product.price) * quantity : 0;
      row.querySelector('.sale-line-total').value = `₱${line.toFixed(2)}`;
      total += line;
    });
    const totalEl = document.getElementById('saleTotal');
    if (totalEl) totalEl.textContent = `₱${total.toFixed(2)}`;
  }

  window.fillCustomer = function () {
    const id = document.getElementById('customerId')?.value;
    const customer = customers.find(c => String(c.id) === String(id));
    if (!customer) return;
    document.getElementById('customerName').value = customer.name || '';
    document.getElementById('contactNumber').value = customer.phone || '';
  };

  window.toggleCustomerFields = function () {
    const credit = document.getElementById('paymentMethod')?.value === 'Credit';
    const hint = document.querySelector('#saleModal .muted.small');
    if (hint) hint.textContent = credit
      ? 'Credit sales require a registered customer and must stay within the customer credit limit.'
      : 'Choose a registered customer if you want to save their details with this sale.';
  };

  window.submitSale = async function () {
    const rows = [...document.querySelectorAll('#saleItems .sale-item-row')];
    const items = rows.map(row => ({
      product_id: row.querySelector('.sale-product').value,
      quantity: Number(row.querySelector('.sale-quantity').value)
    }));
    if (!items.length || items.some(item => !item.product_id || !Number.isInteger(item.quantity) || item.quantity < 1)) {
      toast('Choose a product and enter a valid quantity for every row.');
      return;
    }
    const payload = {
      order_type: document.getElementById('orderType').value,
      payment_method: document.getElementById('paymentMethod').value,
      customer_id: document.getElementById('customerId').value || null,
      customer_name: document.getElementById('customerName').value.trim(),
      contact_number: document.getElementById('contactNumber').value.trim(),
      items
    };
    try {
      const response = await fetch('/api/sales', {
        method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Unable to save sale.');
      toast(`Sale ${result.order_number} recorded successfully.`);
      window.location.reload();
    } catch (error) {
      toast(error.message || 'Unable to save sale.');
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('saleModal');
    modal?.addEventListener('click', event => { if (event.target === modal) window.closeSaleForm(); });
    window.toggleCustomerFields();
  });
})();
