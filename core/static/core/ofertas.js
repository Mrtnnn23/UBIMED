document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-toggle-offers]").forEach(function (button) {
        button.addEventListener("click", function () {
            const offers = document.getElementById(button.getAttribute("aria-controls"));
            const rows = offers.querySelectorAll(".offer");
            const expanded = button.getAttribute("aria-expanded") === "true";
            rows.forEach(function (row, index) {
                if (index >= 3) row.hidden = expanded;
            });
            button.setAttribute("aria-expanded", String(!expanded));
            button.textContent = expanded
                ? "Mostrar más sucursales (" + (rows.length - 3) + ") ↓"
                : "Mostrar menos sucursales ↑";
        });
    });
});
