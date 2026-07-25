document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".alert").forEach((el) => setTimeout(() => el.remove(), 4500));

  document.querySelector("#menuToggle")?.addEventListener("click", () => {
    document.querySelector("#sidebar")?.classList.toggle("open");
  });

  initGpsButton();
  initAuditClicks();
  registerServiceWorker();
});

function initGpsButton() {
  const button = document.querySelector("#gpsButton");
  const output = document.querySelector("#gpsOutput");
  if (!button || !output) return;

  button.addEventListener("click", () => {
    if (!navigator.geolocation) {
      output.textContent = "Geolocalização indisponível neste navegador.";
      return;
    }

    output.textContent = "Solicitando localização...";
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const { latitude, longitude, accuracy } = position.coords;
        output.textContent = `Lat ${latitude.toFixed(5)}, long ${longitude.toFixed(5)}, precisão ${Math.round(accuracy)} m.`;
      },
      (error) => {
        const messages = {
          1: "Permissão de localização negada.",
          2: "Não foi possível determinar sua localização.",
          3: "A solicitação de localização expirou.",
        };
        output.textContent = messages[error.code] || "Erro ao obter localização.";
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 },
    );
  });
}

function initAuditClicks() {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
  if (!csrf) return;

  document.addEventListener("click", (event) => {
    const target = event.target.closest("button, a, [data-audit-click]");
    if (!target || target.closest(".animated-tabbar")) return;

    const label = (
      target.getAttribute("data-audit-label")
      || target.getAttribute("aria-label")
      || target.getAttribute("title")
      || target.textContent
      || target.href
      || "Clique"
    ).trim().replace(/\s+/g, " ").slice(0, 180);

    const payload = {
      csrf_token: csrf,
      label,
      tag: target.tagName,
      href: target.href || "",
      page: window.location.pathname,
      module: window.location.pathname.split("/").filter(Boolean)[0] || "dashboard",
    };

    if (navigator.sendBeacon) {
      const form = new FormData();
      Object.entries(payload).forEach(([key, value]) => form.append(key, value));
      navigator.sendBeacon("/admin/auditoria/clique", form);
      return;
    }

    fetch("/admin/auditoria/clique", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRFToken": csrf},
      body: JSON.stringify(payload),
      keepalive: true,
    }).catch(() => {});
  }, { capture: true });
}

function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) return;

  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js").catch(() => {});
  });
}
