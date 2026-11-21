document.addEventListener("DOMContentLoaded", () => {
  const coarsePointer = window.matchMedia("(hover: none), (pointer: coarse)").matches;
  const mobileViewport = window.matchMedia("(max-width: 820px)").matches;

  if (coarsePointer || mobileViewport) {
    const setInputState = (active) => {
      document.body.classList.toggle("input-active", active);
    };

    document.addEventListener("focusin", (event) => {
      if (event.target instanceof HTMLInputElement ||
          event.target instanceof HTMLTextAreaElement ||
          event.target instanceof HTMLSelectElement) {
        setInputState(true);
      }
    });

    document.addEventListener("focusout", (event) => {
      if (event.target instanceof HTMLInputElement ||
          event.target instanceof HTMLTextAreaElement ||
          event.target instanceof HTMLSelectElement) {
        window.requestAnimationFrame(() => {
          const active = document.activeElement;
          setInputState(
            active instanceof HTMLInputElement ||
            active instanceof HTMLTextAreaElement ||
            active instanceof HTMLSelectElement
          );
        });
      }
    });

    if (window.visualViewport) {
      const updateKeyboardState = () => {
        const keyboardOpen = window.visualViewport.height < window.innerHeight * 0.78;
        document.documentElement.classList.toggle("keyboard-open", keyboardOpen);
      };
      window.visualViewport.addEventListener("resize", updateKeyboardState);
      window.visualViewport.addEventListener("scroll", updateKeyboardState);
      updateKeyboardState();
    }
  }

  const selectAllChat = document.querySelector("#select-all-chat-messages");
  if (selectAllChat) {
    selectAllChat.addEventListener("change", () => {
      document.querySelectorAll('#chat-bulk-delete input[name="message_ids"]').forEach((checkbox) => {
        checkbox.checked = selectAllChat.checked;
      });
    });
  }
  const brandLogo = document.body.dataset.brandLogo;
  if (brandLogo) {
    document.querySelectorAll(".brand-mark").forEach((image) => {
      image.src = brandLogo;
    });
  }

  const adminSidebar = document.querySelector(".admin-sidebar");
  if (adminSidebar) {
    const bottom = adminSidebar.querySelector(".sidebar-bottom");
    const items = [
      ["/admin/schedule", "◷", "جدول الأوقات"],
      ["/admin/chat", "◌", "محادثات المريضات"],
      ["/admin/reviews", "✧", "آراء العميلات"],
    ];
    items.forEach(([href, icon, label]) => {
      if (adminSidebar.querySelector(`a[href="${href}"]`)) return;
      const link = document.createElement("a");
      link.className = "side-link";
      link.href = href;
      if (window.location.pathname === href) link.classList.add("active");
      const glyph = document.createElement("span");
      glyph.textContent = icon;
      link.append(glyph, document.createTextNode(` ${label}`));
      adminSidebar.insertBefore(link, bottom);
    });
  }

  const toggle = document.querySelector(".nav-toggle");
  const links = document.querySelector(".nav-links");
  if (toggle && links) {
    toggle.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      links.classList.toggle("is-open", !open);
    });
    links.querySelectorAll("a").forEach((link) => link.addEventListener("click", () => {
      toggle.setAttribute("aria-expanded", "false");
      links.classList.remove("is-open");
    }));
  }

  const dialog = document.querySelector(".lightbox");
  if (dialog) {
    document.querySelectorAll(".lightbox-trigger").forEach((button) => button.addEventListener("click", () => {
      dialog.querySelector("img").src = button.dataset.full;
      dialog.querySelector("img").alt = button.dataset.caption;
      dialog.querySelector("p").textContent = button.dataset.caption;
      dialog.showModal();
    }));
    dialog.querySelector(".lightbox-close").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  }

  document.querySelectorAll('input[type="file"]').forEach((input) => {
    input.addEventListener("change", () => {
      const name = input.files && input.files[0] ? input.files[0].name : "";
      const label = input.closest("label");
      const filename = label && label.querySelector(".file-name");
      if (filename && name) filename.textContent = name;
    });
  });

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const revealTargets = document.querySelectorAll(
    ".hero-copy, .trust-metrics > div, .process-card, .service-card, .testimonial-card, .article-card, .media-card, .home-explore-grid > a"
  );
  revealTargets.forEach((element, index) => {
    if (!element.hasAttribute("data-reveal")) {
      element.dataset.reveal = element.matches(".service-card, .testimonial-card, .article-card, .media-card")
        ? "scale-in"
        : "fade-up";
    }
    element.style.setProperty("--reveal-delay", `${Math.min(index % 4, 3) * 65}ms`);
  });

  if (reducedMotion) {
    document.querySelectorAll("[data-reveal]").forEach((element) => element.classList.add("is-visible"));
  } else {
    document.body.classList.add("motion-ready");
    const revealObserver = "IntersectionObserver" in window
      ? new IntersectionObserver((entries, observer) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      }, { threshold: 0.12, rootMargin: "0px 0px -35px 0px" })
      : null;
    document.querySelectorAll("[data-reveal]").forEach((element) => {
      if (revealObserver) revealObserver.observe(element);
      else element.classList.add("is-visible");
    });
  }

  const counters = document.querySelectorAll("[data-counter]");
  const showCounter = (element) => {
    if (element.dataset.counted === "true") return;
    element.dataset.counted = "true";
    const target = Number(element.dataset.counter);
    const decimals = Number(element.dataset.decimals || 0);
    if (!Number.isFinite(target)) return;
    if (reducedMotion || !("requestAnimationFrame" in window)) {
      element.textContent = target.toFixed(decimals);
      return;
    }
    const startTime = performance.now();
    const duration = 950;
    const tick = (now) => {
      const progress = Math.max(0, Math.min((now - startTime) / duration, 1));
      const eased = 1 - (1 - progress) ** 3;
      element.textContent = (target * eased).toFixed(decimals);
      if (progress < 1) window.requestAnimationFrame(tick);
    };
    window.requestAnimationFrame(tick);
  };
  if (reducedMotion || !("IntersectionObserver" in window)) {
    counters.forEach(showCounter);
  } else {
    const counterObserver = new IntersectionObserver((entries, observer) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        showCounter(entry.target);
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.65 });
    counters.forEach((counter) => counterObserver.observe(counter));
  }

  document.querySelectorAll("[data-flip-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const card = button.closest("[data-tilt-card]");
      if (!card) return;
      const flipped = card.classList.toggle("is-flipped");
      card.querySelectorAll(".consultant-card-front, .consultant-card-back").forEach((face) => {
        const hidden = face.classList.contains("consultant-card-back") !== flipped;
        face.setAttribute("aria-hidden", String(hidden));
        face.inert = hidden;
      });
      card.querySelectorAll("[data-flip-toggle]").forEach((control) => {
        control.setAttribute("aria-pressed", String(flipped));
      });
    });
  });

  const finePointer = window.matchMedia("(hover: hover) and (pointer: fine) and (min-width: 760px)").matches;
  if (finePointer && !reducedMotion) {
    const attachTilt = (element, maxTilt) => {
      element.addEventListener("pointermove", (event) => {
        if (event.pointerType !== "mouse") return;
        const bounds = element.getBoundingClientRect();
        const x = (event.clientX - bounds.left) / bounds.width;
        const y = (event.clientY - bounds.top) / bounds.height;
        element.style.setProperty("--tilt-x", `${((x - 0.5) * maxTilt * 2).toFixed(2)}deg`);
        element.style.setProperty("--tilt-y", `${((0.5 - y) * maxTilt * 2).toFixed(2)}deg`);
        element.style.setProperty("--shine-x", `${(x * 100).toFixed(1)}%`);
        element.style.setProperty("--shine-y", `${(y * 100).toFixed(1)}%`);
        element.classList.add("is-tilted");
      });
      element.addEventListener("pointerleave", () => {
        element.classList.remove("is-tilted");
        element.style.removeProperty("--tilt-x");
        element.style.removeProperty("--tilt-y");
        element.style.removeProperty("--shine-x");
        element.style.removeProperty("--shine-y");
      });
    };

    document.querySelectorAll(".service-card, .testimonial-card, .article-card, [data-tilt-card]").forEach((card) => {
      attachTilt(card, card.matches("[data-tilt-card]") ? 6 : 5);
    });

    document.querySelectorAll("[data-serum-stage]").forEach((stage) => {
      stage.addEventListener("pointermove", (event) => {
        if (event.pointerType !== "mouse") return;
        const bounds = stage.getBoundingClientRect();
        const x = (event.clientX - bounds.left) / bounds.width;
        const y = (event.clientY - bounds.top) / bounds.height;
        stage.style.setProperty("--stage-tilt-x", `${((x - 0.5) * 10).toFixed(2)}deg`);
        stage.style.setProperty("--stage-tilt-y", `${((0.5 - y) * 8).toFixed(2)}deg`);
      });
      stage.addEventListener("pointerleave", () => {
        stage.style.removeProperty("--stage-tilt-x");
        stage.style.removeProperty("--stage-tilt-y");
      });
    });
  }
});
