function peso(value) {
  return "₱" + Number(value || 0).toFixed(2);
}
function openSaleForm() {
  const modal = document.getElementById("saleModal");
  if (!modal) return;
  modal.classList.add("show");
  document.getElementById("saleItems").innerHTML = "";
  addSaleItem();
  toggleCustomerFields();
}
function closeSaleForm() {
  document.getElementById("saleModal")?.classList.remove("show");
}
function addSaleItem() {
  const host = document.getElementById("saleItems");
  if (!host || !window.BAKEBOSS) return;
  const row = document.createElement("div");
  row.className = "sale-item";
  const options = window.BAKEBOSS.productDetails.map(p =>
    `<option value="${String(p.id).replaceAll('"', '&quot;')}">${p.name} · ${peso(p.price)}</option>`
  ).join("");
  row.innerHTML = `<label>Product<select class="field sale-product">${options}</select></label>
    <label>Qty<input class="field sale-quantity" type="number" min="1" value="1"></label>
    <label>Price<input class="field sale-price" type="text" readonly></label>
    <button class="remove" type="button" aria-label="Remove product">×</button>`;
  host.appendChild(row);
  row.querySelector(".sale-product").addEventListener("change", updateSaleTotal);
  row.querySelector(".sale-quantity").addEventListener("input", updateSaleTotal);
  row.querySelector(".remove").addEventListener("click", () => { row.remove(); updateSaleTotal(); });
  updateSaleTotal();
}
function updateSaleTotal() {
  let total = 0;
  document.querySelectorAll(".sale-item").forEach(row => {
    const product = window.BAKEBOSS.productDetails.find(p => String(p.id) === row.querySelector(".sale-product").value);
    const qty = Math.max(1, Number(row.querySelector(".sale-quantity").value || 1));
    const price = product ? Number(product.price) : 0;
    row.querySelector(".sale-price").value = peso(price);
    total += price * qty;
  });
  const output = document.getElementById("saleTotal");
  if (output) output.textContent = peso(total);
}
function fillCustomer() {
  const id = document.getElementById("customerId")?.value;
  const customer = (window.BAKEBOSS?.customers || []).find(c => String(c.id) === String(id));
  if (customer) {
    document.getElementById("customerName").value = customer.name;
    document.getElementById("contactNumber").value = customer.phone || "";
  }
}
function toggleCustomerFields() {
  const credit = document.getElementById("paymentMethod")?.value === "Credit";
  const customer = document.getElementById("customerId");
  if (customer) customer.required = credit;
}
async function submitSale() {
  const rows = [...document.querySelectorAll(".sale-item")];
  const items = rows.map(row => ({
    product_id: row.querySelector(".sale-product").value,
    quantity: Number(row.querySelector(".sale-quantity").value)
  }));
  if (!items.length || items.some(x => !x.product_id || !Number.isInteger(x.quantity) || x.quantity < 1)) {
    alert("Add at least one product and enter valid quantities.");
    return;
  }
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
    if (!response.ok) throw new Error(result.error || "Could not save sale.");
    alert("Sale saved: " + result.order_number);
    location.reload();
  } catch (error) {
    alert(error.message);
  }
}
function filterSales() {
  const q = (document.getElementById("saleSearch")?.value || "").toLowerCase();
  document.querySelectorAll("#salesTable tbody tr").forEach(row => {
    row.style.display = row.innerText.toLowerCase().includes(q) ? "" : "none";
  });
}
