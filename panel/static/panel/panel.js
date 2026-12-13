const passwordToggle = document.querySelector("[data-password-toggle]");
const copyInspectionLink = document.querySelector("[data-copy-inspection-link]");

if (copyInspectionLink) {
  const url = document.getElementById("inspection-url");
  const feedback = document.querySelector("[data-copy-feedback]");
  copyInspectionLink.hidden = false;
  copyInspectionLink.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(url.value);
      feedback.textContent = "Link skopiowany.";
    } catch {
      url.focus();
      url.select();
      feedback.textContent = "Skopiuj zaznaczony link.";
    }
    feedback.hidden = false;
  });
}

if (passwordToggle) {
  const password = document.getElementById(passwordToggle.getAttribute("aria-controls"));
  passwordToggle.hidden = false;
  passwordToggle.addEventListener("click", () => {
    const reveal = password.type === "password";
    password.type = reveal ? "text" : "password";
    passwordToggle.textContent = reveal ? "Ukryj" : "Pokaż";
    passwordToggle.setAttribute("aria-label", reveal ? "Ukryj hasło" : "Pokaż hasło");
  });
}

const dateBasis = document.querySelector("[data-date-basis]");
const dateBasisIndicator = dateBasis?.querySelector(".date-basis-indicator");

if (dateBasisIndicator?.getAnimations) {
  const currentBasis = dateBasis.dataset.dateBasis;
  let pendingClick;

  dateBasis.addEventListener("click", (event) => {
    const link = event.target.closest("a[data-basis]");
    if (!link || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (link.dataset.basis === currentBasis && !pendingClick) return;

    event.preventDefault();
    pendingClick = event;
    dateBasis.dataset.dateBasis = link.dataset.basis;

    const animations = dateBasisIndicator.getAnimations();
    Promise.allSettled(animations.map((animation) => animation.finished)).then(() => {
      if (pendingClick !== event) return;
      pendingClick = undefined;
      if (link.dataset.basis !== currentBasis) window.location.assign(link.href);
    });
  });

  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    pendingClick = undefined;
    dateBasis.dataset.dateBasis = currentBasis;
  });
}
