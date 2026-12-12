(() => {
  const video = document.getElementById("camera");
  if (!video) return;
  const start = document.getElementById("startCamera");
  const scan = document.getElementById("recognizeFace");
  const canvas = document.getElementById("captureCanvas");
  const status = document.getElementById("cameraStatus");
  const placeholder = document.getElementById("cameraPlaceholder");
  const title = document.getElementById("resultTitle");
  const message = document.getElementById("resultMessage");
  const icon = document.getElementById("resultIcon");
  let stream;
  start.addEventListener("click", async () => {
    try {
      stream = await navigator.mediaDevices.getUserMedia({video: {facingMode: "user"}, audio: false});
      video.srcObject = stream;
      placeholder.hidden = true;
      scan.disabled = false;
      status.textContent = "Camera active. Keep one face centered and well lit.";
    } catch (e) { status.textContent = "Camera access failed. Allow camera permission and use HTTPS or localhost."; }
  });
  scan.addEventListener("click", async () => {
    if (!video.videoWidth) return;
    canvas.width = video.videoWidth; canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    scan.disabled = true; scan.textContent = "Checking...";
    title.textContent = "Recognizing..."; message.textContent = "Comparing face with enrolled samples."; icon.textContent = "◌";
    try {
      const form = new FormData();
      form.append("frame", canvas.toDataURL("image/jpeg", 0.85));
      const token = document.querySelector('meta[name="csrf-token"]').content;
      const response = await fetch("/recognize", {method: "POST", body: form, headers: {"X-CSRFToken": token}});
      const data = await response.json();
      title.textContent = data.ok ? (data.already ? "Already present" : "Attendance marked") : "Not recognized";
      message.textContent = data.ok ? `${data.name} (${data.roll_no}) — ${data.message}` : data.message;
      icon.textContent = data.ok ? "✓" : "×";
      icon.className = "result-icon " + (data.ok ? "good" : "bad");
    } catch (e) { title.textContent = "Something went wrong"; message.textContent = "Please try again."; }
    finally { scan.disabled = false; scan.textContent = "Recognize & Mark"; }
  });
  window.addEventListener("beforeunload", () => stream?.getTracks().forEach(t => t.stop()));
})();
