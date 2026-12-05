const participant = document.querySelector("[data-participant-inspection]");
const shots = JSON.parse(document.getElementById("inspection-shots").textContent);
const find = (selector) => participant.querySelector(selector);
const sections = Object.fromEntries(
  ["welcome", "capture", "review", "complete", "unavailable"].map((name) => [name, find(`[data-${name}]`)]),
);
const vehicleCard = find("[data-vehicle-card]");
const vehicle = find("[data-inspection-vehicle]");
const registration = find("[data-inspection-registration]");
const expiry = find("[data-inspection-expiry]");
const message = find("[data-message]");
const cameraMessage = find("[data-camera-message]");
const termsForm = find("[data-terms-form]");
const consent = termsForm.querySelector("input");
const start = termsForm.querySelector("button");
const video = find("[data-video]");
const example = find("[data-example]");
const preview = find("[data-preview]");
const openCamera = find("[data-open-camera]");
const take = find("[data-camera-frame]");
const cancelCamera = find("[data-cancel-camera]");
const retake = find("[data-retake]");
const save = find("[data-save-photo]");
const back = find("[data-back-to-review]");
const gallery = find("[data-gallery]");
const finish = find("[data-finish]");
const dateFormat = new Intl.DateTimeFormat("pl-PL", {
  dateStyle: "long", timeStyle: "short", timeZone: "Europe/Warsaw",
});

let session;
let state;
let screen;
let slot;
let editing = false;
let busy = false;
let draft;
let stream;
let opening = false;
let taking = false;
let cameraAttempt = 0;
let galleryAttempt = 0;
const galleryUrls = new Set();

class InspectionError extends Error {
  constructor(status, message) {
    super(message || "Operacja się nie udała. Spróbuj ponownie.");
    this.status = status;
  }
}

