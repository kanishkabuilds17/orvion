import { useRef, useState } from "react";
import { Camera, Eye, Monitor, Sparkles, Upload } from "lucide-react";

export function VisionPanel() {
  const [previewUrl, setPreviewUrl] = useState<string>("");
  const [imageDataUrl, setImageDataUrl] = useState<string>("");
  const [imagePath, setImagePath] = useState<string>("");
  const [prompt, setPrompt] = useState("Inspect this visual frame and summarize key elements.");
  const [analysis, setAnalysis] = useState<string>("");
  const [metrics, setMetrics] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const captureDesktop = async () => {
    setBusy(true);
    setCameraError("");
    try {
      const r = await fetch("/api/vision/capture");
      const json = await r.json();
      if (json.artifact_url) {
        setPreviewUrl(json.artifact_url);
        setImagePath(json.artifact_url);
        setImageDataUrl("");
      }
      setMetrics(json.data || null);
      setAnalysis(json.summary || "");
    } finally {
      setBusy(false);
    }
  };

  const toggleWebcam = async () => {
    setCameraError("");
    if (cameraActive) {
      streamRef.current?.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
      setCameraActive(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      streamRef.current = stream;
      setCameraActive(true);
      requestAnimationFrame(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      });
    } catch (err) {
      setCameraError(err instanceof Error ? err.message : "Webcam unavailable or permission denied.");
    }
  };

  const snapWebcamFrame = () => {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/png");
    setPreviewUrl(dataUrl);
    setImageDataUrl(dataUrl);
    setImagePath("");
  };

  const handleFileUpload = (file: File | null) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const res = String(reader.result || "");
      setPreviewUrl(res);
      setImageDataUrl(res);
      setImagePath("");
    };
    reader.readAsDataURL(file);
  };

  const analyzeCurrent = async () => {
    setBusy(true);
    try {
      const r = await fetch("/api/vision/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, image_data_url: imageDataUrl || null, image_path: imagePath || null }),
      });
      const json = await r.json();
      if (json.artifact_url && !previewUrl) setPreviewUrl(json.artifact_url);
      setAnalysis(json.summary || "Analysis complete.");
      setMetrics(json.data?.metrics || null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-[1600px] mx-auto px-4 sm:px-6 py-6 grid grid-cols-1 lg:grid-cols-12 gap-5">
      <section className="lg:col-span-7 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-display font-semibold text-[#E8EDF2]">
              Optical & Screen Vision Deck
            </h2>
            <p className="text-xs text-[#7D8DA1]">
              Capture live desktop screens, webcam frames, or upload files for multimodal inspection.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={captureDesktop}
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-sky-400/40 bg-sky-400/10 text-sky-300 text-xs font-medium hover:bg-sky-400/20 cursor-pointer"
            >
              <Monitor className="w-3.5 h-3.5" />
              Capture Screen
            </button>
            <button
              type="button"
              onClick={toggleWebcam}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border hairline bg-[#0D1117] text-[#E8EDF2] text-xs font-medium hover:border-sky-400/40 cursor-pointer"
            >
              <Camera className="w-3.5 h-3.5" />
              {cameraActive ? "Stop Webcam" : "Webcam"}
            </button>
            <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border hairline bg-[#0D1117] text-[#E8EDF2] text-xs font-medium hover:border-sky-400/40 cursor-pointer">
              <Upload className="w-3.5 h-3.5" />
              Upload Image
              <input
                type="file"
                accept="image/*"
                className="hidden"
                onChange={(e) => handleFileUpload(e.target.files?.[0] || null)}
              />
            </label>
          </div>
        </div>

        {cameraError && (
          <div className="p-3 rounded-lg border border-amber-500/35 bg-amber-500/10 text-xs text-amber-200">
            Webcam unavailable: {cameraError}
          </div>
        )}

        {cameraActive && (
          <div className="rounded-xl border hairline bg-[#0D1117] p-3 space-y-2">
            <video ref={videoRef} autoPlay playsInline muted className="w-full max-h-72 rounded-lg bg-black object-contain" />
            <button
              type="button"
              onClick={snapWebcamFrame}
              className="px-3 py-1.5 rounded-lg bg-sky-400 text-[#07090D] text-xs font-medium cursor-pointer"
            >
              Snap Frame for Analysis
            </button>
          </div>
        )}

        <div className="rounded-xl border hairline bg-[#0D1117] min-h-[360px] flex items-center justify-center p-4 overflow-hidden">
          {previewUrl ? (
            <img src={previewUrl} alt="Visual inspection frame" className="max-h-[460px] w-auto rounded-lg border hairline object-contain" />
          ) : (
            <div className="text-center space-y-2 max-w-sm">
              <Eye className="w-8 h-8 text-sky-400/60 mx-auto" />
              <p className="text-sm font-medium text-[#E8EDF2]">No visual frame loaded</p>
              <p className="text-xs text-[#7D8DA1]">
                Click <strong>Capture Screen</strong> to snapshot your live desktop or upload an image.
              </p>
            </div>
          )}
        </div>
      </section>

      <aside className="lg:col-span-5 space-y-4">
        <div className="rounded-xl border hairline bg-[#0D1117] p-5 space-y-4">
          <h3 className="font-display font-semibold text-base text-[#E8EDF2]">Visual Reasoning Prompt</h3>
          <textarea
            rows={3}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            className="w-full p-3 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2] focus:border-sky-400"
          />
          <button
            type="button"
            disabled={busy}
            onClick={analyzeCurrent}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-sky-400 text-[#07090D] font-medium text-xs hover:bg-sky-300 disabled:opacity-40 cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {busy ? "Inspecting Frame..." : "Analyze Visual Input"}
          </button>

          {analysis && (
            <div className="p-3.5 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2] leading-relaxed whitespace-pre-wrap">
              {analysis}
            </div>
          )}

          {metrics && (
            <pre className="p-3 rounded-lg border hairline bg-[#07090D] font-mono text-[11px] text-[#7D8DA1] overflow-x-auto">
              {JSON.stringify(metrics, null, 2)}
            </pre>
          )}
        </div>
      </aside>
    </div>
  );
}
