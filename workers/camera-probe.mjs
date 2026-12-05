const page = `<!doctype html>
<html lang="pl">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Próba aparatu | Inspekcja online</title>
<style>
  * { box-sizing: border-box }
  body { margin: 0; background: #f2f5f8; color: #162430; font: 1rem/1.5 system-ui, sans-serif }
  main { width: min(100% - 2rem, 42rem); margin: 2rem auto; padding: 1.25rem; background: white; border-radius: 1rem }
  h1 { margin: 0; font-size: 1.65rem }
  video, canvas { display: block; width: 100%; max-height: 60vh; object-fit: contain; background: #132431; border-radius: .5rem }
  [hidden] { display: none }
  .actions { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: 1rem }
  button { min-height: 44px; padding: .5rem .85rem; border: 1px solid #144e79; border-radius: .5rem; background: white; color: #144e79; font: inherit; font-weight: 650 }
  button.primary { background: #144e79; color: white }
  button:disabled { opacity: .5 }
</style>
<main>
  <h1>Próba aparatu</h1>
  <p>Skieruj tylną kamerę na testowy VIN lub rekwizyt i sprawdź, czy tekst jest ostry. Zdjęcie zobaczysz tylko w tej karcie.</p>
  <video id="video" autoplay muted playsinline hidden aria-label="Podgląd aparatu"></video>
  <canvas id="photo" hidden aria-label="Zrobione zdjęcie testowe"></canvas>
  <div class="actions">
    <button class="primary" id="start">Uruchom aparat</button>
    <button class="primary" id="capture" hidden disabled>Zrób zdjęcie</button>
    <button id="stop" hidden>Zamknij aparat</button>
  </div>
  <p id="status" role="status">Aparat jest wyłączony.</p>
</main>
<script>
  const video = document.getElementById('video');
  const photo = document.getElementById('photo');
  const start = document.getElementById('start');
  const capture = document.getElementById('capture');
  const stop = document.getElementById('stop');
  const status = document.getElementById('status');
  let stream;
  let requestVersion = 0;

  function stopCamera(message) {
    requestVersion += 1;
    stream?.getTracks().forEach(track => track.stop());
    stream = undefined;
    video.srcObject = null;
    video.hidden = true;
    capture.hidden = true;
    capture.disabled = true;
    stop.hidden = true;
    start.hidden = false;
    status.textContent = message;
  }

  start.addEventListener('click', async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      status.textContent = 'Aparat wymaga przeglądarki z obsługą kamery i połączenia HTTPS.';
      return;
    }
    const version = ++requestVersion;
    photo.hidden = true;
    start.hidden = true;
    stop.hidden = false;
    status.textContent = 'Czekam na dostęp do aparatu…';
    try {
      const opened = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 2048 }, height: { ideal: 1536 } },
      });
      if (version !== requestVersion || document.hidden) {
        opened.getTracks().forEach(track => track.stop());
        return;
      }
      stream = opened;
      video.srcObject = stream;
      video.hidden = false;
      capture.hidden = false;
      await video.play();
      if (version !== requestVersion) return;
      capture.disabled = false;
      status.textContent = 'Aparat działa. Ustaw kadr i zrób zdjęcie.';
    } catch (error) {
      if (version !== requestVersion) return;
      stopCamera(error.name === 'NotAllowedError'
        ? 'Przeglądarka odmówiła dostępu. Zezwól na aparat w ustawieniach witryny i spróbuj ponownie.'
        : 'Nie udało się uruchomić aparatu. Spróbuj ponownie.');
    }
  });

  capture.addEventListener('click', () => {
    if (!video.videoWidth || !video.videoHeight) return;
    const scale = Math.min(1, 2048 / Math.max(video.videoWidth, video.videoHeight));
    photo.width = Math.round(video.videoWidth * scale);
    photo.height = Math.round(video.videoHeight * scale);
    photo.getContext('2d').drawImage(video, 0, 0, photo.width, photo.height);
    photo.hidden = false;
    stopCamera('Zdjęcie gotowe. Aparat został wyłączony.');
    start.textContent = 'Uruchom ponownie';
  });

  stop.addEventListener('click', () => stopCamera('Aparat jest wyłączony.'));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && !stop.hidden) stopCamera('Aparat został wyłączony po opuszczeniu karty.');
  });
  window.addEventListener('pagehide', () => stopCamera('Aparat jest wyłączony.'));
</script>
</html>`;

export default {
  fetch(request) {
    if (new URL(request.url).pathname !== '/') return new Response(null, { status: 404 });
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return new Response(null, { status: 405, headers: { Allow: 'GET, HEAD' } });
    }
    return new Response(request.method === 'HEAD' ? null : page, { headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'Referrer-Policy': 'no-referrer',
      'Permissions-Policy': 'camera=(self), microphone=()',
      'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src blob:; frame-ancestors 'none'",
      'X-Robots-Tag': 'noindex, nofollow',
    } });
  },
};
