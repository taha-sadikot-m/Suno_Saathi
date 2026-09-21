import {
  ConnectionState,
  Room,
  RoomEvent,
  Track,
} from "livekit-client";

const configNode = document.getElementById("call-config");

if (configNode) {
  const config = JSON.parse(configNode.textContent);
  const encoder = new TextEncoder();
  const decoder = new TextDecoder();
  const room = new Room({ adaptiveStream: true, dynacast: true });
  const audioContainer = document.createElement("div");
  audioContainer.id = "remote-audio";
  audioContainer.hidden = true;
  document.body.append(audioContainer);

  const captionStage = document.querySelector("[data-caption-stage]");
  const connectionLabel = document.querySelector("[data-call-state-label]");
  const composer = document.querySelector("[data-tts-form]");
  const composerInput = composer?.querySelector("[data-tts-input]");
  const composerCount = composer?.querySelector("[data-tts-count]");
  const statusRegions = [...document.querySelectorAll("[data-tts-status]")];
  const muteButton = document.querySelector("[data-mute-toggle]");
  const captionToggle = document.querySelector("[data-caption-toggle]");
  const captionRegion = document.getElementById("caption-region");
  const endForm = document.querySelector("[data-end-call-form]");
  const volume = document.querySelector("input[aria-label='Call volume']");
  let connectedAt = null;
  let timerId = null;

  function setConnectionState(text, isError = false) {
    if (connectionLabel) connectionLabel.textContent = text;
    document.body.dataset.connectionState = text.toLowerCase().replaceAll(" ", "-");
    if (isError) {
      statusRegions.forEach((node) => {
        node.textContent = text;
      });
    }
  }

  function setTypedStatus(text) {
    statusRegions.forEach((node) => {
      node.textContent = text;
    });
  }

  function presenceCard(identity) {
    return document.querySelector(`[data-participant="${identity}"]`);
  }

  function setPresence(identity, connected) {
    const state = presenceCard(identity)?.querySelector("[data-presence-state]");
    if (state) state.textContent = connected ? "connected" : "waiting to join";
  }

  function setSpeaking(identity, speaking) {
    const card = presenceCard(identity);
    if (!card) return;
    card.querySelector("[data-presence-idle]")?.classList.toggle("hidden", speaking);
    const active = card.querySelector("[data-presence-speaking]");
    active?.classList.toggle("hidden", !speaking);
    active?.classList.toggle("flex", speaking);
    const avatar = card.querySelector("[data-presence-avatar]");
    ["ring-2", "ring-success-border", "ring-offset-2", "ring-offset-surface-dark"].forEach(
      (token) => avatar?.classList.toggle(token, speaking),
    );
  }

  function syncPresence() {
    setPresence(config.currentUserId, room.state === ConnectionState.Connected);
    const remote = new Set([...room.remoteParticipants.values()].map((p) => p.identity));
    (config.participants || [])
      .filter((person) => !person.is_self)
      .forEach((person) => setPresence(person.id, remote.has(person.id)));
  }

  async function redirectIfEnded() {
    try {
      const response = await fetch(config.statusUrl, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) return;
      const state = await response.json();
      if (state.status === "ended" || state.status === "cancelled") {
        window.location.assign(config.endedUrl);
      }
    } catch {
      // The reconnect UI remains visible while status checks are unavailable.
    }
  }

  function scrollCaptions() {
    if (captionStage) captionStage.scrollTop = captionStage.scrollHeight;
  }

  function captionArticle(packet) {
    const id = `caption-${packet.eventId || crypto.randomUUID()}`;
    let article = document.getElementById(id);
    if (!article) {
      article = document.createElement("article");
      article.id = id;
      article.dataset.captionEvent = packet.eventId || "";

      const meta = document.createElement("p");
      meta.className = "text-body-md text-white/55";
      const time = new Date(packet.occurredAt || Date.now()).toLocaleTimeString(
        [],
        { hour: "2-digit", minute: "2-digit" },
      );
      meta.textContent = `${packet.speakerName || "Participant"} · ${time}`;

      const line = document.createElement("p");
      line.className = `${captionSizeClass(config.captionSize)} mt-2 text-white`;
      line.dataset.captionText = "";

      const original = document.createElement("p");
      original.className = "mt-2 text-body-md text-white/55";
      original.dataset.captionOriginal = "";

      article.append(meta, line, original);
      captionStage?.append(article);
    }

    const line = article.querySelector("[data-caption-text]");
    const original = article.querySelector("[data-caption-original]");
    line.textContent = packet.text || "";
    line.classList.toggle("text-white/60", packet.isFinal === false);
    line.classList.toggle("text-white", packet.isFinal !== false);
    original.textContent =
      packet.originalText && packet.originalText !== packet.text
        ? packet.originalText
        : "";
    scrollCaptions();
  }

  function captionSizeClass(value) {
    return {
      small: "text-cap-small",
      medium: "text-cap-medium",
      large: "text-cap-large",
      extra_large: "text-cap-xl",
    }[value] || "text-cap-large";
  }

  function applyCaptionSize(value) {
    config.captionSize = value;
    document
      .querySelectorAll("[data-caption-stage] [data-caption-text]")
      .forEach((line) => {
        line.classList.remove(
          "text-cap-small",
          "text-cap-medium",
          "text-cap-large",
          "text-cap-xl",
        );
        line.classList.add(captionSizeClass(value));
      });
    document.querySelectorAll("[data-caption-size]").forEach((button) => {
      const active = button.dataset.captionSize === value;
      button.setAttribute("aria-current", String(active));
      button.classList.toggle("bg-white", active);
      button.classList.toggle("text-ink", active);
    });
  }

  function applyCaptionPosition(value) {
    config.captionPosition = value;
    const wrapper = captionRegion?.parentElement;
    wrapper?.classList.toggle("justify-start", value === "top");
    wrapper?.classList.toggle("justify-end", value !== "top");
    document.querySelectorAll("[data-caption-position]").forEach((button) => {
      const active = button.dataset.captionPosition === value;
      button.setAttribute("aria-current", String(active));
      button.classList.toggle("bg-white", active);
      button.classList.toggle("text-ink", active);
    });
  }

  function startTimer() {
    connectedAt = connectedAt || Date.now();
    const output = document.querySelector("[data-call-timer]");
    if (!output || timerId) return;
    timerId = window.setInterval(() => {
      const total = Math.floor((Date.now() - connectedAt) / 1000);
      output.textContent = `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
    }, 1000);
  }

  room
    .on(RoomEvent.ConnectionStateChanged, (state) => {
      if (state === ConnectionState.Connected) {
        setConnectionState("Connected");
        startTimer();
        syncPresence();
      } else if (state === ConnectionState.Reconnecting) {
        setConnectionState("Reconnecting…");
      } else if (state === ConnectionState.Disconnected) {
        setConnectionState("Disconnected", true);
        redirectIfEnded();
      } else {
        setConnectionState("Connecting…");
      }
    })
    .on(RoomEvent.ParticipantConnected, (participant) => {
      setPresence(participant.identity, true);
    })
    .on(RoomEvent.ParticipantDisconnected, (participant) => {
      setPresence(participant.identity, false);
      setSpeaking(participant.identity, false);
    })
    .on(RoomEvent.ActiveSpeakersChanged, (speakers) => {
      const loud = new Set(speakers.map((speaker) => speaker.identity));
      (config.participants || []).forEach((person) =>
        setSpeaking(person.id, loud.has(person.id)),
      );
    })
    .on(RoomEvent.TrackSubscribed, (track) => {
      if (track.kind !== Track.Kind.Audio) return;
      if (
        track.name?.startsWith("tts:") &&
        track.name !== `tts:${config.currentUserId}`
      ) {
        return;
      }
      const element = track.attach();
      element.autoplay = true;
      if (volume) element.volume = Number(volume.value) / 100;
      audioContainer.append(element);
      room.startAudio().catch(() => {
        setConnectionState("Tap a call control to enable audio");
      });
    })
    .on(RoomEvent.TrackUnsubscribed, (track) => {
      track.detach().forEach((element) => element.remove());
    })
    .on(RoomEvent.DataReceived, (payload, _participant, _kind, topic) => {
      let packet;
      try {
        packet = JSON.parse(decoder.decode(payload));
      } catch {
        return;
      }
      if (packet.version !== 1 || packet.callId !== config.callId) return;
      if (topic === "caption") captionArticle(packet);
      if (topic === "typed_status") setTypedStatus(packet.message || "");
      if (topic === "call_control" && packet.action === "ended") {
        window.location.assign(packet.redirectUrl);
      }
    })
    .on(RoomEvent.MediaDevicesError, () => {
      setConnectionState(
        "Microphone access is blocked. Allow it in your browser settings.",
        true,
      );
    });

  async function connect() {
    try {
      setConnectionState("Connecting…");
      await room.connect(config.livekitUrl, config.token, {
        autoSubscribe: true,
      });
      await room.localParticipant.setMicrophoneEnabled(true);
    } catch (error) {
      console.error("Unable to connect to call", error);
      setConnectionState(
        "Unable to connect. Check your microphone and connection, then reload.",
        true,
      );
    }
  }

  muteButton?.addEventListener("click", async () => {
    const enabled = room.localParticipant.isMicrophoneEnabled;
    await room.localParticipant.setMicrophoneEnabled(!enabled);
    const muted = enabled;
    muteButton.setAttribute("aria-pressed", String(muted));
    muteButton.setAttribute(
      "aria-label",
      muted ? "Unmute microphone" : "Mute microphone",
    );
  });

  volume?.addEventListener("input", () => {
    audioContainer.querySelectorAll("audio").forEach((element) => {
      element.volume = Number(volume.value) / 100;
    });
  });

  captionToggle?.addEventListener("click", () => {
    const hidden = captionRegion.classList.toggle("hidden");
    captionToggle.setAttribute("aria-expanded", String(!hidden));
    const label = captionToggle.querySelector("[data-caption-toggle-label]");
    if (label) label.textContent = hidden ? "Show captions" : "Hide captions";
  });

  document.querySelectorAll("[data-caption-size]").forEach((button) => {
    button.addEventListener("click", () =>
      applyCaptionSize(button.dataset.captionSize),
    );
  });
  document.querySelectorAll("[data-caption-position]").forEach((button) => {
    button.addEventListener("click", () =>
      applyCaptionPosition(button.dataset.captionPosition),
    );
  });

  composerInput?.addEventListener("input", () => {
    if (composerCount) composerCount.textContent = composerInput.value.length;
  });
  composerInput?.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      composer.requestSubmit();
    }
  });
  composer?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = composerInput.value.trim();
    if (!text || room.state !== ConnectionState.Connected) return;
    const packet = {
      version: 1,
      callId: config.callId,
      eventId: crypto.randomUUID(),
      type: "typed_message",
      text,
      sentAt: new Date().toISOString(),
    };
    setTypedStatus("Sending…");
    try {
      await room.localParticipant.publishData(
        encoder.encode(JSON.stringify(packet)),
        { reliable: true, topic: "typed_message" },
      );
      composerInput.value = "";
      if (composerCount) composerCount.textContent = "0";
      setTypedStatus("Sent — preparing speech…");
    } catch (error) {
      console.error("Unable to send typed message", error);
      setTypedStatus("Message was not sent. Try again.");
    }
  });

  endForm?.addEventListener("submit", () => {
    room.disconnect();
  });
  window.addEventListener("beforeunload", () => room.disconnect());

  applyCaptionSize(config.captionSize);
  applyCaptionPosition(config.captionPosition);
  connect();
}
