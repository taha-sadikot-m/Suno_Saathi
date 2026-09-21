const CAPTION_SIZE_CLASSES = {
  small: "text-cap-small",
  medium: "text-cap-medium",
  large: "text-cap-large",
  extra_large: "text-cap-xl",
};

const ALL_CAPTION_SIZE_CLASSES = Object.values(CAPTION_SIZE_CLASSES);

function checkedValue(name) {
  return document.querySelector(`input[name="${name}"]:checked`);
}

/* Copy to clipboard --------------------------------------------------- */
function initCopyButtons() {
  document.querySelectorAll("[data-copy-target]").forEach((button) => {
    button.addEventListener("click", async () => {
      const field = document.querySelector(button.getAttribute("data-copy-target"));
      if (!field) return;

      try {
        await navigator.clipboard.writeText(field.value);
      } catch (_err) {
        field.select();
        document.execCommand("copy");
      }

      const label = button.querySelector("[data-copy-label]") || button;
      const original = label.textContent;
      label.textContent = "Copied";
      window.setTimeout(() => {
        label.textContent = original;
      }, 1800);
    });
  });
}

/* Onboarding wizard --------------------------------------------------- */
function initOnboarding() {
  const wizard = document.querySelector("[data-onboarding]");
  if (!wizard) return;

  const panels = [...wizard.querySelectorAll("[data-step-panel]")];
  const bars = [...wizard.querySelectorAll("[data-step-bar]")];
  const counter = wizard.querySelector("[data-step-current]");
  const progress = wizard.querySelector("[data-step-progress]");
  const announcement = wizard.querySelector("[data-step-announcement]");
  const preview = document.querySelector("[data-room-preview]");
  let step = 0;

  const selected = (name) => wizard.querySelector(`input[name="${name}"]:checked`);

  const fillReview = () => {
    wizard.querySelectorAll("[data-review]").forEach((slot) => {
      const input = selected(slot.getAttribute("data-review"));
      slot.textContent = input ? input.dataset.label || input.value : "—";
    });
  };

  const setText = (selector, text) => {
    const node = preview?.querySelector(selector);
    if (node) node.textContent = text;
  };

  const updateRoomPreview = () => {
    if (!preview) return;

    const hearing = selected("hearing_status")?.value || "hearing";
    const speaking = selected("speaking_ability")?.value || "can_speak";
    const language = selected("preferred_language")?.value || "en";
    const sizeLabel = selected("caption_font_size")?.dataset.label || "Large";
    const positionLabel = selected("caption_position")?.dataset.label || "Bottom";

    const audio = preview.querySelector("[data-preview-audio]");
    const volume = preview.querySelector("[data-preview-volume]");
    const mic = preview.querySelector("[data-preview-mic]");
    const composer = preview.querySelector("[data-preview-composer]");
    const captionStage = preview.querySelector("[data-preview-caption-stage]");

    const captionsProminent =
      hearing === "deaf" || hearing === "hard_of_hearing" || speaking === "cannot_speak";
    audio?.classList.toggle("hidden", hearing === "deaf");
    volume?.classList.toggle("hidden", hearing === "deaf");
    mic?.classList.toggle("hidden", speaking === "cannot_speak");
    composer?.classList.toggle("hidden", speaking !== "cannot_speak");
    captionStage?.classList.toggle("opacity-80", !captionsProminent);

    if (language === "gu") {
      setText("[data-preview-language-pair]", "EN → GU");
      setText("[data-preview-primary]", "Hello, can you hear me?");
      setText("[data-preview-translation]", "નમસ્તે, શું તમે મને સાંભળી શકો છો?");
    } else if (language === "hi") {
      setText("[data-preview-language-pair]", "EN → HI");
      setText("[data-preview-primary]", "Hello, can you hear me?");
      setText("[data-preview-translation]", "नमस्ते, क्या आप मुझे सुन सकते हैं?");
    } else {
      setText("[data-preview-language-pair]", "HI → EN");
      setText("[data-preview-primary]", "Namaste, aap mujhe sun sakte hain?");
      setText("[data-preview-translation]", "Hello, can you hear me?");
    }

    const stageCopy = [
      hearing === "deaf"
        ? ["Captions become the call", "Audio controls step away so the conversation is easier to read."]
        : hearing === "hard_of_hearing"
          ? ["Captions stay prominent", "Readable captions lead while the volume control remains nearby."]
          : ["Audio first, captions ready", "Captions stay compact while audio controls remain available."],
      speaking === "cannot_speak"
        ? ["Type and the room speaks", "A type-to-speak composer remains on screen throughout the call."]
        : ["Speak naturally", "Your microphone stays ready and captions follow the conversation."],
      language === "gu"
        ? ["English arrives in Gujarati", "Incoming speech is translated into the language you selected."]
        : language === "hi"
        ? ["English arrives in Hindi", "Incoming speech is translated into the language you selected."]
        : ["Hindi and Gujarati arrive in English", "Incoming speech is translated into the language you selected."],
      [`${sizeLabel} captions at the ${positionLabel.toLowerCase()}`, "Size and position update directly inside the room."],
      ["Your accessible room is ready", "This combined setup loads automatically whenever you join a call."],
    ];

    const stageNames = ["Hearing", "Speaking", "Language", "Captions", "Review"];
    setText("[data-preview-title]", stageCopy[step][0]);
    setText("[data-preview-note]", stageCopy[step][1]);
    setText("[data-preview-step]", stageNames[step]);
    setText(
      "[data-preview-explanation]",
      step === panels.length - 1
        ? "This is the room your choices created. You can change any setting later."
        : "Choose an option to see exactly how this part of the room responds."
    );

    fillReview();
  };

  const show = (index, moveFocus = true) => {
    step = Math.max(0, Math.min(index, panels.length - 1));

    panels.forEach((panel, i) => panel.classList.toggle("hidden", i !== step));
    bars.forEach((bar, i) => {
      bar.classList.toggle("bg-ink", i <= step);
      bar.classList.toggle("bg-surface-strong", i > step);
    });

    const current = step + 1;
    if (counter) counter.textContent = String(current);
    progress?.setAttribute("aria-valuenow", String(current));
    progress?.setAttribute("aria-valuetext", `Step ${current} of ${panels.length}`);
    if (announcement) {
      announcement.textContent = `Step ${current} of ${panels.length}: ${panels[step].querySelector("h1")?.textContent || ""}`;
    }
    updateRoomPreview();

    if (moveFocus) {
      panels[step].querySelector("h1")?.focus({ preventScroll: true });
      document.getElementById("main")?.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
        block: "start",
      });
    }
  };

  wizard.querySelectorAll("[data-next-step]").forEach((btn) =>
    btn.addEventListener("click", () => show(step + 1, true))
  );
  wizard.querySelectorAll("[data-prev-step]").forEach((btn) =>
    btn.addEventListener("click", () => show(step - 1, true))
  );
  wizard.querySelectorAll("input[type='radio']").forEach((input) =>
    input.addEventListener("change", updateRoomPreview)
  );

  show(0, false);
}

