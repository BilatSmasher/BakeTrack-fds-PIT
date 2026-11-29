document.getElementById("themeBtn")?.addEventListener("click", () => {
  document.body.classList.toggle("dark");
});

function toast(message) {
  const node = document.getElementById("toast");
  if (!node) return;
  node.textContent = message;
  node.classList.add("show");
  setTimeout(() => node.classList.remove("show"), 2600);
}

function filterSales() {
  const query = (document.getElementById("saleSearch")?.value || "").toLowerCase();
  document.querySelectorAll("#salesTable tbody tr").forEach(row => {
    row.style.display = row.innerText.toLowerCase().includes(query) ? "" : "none";
  });
}

let saleItemCounter = 0;

function openSaleForm() {
  const modal = document.getElementById("saleModal");
  if (!modal) return;
  document.getElementById("saleItems").innerHTML = "";
  document.getElementById("customerId").value = "";
  document.getElementById("customerName").value = "";
  document.getElementById("contactNumber").value = "";
  document.getElementById("paymentMethod").value = "Cash";
  addSaleItem();
  toggleCustomerFields();
  modal.classList.add("show");
}

function closeSaleForm() {
  document.getElementById("saleModal")?.classList.remove("show");
}

function addSaleItem() {
  const products = window.BAKEBOSS?.productDetails || [];
  if (!products.length) {
    toast("No products found. Add products using the add-product command.");
    return;
  }
  const row = document.createElement("div");
  row.className = "sale-item";
  const options = products.map(p =>
    `<option value="${p.id}">${escapeHtml(p.name)} — ₱${Number(p.price).toFixed(2)}</option>`
  ).join("");
  row.innerHTML = `
    <label>Product<select class="field product-choice" onchange="updateSaleTotal()">${options}</select></label>
    <label>Quantity<input class="field quantity-choice" type="number" min="1" value="1" onchange="updateSaleTotal()" oninput="updateSaleTotal()"></label>
    <label>Line total<input class="field line-total" value="₱0.00" readonly></label>
    <button class="remove" type="button" title="Remove" onclick="this.parentElement.remove();updateSaleTotal()">×</button>`;
  document.getElementById("saleItems").appendChild(row);
  updateSaleTotal();
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));
}

function updateSaleTotal() {
  let total = 0;
  document.querySelectorAll(".sale-item").forEach(row => {
    const productId = row.querySelector(".product-choice").value;
    const product = window.BAKEBOSS.productDetails.find(p => p.id === productId);
    const quantity = Math.max(0, Number(row.querySelector(".quantity-choice").value || 0));
    const line = (product ? product.price : 0) * quantity;
    row.querySelector(".line-total").value = "₱" + line.toFixed(2);
    total += line;
  });
  document.getElementById("saleTotal").textContent = "₱" + total.toFixed(2);
}

function toggleCustomerFields() {
  const credit = document.getElementById("paymentMethod")?.value === "Credit";
  const customer = document.getElementById("customerId");
  if (credit && customer && !customer.value) {
    document.getElementById("customerName").placeholder = "Select a registered customer for credit";
  } else if (document.getElementById("customerName")) {
    document.getElementById("customerName").placeholder = "Customer name (optional for walk-in)";
  }
}

function fillCustomer() {
  const id = Number(document.getElementById("customerId").value);
  const customer = (window.BAKEBOSS?.customers || []).find(c => c.id === id);
  if (!customer) return;
  document.getElementById("customerName").value = customer.name;
  document.getElementById("contactNumber").value = customer.phone || "";
}

async function submitSale() {
  const items = [...document.querySelectorAll(".sale-item")].map(row => ({
    product_id: row.querySelector(".product-choice").value,
    quantity: Number(row.querySelector(".quantity-choice").value)
  }));
  const payload = {
    order_type: document.getElementById("orderType").value,
    payment_method: document.getElementById("paymentMethod").value,
    customer_id: document.getElementById("customerId").value || null,
    customer_name: document.getElementById("customerName").value,
    contact_number: document.getElementById("contactNumber").value,
    items
  };
  try {
    const response = await fetch("/api/sales", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Unable to save sale.");
    toast("Sale " + result.order_number + " recorded.");
    closeSaleForm();
    setTimeout(() => location.reload(), 700);
  } catch (error) {
    toast(error.message);
  }
}
