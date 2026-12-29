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

  // Password show/hide toggle
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = btn.closest(".input-group")?.querySelector("input");
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      btn.innerHTML = isHidden ? '<i class="bi bi-eye-slash"></i>' : '<i class="bi bi-eye"></i>';
    });
  });

  // Live password strength indicator
  document.querySelectorAll("[data-strength-input]").forEach((input) => {
    const barId = input.getAttribute("data-strength-input");
    const bar = document.getElementById(barId);
    const label = document.getElementById(barId + "Label");
    if (!bar) return;

    input.addEventListener("input", () => {
      const val = input.value || "";
      let score = 0;
      if (val.length >= 8) score++;
      if (/[A-Z]/.test(val)) score++;
      if (/[a-z]/.test(val)) score++;
      if (/\d/.test(val)) score++;
      if (/[^A-Za-z0-9]/.test(val)) score++;

      const pct = score * 20;
      bar.style.width = pct + "%";
      bar.className = "progress-bar";
      if (score <= 2) {
        bar.classList.add("bg-danger");
        if (label) label.textContent = "Weak — include uppercase, lowercase, number, and symbol (8+ chars).";
      } else if (score <= 4) {
        bar.classList.add("bg-warning");
        if (label) label.textContent = "Medium — almost there, add missing character types.";
      } else {
        bar.classList.add("bg-success");
        if (label) label.textContent = "Strong password.";
      }
    });
  });

  // Loading indicator on form submit (prevents accidental double submissions)
  document.querySelectorAll("form[data-loading-form]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type='submit']");
      if (!btn || btn.disabled) return;
      const loadingText = btn.getAttribute("data-loading-text") || "Processing...";
      btn.disabled = true;
      btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>${loadingText}`;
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