/* Caption preview (onboarding + settings) ----------------------------- */
function initCaptionPreview() {
  const previews = [...document.querySelectorAll("[data-caption-preview]")];
  if (!previews.length) return;

  const apply = () => {
    const size = checkedValue("caption_font_size")?.value || "large";
    const position = checkedValue("caption_position")?.value || "bottom";
    const sizeClass = CAPTION_SIZE_CLASSES[size] || CAPTION_SIZE_CLASSES.large;

    previews.forEach((preview) => {
      preview.classList.toggle("justify-start", position === "top");
      preview.classList.toggle("justify-end", position !== "top");

      const text = preview.querySelector("[data-caption-preview-text]");
      if (!text) return;
      text.classList.remove(...ALL_CAPTION_SIZE_CLASSES);
      text.classList.add(sizeClass);
    });
  };

  document
    .querySelectorAll("input[name='caption_font_size'], input[name='caption_position']")
    .forEach((input) => input.addEventListener("change", apply));

  apply();
}

/* Call: caption visibility toggle ------------------------------------- */
function initCaptionToggle() {
  const toggle = document.querySelector("[data-caption-toggle]");
  const region = document.getElementById("caption-region");
  if (!toggle || !region) return;

  const label = toggle.querySelector("[data-caption-toggle-label]") || toggle;

  toggle.addEventListener("click", () => {
    const nowHidden = region.classList.toggle("hidden");
    toggle.setAttribute("aria-expanded", String(!nowHidden));
    label.textContent = nowHidden ? "Show captions" : "Hide captions";
    if (!nowHidden) scrollStageToEnd();
  });
}

/* Call: mute ---------------------------------------------------------- */
function initMuteToggle() {
  const button = document.querySelector("[data-mute-toggle]");
  if (!button) return;

  button.addEventListener("click", () => {
    const muted = button.getAttribute("aria-pressed") === "true";
    const next = !muted;
    button.setAttribute("aria-pressed", String(next));
    button.setAttribute("aria-label", next ? "Unmute microphone" : "Mute microphone");
    button.classList.toggle("bg-white", next);
    button.classList.toggle("text-ink", next);
  });
}

/* Call: elapsed timer ------------------------------------------------- */
function initCallTimer() {
  const output = document.querySelector("[data-call-timer]");
  if (!output) return;

  let seconds = 0;
  const tick = () => {
    seconds += 1;
    const mm = String(Math.floor(seconds / 60)).padStart(2, "0");
    const ss = String(seconds % 60).padStart(2, "0");
    output.textContent = `${mm}:${ss}`;
  };

  window.setInterval(tick, 1000);
}

/* Call: caption stage ------------------------------------------------- */
function scrollStageToEnd() {
  const stage = document.querySelector("[data-caption-stage]");
  if (stage) stage.scrollTop = stage.scrollHeight;
}

