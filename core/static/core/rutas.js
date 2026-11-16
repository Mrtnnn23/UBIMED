// Keep each pharmacy destination, while allowing an explicit starting point.
(() => {
    const input = document.getElementById("puntoPartidaMaps");
    const links = document.querySelectorAll("a[data-directions]");
    if (!input) return;

    function updateOrigins() {
        for (const link of links) {
            const url = new URL(link.href);
            const origin = input.value.trim() || link.dataset.origin || "";
            if (origin) {
                url.searchParams.set("origin", origin);
            } else {
                url.searchParams.delete("origin");
            }
            link.href = url.toString();
        }
    }

    input.addEventListener("input", updateOrigins);
    window.addEventListener("pageshow", updateOrigins);
    updateOrigins();
})();
