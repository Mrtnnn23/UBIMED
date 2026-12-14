// Keep each pharmacy destination, while allowing an explicit starting point.
(() => {
    const input = document.getElementById("puntoPartidaMaps");
    const links = document.querySelectorAll("a[data-directions]");
    if (!input) return;

    function updateOrigins() {
        for (const link of links) {
            const url = new URL(link.href);
            const applied = document.getElementById("origenManual");
            const selected = applied && applied.value && input.value.trim() === applied.value;
            const origin = selected ? link.dataset.origin : input.value.trim() || link.dataset.origin || "";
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

    const button = document.getElementById("buscarDireccion");
    if (!button) return;
    const form = document.getElementById("formFiltros");
    const status = document.getElementById("estadoDireccion");
    const results = document.getElementById("resultadosDireccion");
    const confirmed = document.getElementById("origenManual");
    let generation = 0;

    function applyAddress(address) {
        if (![address.lat, address.lon].every(Number.isFinite)) return;
        input.value = address.label;
        confirmed.value = address.label;
        document.getElementById("lat").value = address.lat;
        document.getElementById("lon").value = address.lon;
        document.getElementById("orden").value = "distancia";
        form.submit();
    }

    async function searchAddress() {
        const query = input.value.trim();
        if (query.length < 5) {
            status.textContent = "Escribe tu dirección, comuna y ciudad antes de buscar.";
            input.focus();
            return;
        }
        const current = ++generation;
        button.disabled = true;
        results.replaceChildren();
        results.hidden = true;
        status.textContent = "Buscando dirección…";
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 12000);
        try {
            const url = new URL(button.dataset.url, window.location.origin);
            url.searchParams.set("q", query);
            const response = await fetch(url, {signal: controller.signal});
            const data = await response.json();
            if (current !== generation) return;
            if (!response.ok) throw new Error(data.error || "No se pudo buscar la dirección.");
            if (!data.resultados.length) {
                status.textContent = "No encontramos esa dirección. Revisa la calle y agrega comuna y ciudad. Puedes seguir usando la ubicación del dispositivo.";
                return;
            }
            status.textContent = "Elige la dirección correcta para actualizar las farmacias cercanas:";
            for (const address of data.resultados) {
                const li = document.createElement("li");
                const choice = document.createElement("button");
                choice.type = "button";
                choice.className = "address-choice";
                choice.textContent = address.label + (address.aproximada ? " · Ubicación aproximada" : "");
                choice.addEventListener("click", () => applyAddress(address));
                li.append(choice);
                results.append(li);
            }
            results.hidden = false;
        } catch (error) {
            if (current === generation) status.textContent = error.name === "AbortError"
                ? "La búsqueda tardó demasiado. Inténtalo de nuevo o usa la ubicación del dispositivo."
                : error.message || "No se pudo buscar la dirección. Inténtalo de nuevo.";
        } finally {
            clearTimeout(timeout);
            if (current === generation) button.disabled = false;
        }
    }

    input.addEventListener("input", () => {
        ++generation;
        button.disabled = false;
        results.replaceChildren();
        results.hidden = true;
        status.textContent = input.value.trim() === confirmed.value
            ? "" : "Dirección sin aplicar: pulsa «Buscar dirección» y elige una coincidencia para actualizar la cercanía.";
    });
    input.addEventListener("keydown", event => {
        if (event.key === "Enter") {
            event.preventDefault();
            if (!button.disabled) searchAddress();
        }
    });
    button.addEventListener("click", searchAddress);
    form.addEventListener("submit", event => {
        if (input.value.trim() && input.value.trim() !== confirmed.value) {
            event.preventDefault();
            if (!button.disabled) searchAddress();
        }
    });
})();