/* Call: type to speak ------------------------------------------------- */
function initComposer() {
  const form = document.querySelector("[data-tts-form]");
  if (!form) return;

  const input = form.querySelector("[data-tts-input]");
  const counter = form.querySelector("[data-tts-count]");
  const statuses = [...document.querySelectorAll("[data-tts-status]")];
  const stage = document.querySelector("[data-caption-stage]");

  const setStatus = (text) => {
    statuses.forEach((node) => {
      node.textContent = text;
    });
  };

  input?.addEventListener("input", () => {
    if (counter) counter.textContent = String(input.value.length);
  });

  input?.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = (input?.value || "").trim();
    if (!text) return;

    setStatus("Speaking…");

    if (stage) {
      const now = new Date();
      const time = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;

      const article = document.createElement("article");
      article.className = "border-l-2 border-white/15 pl-4";

      // Mirrors the own-speaker markup in partials/caption_stage.html.
      const meta = document.createElement("p");
      meta.className = "text-body-md text-white/55";
      meta.textContent = `You · typed · ${time}`;

      const line = document.createElement("p");
      line.className = "mt-1 text-title-md text-white/70";
      line.textContent = text;

      article.append(meta, line);
      stage.append(article);
      scrollStageToEnd();
    }

    if (input) {
      input.value = "";
      if (counter) counter.textContent = "0";
      input.focus();
    }

    window.setTimeout(() => {
      setStatus("Message spoken");
      window.setTimeout(() => setStatus(""), 2200);
    }, 900);
  });
}

/* Transcript: search, filter, translations ---------------------------- */
function initTranscript() {
  const list = document.querySelector("[data-transcript-list]");
  if (!list) return;

  const rows = [...list.querySelectorAll("li")];
  const filters = [...document.querySelectorAll("[data-transcript-filter]")];
  const search = document.querySelector("[data-transcript-search]");
  const translationToggle = document.querySelector("[data-translation-toggle]");
  const emptyNote = document.querySelector("[data-transcript-empty]");
  let activeFilter = "all";

  const apply = () => {
    const term = (search?.value || "").trim().toLowerCase();
    let visible = 0;

    rows.forEach((row) => {
      const matchesKind = activeFilter === "all" || row.dataset.kind === activeFilter;
      const matchesTerm = !term || row.textContent.toLowerCase().includes(term);
      const show = matchesKind && matchesTerm;
      row.classList.toggle("hidden", !show);
      if (show) visible += 1;
    });

    emptyNote?.classList.toggle("hidden", visible > 0);
  };

  filters.forEach((button) => {
    button.addEventListener("click", () => {
      activeFilter = button.getAttribute("data-transcript-filter");
      filters.forEach((other) =>
        other.setAttribute("aria-pressed", String(other === button))
      );
      apply();
    });
  });

  search?.addEventListener("input", apply);

  translationToggle?.addEventListener("change", () => {
    const show = translationToggle.checked;
    list.querySelectorAll("[data-translation]").forEach((node) => {
      node.classList.toggle("hidden", !show);
    });
  });

  apply();
}

/* Waiting room: move the host into the room when the guest claims the link. */
function initWaitingRoom() {
  const waiting = document.querySelector("[data-waiting-room]");
  if (!waiting) return;
  const statusUrl = waiting.getAttribute("data-status-url");
  const label = waiting.querySelector("[data-waiting-label]");
  let failures = 0;

  const check = async () => {
    try {
      const response = await fetch(statusUrl, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error(`status ${response.status}`);
      const state = await response.json();
      failures = 0;
      if (state.guest_joined && state.active_url) {
        if (label) label.textContent = "Guest joined — opening call…";
        window.location.assign(state.active_url);
      }
    } catch (_error) {
      failures += 1;
      if (failures >= 3 && label) {
        label.textContent = "Connection interrupted — retrying…";
      }
    }
  };

  check();
  window.setInterval(check, 2500);
}

/* Landing: reveal sections on scroll ---------------------------------- */
function initScrollReveal() {
  const targets = [...document.querySelectorAll("[data-reveal]")];
  if (!targets.length) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  if (!("IntersectionObserver" in window)) return;

  // The hidden state is scoped to this attribute so the page stays readable
  // when this script never runs.
  document.documentElement.setAttribute("data-reveal-ready", "");

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-revealed");
        observer.unobserve(entry.target);
      });
    },
    { rootMargin: "0px 0px -10% 0px", threshold: 0.08 }
  );

  targets.forEach((target) => observer.observe(target));
}

document.addEventListener("DOMContentLoaded", () => {
  initCopyButtons();
  initScrollReveal();
  initOnboarding();
  initCaptionPreview();
  initTranscript();
  initWaitingRoom();
  if (!document.getElementById("call-config")) {
    initCaptionToggle();
    initMuteToggle();
    initCallTimer();
    initComposer();
    scrollStageToEnd();
  }
});