async function api(active, url, options = {}, photo = false) {
  const { headers, ...request } = options;
  const controller = new AbortController();
  const sessionSignal = active.controller.signal;
  const cancel = () => controller.abort();
  if (sessionSignal.aborted) cancel();
  sessionSignal.addEventListener("abort", cancel, { once: true });
  const deadline = setTimeout(cancel, 25000);
  try {
    const response = await fetch(url, {
      ...request,
      headers: { ...headers, Authorization: `Bearer ${active.token}` },
      credentials: "omit", cache: "no-store", redirect: "error", signal: controller.signal,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new InspectionError(response.status, error.error);
    }
    return await (photo ? response.blob() : response.json());
  } finally {
    clearTimeout(deadline);
    sessionSignal.removeEventListener("abort", cancel);
  }
}

function showMessage(text = "", error = false) {
  const target = screen === "capture" ? cameraMessage : message;
  target.textContent = text;
  target.classList.toggle("is-error", error);
  target.hidden = !text;
}

function showScreen(next) {
  screen = next;
  for (const [name, section] of Object.entries(sections)) section.hidden = next !== name;
  message.hidden = cameraMessage.hidden = true;
  if (next) {
    const heading = next === "unavailable" ? sections.unavailable : sections[next].querySelector("h1");
    heading.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}

function resetVehicle() {
  state = null;
  vehicleCard.hidden = true;
  vehicle.textContent = registration.textContent = expiry.textContent = "";
  expiry.removeAttribute("datetime");
}

function clearGallery() {
  galleryAttempt++;
  gallery.replaceChildren();
  for (const url of galleryUrls) URL.revokeObjectURL(url);
  galleryUrls.clear();
}

function clearDraft() {
  preview.replaceChildren();
  if (draft) URL.revokeObjectURL(draft.url);
  draft = undefined;
}

function stopCamera() {
  cameraAttempt++;
  opening = taking = false;
  for (const track of stream?.getTracks() ?? []) track.stop();
  stream = undefined;
  video.srcObject = null;
}

function captureControls() {
  const live = Boolean(stream);
  const reviewing = Boolean(draft) && !live && !opening;
  video.hidden = !live;
  preview.hidden = !reviewing;
  example.hidden = live || reviewing;
  openCamera.hidden = live || reviewing || opening;
  take.hidden = !live;
  take.disabled = taking || !video.videoWidth || !video.videoHeight;
  cancelCamera.hidden = !live && !opening;
  retake.hidden = save.hidden = !reviewing;
  retake.disabled = save.disabled = back.disabled = busy;
  back.hidden = !editing || live || opening;
  save.textContent = busy ? "Zapisujemy…" : "Zatwierdź zdjęcie";
}

function unavailable() {
  session?.controller.abort();
  stopCamera();
  clearDraft();
  clearGallery();
  resetVehicle();
  showScreen("unavailable");
  showMessage("Poproś o aktualny link do inspekcji.");
}

function showCapture(index, replacement = false) {
  clearGallery();
  stopCamera();
  clearDraft();
  slot = index;
  editing = replacement;
  const shot = shots[index];
  find("[data-step]").textContent = `Ujęcie ${index + 1} z ${shots.length}`;
  find("[data-progress-count]").textContent = `${state.slots.length}/${shots.length} zdjęć`;
  find("progress").value = state.slots.length;
  find("[data-shot-title]").textContent = shot.title;
  find("[data-shot-tip]").textContent = shot.tip;
  find("[data-shot-hint]").textContent = shot.hint;
  example.src = `${participant.dataset.exampleRoot}${shot.example}`;
  example.alt = index === 5 ? "Przykładowe położenie numeru VIN przy dolnej krawędzi szyby" : "";
  example.classList.toggle("mirrored", index === 3);
  captureControls();
  showScreen("capture");
}

async function showReview() {
  stopCamera();
  clearDraft();
  clearGallery();
  showScreen("review");
  const run = galleryAttempt;
  const active = session;
  const thumbnails = shots.map((shot, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "participant-thumbnail";
    const label = document.createElement("span");
    label.textContent = shot.title;
    const image = document.createElement("img");
    image.alt = "";
    image.hidden = true;
    button.append(image, label);
    button.addEventListener("click", () => { if (!busy) showCapture(index, true); });
    gallery.append(button);
    return image;
  });

  for (const [index, image] of thumbnails.entries()) {
    try {
      const blob = await api(active, shots[index].url, {}, true);
      if (galleryAttempt !== run) return;
      const url = URL.createObjectURL(blob);
      galleryUrls.add(url);
      image.src = url;
      image.hidden = false;
    } catch (error) {
      if (galleryAttempt !== run || active.controller.signal.aborted) return;
      if (error.status === 404) {
        unavailable();
        return;
      }
      showMessage("Nie udało się wczytać podglądu. Odśwież stronę, aby ponowić próbę.", true);
    }
  }
}

function renderState() {
  vehicle.textContent = state.vehicle;
  registration.textContent = state.registration;
  expiry.dateTime = state.expires_at;
  expiry.textContent = dateFormat.format(new Date(state.expires_at));
  vehicleCard.hidden = false;

  if (state.completed) {
    stopCamera();
    clearDraft();
    clearGallery();
    showScreen("complete");
  } else if (!state.accepted) {
    consent.checked = false;
    showScreen("welcome");
  } else {
    const next = shots.findIndex((_, index) => !state.slots.includes(index));
    if (next === -1) showReview();
    else showCapture(next);
  }
}

function updateButtons() {
  consent.disabled = busy;
  start.disabled = busy || !consent.checked;
  start.textContent = busy && screen === "welcome" ? "Zapisujemy…" : "Rozpocznij zdjęcia";
  finish.disabled = busy;
  finish.textContent = busy && screen === "review" ? "Zapisujemy…" : "Zakończ";
  captureControls();
}

async function mutate(url, options = {}) {
  if (busy) return;
  const active = session;
  busy = true;
  showMessage();
  updateButtons();
  try {
    const result = await api(active, url, { ...options, method: "POST" });
    if (active === session && !active.controller.signal.aborted) {
      state = result;
      renderState();
    }
  } catch (error) {
    if (active !== session || active.controller.signal.aborted) return;
    if (error.status === 404) unavailable();
    else showMessage(error instanceof InspectionError ? error.message : "Sprawdź połączenie i spróbuj ponownie.", true);
  } finally {
    if (active === session) {
      busy = false;
      updateButtons();
    }
  }
}

async function startCamera() {
  if (screen !== "capture" || busy || opening || stream) return;
  if (!navigator.mediaDevices?.getUserMedia) {
    showMessage("Aparat wymaga bezpiecznego połączenia. Otwórz link HTTPS w Safari lub Chrome.", true);
    return;
  }
  const attempt = ++cameraAttempt;
  opening = true;
  captureControls();
  showMessage("Czekamy na dostęp do aparatu…");
  try {
    const opened = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: "environment" }, width: { ideal: 2048 }, height: { ideal: 1536 } },
    });
    if (attempt !== cameraAttempt) {
      for (const track of opened.getTracks()) track.stop();
      return;
    }
    opening = false;
    stream = opened;
    video.srcObject = stream;
    captureControls();
    await video.play();
    if (attempt !== cameraAttempt) return;
    showMessage();
    captureControls();
    for (const track of stream.getVideoTracks()) track.addEventListener("ended", () => {
      if (attempt !== cameraAttempt) return;
      stopCamera();
      captureControls();
      showMessage("Aparat jest niedostępny. Uruchom go ponownie.", true);
    }, { once: true });
  } catch (error) {
    if (attempt !== cameraAttempt) return;
    stopCamera();
    captureControls();
    showMessage(error.name === "NotAllowedError"
      ? "Zezwól na użycie aparatu w ustawieniach tej witryny i spróbuj ponownie."
      : "Nie udało się uruchomić aparatu. Sprawdź, czy jest dostępny, i spróbuj ponownie.", true);
  }
}

