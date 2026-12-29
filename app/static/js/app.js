/* ResolveIT — General UI Interactions */

document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar drawer toggle
  const sidebar = document.getElementById("appSidebar");
  const toggleBtn = document.getElementById("sidebarToggle");
  const backdrop = document.getElementById("sidebarBackdrop");

  const closeSidebar = () => {
    sidebar?.classList.remove("open");
    backdrop?.classList.remove("show");
  };

  toggleBtn?.addEventListener("click", () => {
    sidebar?.classList.toggle("open");
    backdrop?.classList.toggle("show");
  });
  backdrop?.addEventListener("click", closeSidebar);

  // Copy ticket ID to clipboard
  document.querySelectorAll("[data-copy-ticket]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const value = btn.getAttribute("data-copy-ticket");
      if (!value) return;
      try {
        await navigator.clipboard.writeText(value);
        const original = btn.innerHTML;
        btn.innerHTML = '<i class="bi bi-check2 me-1"></i>Copied';
        setTimeout(() => {
          btn.innerHTML = original;
        }, 1600);
      } catch {
        window.prompt("Copy Ticket ID:", value);
      }
    });
  });

  // Confirmation dialogs for destructive POST actions
  document.querySelectorAll("[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      const message = form.getAttribute("data-confirm") || "Are you sure?";
      if (!window.confirm(message)) {
        e.preventDefault();
      }
    });
  });

  // Auto-dismiss non-danger flash alerts after 5 seconds
  document.querySelectorAll(".alert-dismissible[data-autohide='true']").forEach((alertEl) => {
    setTimeout(() => {
      const instance = bootstrap.Alert.getOrCreateInstance(alertEl);
      instance.close();
    }, 5000);
  });
});
