
function toast(message) {
    const el = document.getElementById('toast');

    if (!el) return;

    el.textContent = message;
    el.classList.add('show');

    setTimeout(() => {
        el.classList.remove('show');
    }, 2600);
}



function openSaleForm() {
    const modal = document.getElementById('saleModal');

    if (!modal) return;

    modal.classList.add('show');

    
    if (!document.querySelector('.sale-item')) {
        addSaleItem();
    }
}


function closeSaleForm() {
    document.getElementById('saleModal')?.classList.remove('show');
}


function toggleCustomerFields() {
    const credit = document.getElementById('paymentMethod')?.value === 'Credit';
    const customer = document.getElementById('customerId');

    if (credit && customer) {
        customer.required = true;
    } else if (customer) {
        customer.required = false;
    }
}



function fillCustomer() {
    const select = document.getElementById('customerId');

    
    const customer = (window.BAKEBOSS?.customers || []).find(
        c => String(c.id) === String(select?.value)
    );

    if (customer) {
        document.getElementById('customerName').value = customer.name;
        document.getElementById('contactNumber').value = customer.phone || '';
    }
}




function addSaleItem() {
    const root = document.getElementById('saleItems');

    if (!root) return;

    
    const products = window.BAKEBOSS?.productDetails || [];

    if (!products.length) {
        toast('No products are available in the product table.');
        return;
    }

    
    const row = document.createElement('div');

    row.className = 'sale-item';

    
    row.innerHTML = `
        <label>
            Product
            <select class="field product-select">
                ${products.map(p => `
                    <option value="${escapeHtml(p.id)}">
                        ${escapeHtml(p.name)} — ₱${Number(p.price).toFixed(2)}
                    </option>
                `).join('')}
            </select>
        </label>

        <label>
            Quantity
            <input class="field quantity-input" type="number" min="1" value="1">
        </label>

        <label>
            Line total
            <input class="field line-total" readonly value="₱0.00">
        </label>

        <button type="button" class="remove" aria-label="Remove item">
            ×
        </button>
    `;

    root.appendChild(row);

    
    row.querySelector('.product-select').addEventListener(
        'change',
        updateSaleTotal
    );

    
    row.querySelector('.quantity-input').addEventListener(
        'input',
        updateSaleTotal
    );

    
    row.querySelector('.remove').addEventListener('click', () => {
        row.remove();
        updateSaleTotal();
    });

    updateSaleTotal();
}




function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, c => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    }[c]));
}




function updateSaleTotal() {
    let total = 0;

  
    document.querySelectorAll('.sale-item').forEach(row => {

        const id = row.querySelector('.product-select')?.value;

        const qty = Math.max(
            1,
            Number(row.querySelector('.quantity-input')?.value || 1)
        );

        
        const product = (window.BAKEBOSS?.productDetails || []).find(
            p => String(p.id) === String(id)
        );

        
        const line = product ? Number(product.price) * qty : 0;

        total += line;

        
        const output = row.querySelector('.line-total');

        if (output) {
            output.value = '₱' + line.toFixed(2);
        }
    });

    
    const totalEl = document.getElementById('saleTotal');

    if (totalEl) {
        totalEl.textContent = '₱' + total.toFixed(2);
    }
}



async function submitSale() {

    
    const button = document.querySelector(
        '#saleModal .modal-foot .btn.primary'
    );

    
    const items = [...document.querySelectorAll('.sale-item')].map(row => ({
        product_id: row.querySelector('.product-select').value,
        quantity: Number(row.querySelector('.quantity-input').value)
    }));

    
    const data = {
        order_type: document.getElementById('orderType').value,
        payment_method: document.getElementById('paymentMethod').value,
        customer_id: document.getElementById('customerId').value || null,
        customer_name: document.getElementById('customerName').value,
        contact_number: document.getElementById('contactNumber').value,
        items
    };

    
    if (
        !items.length ||
        items.some(i => !i.product_id || i.quantity < 1)
    ) {
        toast('Add a product and valid quantity.');
        return;
    }

    button.disabled = true;

    try {

        
        const response = await fetch('/api/sales', {
            method: 'POST',

            headers: {
                'Content-Type': 'application/json'
            },

            body: JSON.stringify(data)
        });

        const result = await response.json();

        
        if (!response.ok) {
            throw new Error(result.error || 'Unable to save sale.');
        }

        
        toast('Sale recorded: ' + result.order_number);

        closeSaleForm();

        
        setTimeout(() => location.reload(), 700);

    } catch (error) {

        
        toast(error.message);

    } finally {

        
        button.disabled = false;
    }
}



function filterSales() {

    const query = (
        document.getElementById('saleSearch')?.value || ''
    ).toLowerCase();

    
    document.querySelectorAll('#salesTable tbody tr').forEach(row => {

        
        row.style.display = row.innerText.toLowerCase().includes(query)
            ? ''
            : 'none';
    });
}



function filterInventory() {

    const query = (
        document.getElementById('inventorySearch')?.value || ''
    ).toLowerCase();

    // Checks every row in the inventory table.
    document.querySelectorAll('#inventoryTable tbody tr').forEach(row => {

        // Shows rows matching the search.
        row.style.display = row.innerText.toLowerCase().includes(query)
            ? ''
            : 'none';
    });
}

document.addEventListener('keydown', e => {

    if (e.key === 'Escape') {
        closeSaleForm();
    }

});
