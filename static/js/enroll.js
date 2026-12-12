(() => {
  const video = document.getElementById("camera");
  if (!video) return;
  const start = document.getElementById("startCamera");
  const capture = document.getElementById("captureSample");
  const canvas = document.getElementById("captureCanvas");
  const samplesInput = document.getElementById("samplesInput");
  const save = document.getElementById("saveSamples");
  const status = document.getElementById("cameraStatus");
  const count = document.getElementById("sampleCount");
  const placeholder = document.getElementById("cameraPlaceholder");
  const samples = [];
  let stream;
  start.addEventListener("click", async () => {
    try {
      stream = await navigator.mediaDevices.getUserMedia({video: {facingMode: "user"}, audio: false});
      video.srcObject = stream;
      placeholder.hidden = true;
      capture.disabled = false;
      status.textContent = "Camera started. Capture at least three clear samples.";
    } catch (e) { status.textContent = "Camera access failed. Allow camera permission and use HTTPS or localhost."; }
  });
  capture.addEventListener("click", () => {
    if (!video.videoWidth) return;
    canvas.width = video.videoWidth; canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    samples.push(canvas.toDataURL("image/jpeg", 0.85));
    count.textContent = `${samples.length} / 3 samples`;
    status.textContent = `Captured sample ${samples.length}. ${samples.length < 3 ? "Change your head angle slightly and capture again." : "You can save the samples now."}`;
    samplesInput.value = JSON.stringify(samples);
    save.disabled = samples.length < 3;
    if (samples.length >= 5) capture.disabled = true;
  });
  document.getElementById("faceForm").addEventListener("submit", e => {
    if (samples.length < 3) { e.preventDefault(); status.textContent = "Please capture at least 3 samples."; }
  });
  window.addEventListener("beforeunload", () => stream?.getTracks().forEach(t => t.stop()));
})();