async function captureFrame() {
  if (!stream || taking || !video.videoWidth || !video.videoHeight) return;
  const attempt = cameraAttempt;
  taking = true;
  captureControls();
  try {
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 2048 / Math.max(video.videoWidth, video.videoHeight));
    canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
    canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    const encode = (quality) => new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
    let image = await encode(.92);
    if (image && image.size > 4 * 1024 * 1024) image = await encode(.78);
    if (attempt !== cameraAttempt) return;
    if (!image || image.type !== "image/jpeg" || image.size > 4 * 1024 * 1024) throw new Error();

    const operation = crypto.randomUUID();
    const url = URL.createObjectURL(image);
    stopCamera();
    clearDraft();
    draft = { image, operation, url };
    const photo = document.createElement("img");
    photo.alt = "Podgląd roboczy zdjęcia";
    photo.src = url;
    preview.append(photo);
    showMessage();
  } catch {
    if (attempt !== cameraAttempt) return;
    stopCamera();
    showMessage("Nie udało się przygotować zdjęcia. Zrób je ponownie.", true);
  }
  captureControls();
}

async function loadInspection() {
  session?.controller.abort();
  stopCamera();
  clearDraft();
  clearGallery();
  resetVehicle();
  busy = false;
  showScreen();
  const token = window.location.hash.slice(1);
  if (!/^[a-f0-9]{64}$/.test(token)) {
    unavailable();
    return;
  }

  const active = { token, controller: new AbortController() };
  session = active;
  showMessage("Sprawdzamy link do inspekcji…");
  try {
    const result = await api(active, participant.dataset.participantInspection);
    if (active !== session || active.controller.signal.aborted) return;
    state = result;
    renderState();
    updateButtons();
  } catch (error) {
    if (active !== session || active.controller.signal.aborted) return;
    if (error.status === 404) unavailable();
    else showMessage("Nie udało się sprawdzić linku. Odśwież stronę i spróbuj ponownie.", true);
  }
}

consent.addEventListener("change", updateButtons);
termsForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (consent.checked) mutate(participant.dataset.acceptUrl, {
    headers: { "X-Inspection-Terms": participant.dataset.termsVersion },
  });
});
openCamera.addEventListener("click", startCamera);
retake.addEventListener("click", startCamera);
take.addEventListener("click", captureFrame);
video.addEventListener("loadedmetadata", captureControls);
cancelCamera.addEventListener("click", () => {
  stopCamera();
  captureControls();
  showMessage();
});
save.addEventListener("click", () => {
  if (draft) mutate(shots[slot].url, {
    headers: { "Content-Type": "image/jpeg", "X-Inspection-Operation": draft.operation }, body: draft.image,
  });
});
back.addEventListener("click", showReview);
finish.addEventListener("click", () => mutate(participant.dataset.finishUrl));

document.addEventListener("visibilitychange", () => {
  if (document.hidden && screen === "capture" && (stream || opening)) {
    stopCamera();
    captureControls();
    showMessage();
  }
});
window.addEventListener("pagehide", () => {
  session?.controller.abort();
  stopCamera();
  clearDraft();
  clearGallery();
  resetVehicle();
  showScreen();
});
window.addEventListener("hashchange", loadInspection);
window.addEventListener("pageshow", (event) => { if (event.persisted) loadInspection(); });

if (window.ResizeObserver) new ResizeObserver(([entry]) => {
  participant.style.setProperty("--dock-height", `${entry.target.offsetHeight}px`);
}).observe(find(".camera-dock"));

loadInspection();
