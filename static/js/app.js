// Journal entry form: add line rows and show live debit/credit totals.
document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("[data-journal-form]");
  if (!form) return;

  const prefix = form.dataset.prefix;
  const totalForms = form.querySelector(`#id_${prefix}-TOTAL_FORMS`);
  const body = form.querySelector("#line-rows");
  const template = form.querySelector("#empty-line");
  const fmt = (n) => n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function recalc() {
    let dr = 0, cr = 0;
    body.querySelectorAll("tr").forEach((row) => {
      const del = row.querySelector('input[name$="-DELETE"]');
      if (del && del.checked) return;
      dr += parseFloat(row.querySelector(".js-debit")?.value) || 0;
      cr += parseFloat(row.querySelector(".js-credit")?.value) || 0;
    });
    form.querySelector("#total-dr").textContent = fmt(dr);
    form.querySelector("#total-cr").textContent = fmt(cr);
    const diff = Math.round((dr - cr) * 100) / 100;
    const state = form.querySelector("#balance-state");
    if (diff === 0 && dr > 0) {
      state.textContent = "Balanced";
      state.className = "state ok";
    } else {
      state.textContent = "Difference " + fmt(Math.abs(diff));
      state.className = "state bad";
    }
  }

  // Typing in debit clears credit on the same line, and vice versa.
  body.addEventListener("input", (e) => {
    const row = e.target.closest("tr");
    if (e.target.classList.contains("js-debit") && e.target.value) row.querySelector(".js-credit").value = "";
    if (e.target.classList.contains("js-credit") && e.target.value) row.querySelector(".js-debit").value = "";
    recalc();
  });
  body.addEventListener("change", recalc);

  form.querySelector("#add-line").addEventListener("click", () => {
    const index = parseInt(totalForms.value, 10);
    const html = template.innerHTML.replace(/__prefix__/g, index);
    body.insertAdjacentHTML("beforeend", html);
    totalForms.value = index + 1;
  });

  recalc();
});
