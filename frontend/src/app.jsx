
import React, { useState, useEffect, useRef } from "react";
import {
  Upload,
  Sparkles,
  Video,
  FileText,
  Clock,
  Download,
  Zap,
  Brain,
  Play,
  Menu,
  AlertCircle,
  CheckCircle,
  Loader2,
} from "lucide-react";

import "./app.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8002";
const ALLOWED_EXTENSIONS = [".mp4", ".mov", ".avi", ".mkv", ".webm"];

function App() {
  const [video, setVideo] = useState(null);
  const [videoURL, setVideoURL] = useState("");
  const [summary, setSummary] = useState("");
  const [transcript, setTranscript] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [stageMessage, setStageMessage] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  const pollTimerRef = useRef(null);
  const xhrRef = useRef(null);

  useEffect(() => {
    return () => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
      if (xhrRef.current) xhrRef.current.abort();
    };
  }, []);

  const handleUpload = (event) => {
    const file = event.target.files?.[0];

    if (!file) return;

    const fileName = file.name.toLowerCase();
    const hasAllowedExtension = ALLOWED_EXTENSIONS.some((ext) =>
      fileName.endsWith(ext)
    );

    if (!file.type.startsWith("video/") && !hasAllowedExtension) {
      setError("Please select a valid video file (MP4, MOV, AVI, MKV, or WEBM).");
      return;
    }

    if (file.size > 100 * 1024 * 1024) {
      setError("Video size must be below 100 MB.");
      return;
    }

    if (videoURL) {
      URL.revokeObjectURL(videoURL);
    }

    setVideo(file);
    setVideoURL(URL.createObjectURL(file));
    setSummary("");
    setTranscript("");
    setError("");
    setSuccess(false);
  };

  const handleRemove = () => {
    if (videoURL) {
      URL.revokeObjectURL(videoURL);
    }

    setVideo(null);
    setVideoURL("");
    setSummary("");
    setTranscript("");
    setError("");
    setSuccess(false);
  };

  const handleSummarize = async () => {
    if (loading) return;
    if (!video) {
      setError("Please upload a video first.");
      return;
    }

    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }

    setLoading(true);
    setUploadProgress(0);
    setStageMessage("Uploading video...");
    setError("");
    setSuccess(false);
    setSummary("");
    setTranscript("");

    try {
      const formData = new FormData();
      formData.append("file", video);

      const jobInit = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhrRef.current = xhr;
        xhr.open("POST", `${API_URL}/summarize`);

        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable) {
            const percent = Math.round((event.loaded / event.total) * 100);
            setUploadProgress(percent);
            if (percent === 100) {
              setStageMessage("Upload complete. Starting processing...");
            }
          }
        };

        xhr.onload = () => {
          let parsed = null;
          try {
            parsed = JSON.parse(xhr.responseText);
          } catch {
            // Non-JSON response
          }

          if (xhr.status >= 200 && xhr.status < 300 && parsed?.job_id) {
            resolve(parsed);
          } else {
            reject(
              new Error(
                parsed?.detail ||
                  `Server error (${xhr.status}): Unable to start video summarization.`
              )
            );
          }
        };

        xhr.onerror = () => {
          reject(
            new Error(
              "Network error while uploading video. Check that the backend server is reachable."
            )
          );
        };

        xhr.send(formData);
      });

      const jobId = jobInit.job_id;

      const finalResult = await new Promise((resolve, reject) => {
        const checkStatus = async () => {
          try {
            const statusRes = await fetch(`${API_URL}/status/${jobId}`);
            const statusData = await statusRes.json();

            if (!statusRes.ok) {
              throw new Error(statusData?.detail || "Failed to check job status.");
            }

            if (statusData.message) {
              setStageMessage(statusData.message);
            }

            if (statusData.status === "completed") {
              clearInterval(pollTimerRef.current);
              pollTimerRef.current = null;
              const resultRes = await fetch(`${API_URL}/result/${jobId}`);
              const resultData = await resultRes.json();
              if (!resultRes.ok) {
                throw new Error(resultData?.detail || "Failed to fetch summary result.");
              }
              resolve(resultData);
            } else if (statusData.status === "failed") {
              clearInterval(pollTimerRef.current);
              pollTimerRef.current = null;
              reject(new Error(statusData.error || "Video processing failed."));
            }
          } catch (pollErr) {
            clearInterval(pollTimerRef.current);
            pollTimerRef.current = null;
            reject(pollErr);
          }
        };

        pollTimerRef.current = setInterval(checkStatus, 2000);
        checkStatus();
      });

      setStageMessage("Summary completed.");
      setSummary(finalResult.summary || "No summary was generated.");
      setTranscript(finalResult.transcript || "");
      setSuccess(true);
    } catch (err) {
      console.error("Summarization error:", err);
      setError(err.message || "Unable to summarize the video.");
    } finally {
      xhrRef.current = null;
      setLoading(false);
    }
  };

  const handleDownload = () => {
    const content = `VIDEOMIND AI - VIDEO SUMMARY

VIDEO: ${video?.name || "Uploaded Video"}

SUMMARY:
${summary}

TRANSCRIPT:
${transcript}
`;

    const blob = new Blob([content], {
      type: "text/plain;charset=utf-8",
    });

    const link = document.createElement("a");
    const url = URL.createObjectURL(blob);

    link.href = url;
    link.download = "videomind-summary.txt";
    link.click();

    URL.revokeObjectURL(url);
  };

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="logo">
          <div className="logo-icon">
            <Brain size={25} />
          </div>
          <h2>VideoMind</h2>
        </div>

        <nav>
          <a className="active">
            <Sparkles size={18} /> Dashboard
          </a>
          <a>
            <Video size={18} /> My Videos
          </a>
          <a>
            <FileText size={18} /> Summaries
          </a>
        </nav>

        <div className="sidebar-bottom">
          <div className="profile">
            <div className="avatar">AI</div>
            <div>
              <h4>AI Workspace</h4>
              <p>Free Plan</p>
            </div>
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <button className="menu-button">
            <Menu />
          </button>

          <div>
            <p className="breadcrumb">Workspace / Dashboard</p>
          </div>

          <div className="top-right">
            <span className="status-dot"></span>
            AI Engine Ready
          </div>
        </header>

        <section className="hero">
          <div>
            <span className="badge">
              <Sparkles size={14} /> AI POWERED
            </span>

            <h1>
              Turn videos into <br />
              <span>knowledge.</span>
            </h1>

            <p>
              Upload any video and let AI extract the most
              important insights, ideas, and key takeaways.
            </p>
          </div>

          <div className="hero-icon">
            <Brain size={95} strokeWidth={1.2} />
          </div>
        </section>

        <section className="stats">
          <div className="stat-card">
            <div className="stat-icon purple">
              <Video />
            </div>
            <div>
              <p>Videos Uploaded</p>
              <h2>{video ? "01" : "00"}</h2>
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-icon blue">
              <FileText />
            </div>
            <div>
              <p>Summaries Created</p>
              <h2>{success ? "01" : "00"}</h2>
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-icon green">
              <Clock />
            </div>
            <div>
              <p>Time Saved</p>
              <h2>{success ? "~30 min" : "0 min"}</h2>
            </div>
          </div>
        </section>

        <section className="workspace">
          <div className="section-heading">
            <div>
              <h2>Summarize a Video</h2>
              <p>Upload your video to get started</p>
            </div>
            <span className="step-label">STEP 01</span>
          </div>

          <div className="upload-card">
            {!video ? (
              <label className="upload-area">
                <input
                  type="file"
                  accept="video/mp4,video/quicktime,video/x-msvideo,video/x-matroska,video/webm"
                  onChange={handleUpload}
                  hidden
                />

                <div className="upload-icon">
                  <Upload size={32} />
                </div>

                <h3>Drop your video here</h3>
                <p>or click to browse files</p>

                <span className="upload-button">
                  <Upload size={17} /> Choose Video
                </span>

                <small>MP4, MOV, AVI, MKV, WEBM supported</small>
                <small>Maximum size: 100 MB</small>
              </label>
            ) : (
              <div className="video-preview">
                <video src={videoURL} controls />

                <div className="video-details">
                  <div>
                    <h3>{video.name}</h3>
                    <p>
                      {(video.size / (1024 * 1024)).toFixed(2)} MB
                    </p>
                  </div>

                  <button
                    className="remove-button"
                    onClick={handleRemove}
                    disabled={loading}
                  >
                    Remove
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="action-row">
            <div className="feature-note">
              <Zap size={16} />
              AI-powered insights in seconds
            </div>

            <button
              className="summarize-button"
              onClick={handleSummarize}
              disabled={loading || !video}
            >
              {loading ? (
                <>
                  <Loader2 size={18} />
                  {uploadProgress < 100
                    ? `Uploading (${uploadProgress}%)...`
                    : "Processing Video..."}
                </>
              ) : (
                <>
                  <Sparkles size={18} />
                  Summarize Video
                </>
              )}
            </button>
          </div>

          {loading && (
            <div className="processing-message">
              <Loader2 size={22} />
              <div>
                <h3>
                  {uploadProgress < 100
                    ? `Uploading video (${uploadProgress}%)...`
                    : stageMessage || "AI is analyzing your video"}
                </h3>
                <p>
                  {uploadProgress < 100
                    ? "Sending your video to the backend server."
                    : "Processing in background. You can wait here while we extract audio, transcribe, and summarize."}
                </p>
              </div>
            </div>
          )}

          {error && (
            <div className="error-message">
              <AlertCircle size={20} />
              <p>{error}</p>
            </div>
          )}

          {success && (
            <div className="success-message">
              <CheckCircle size={20} />
              <p>Your video summary has been generated successfully!</p>
            </div>
          )}
        </section>

        <section className="results">
          <div className="section-heading">
            <div>
              <h2>AI Summary</h2>
              <p>Your video insights will appear here</p>
            </div>
          </div>

          <div className="summary-card">
            {summary ? (
              <>
                <div className="summary-title">
                  <Sparkles size={20} />
                  <h3>Generated Summary</h3>
                </div>

                <div className="summary-content">
                  {summary}
                </div>

                <button
                  className="download-button"
                  onClick={handleDownload}
                >
                  <Download size={17} />
                  Download Summary
                </button>
              </>
            ) : (
              <div className="empty-state">
                <div className="empty-icon">
                  <Play size={27} />
                </div>

                <h3>No summary yet</h3>
                <p>Upload a video and click Summarize Video.</p>
              </div>
            )}
          </div>
        </section>

        {transcript && (
          <section className="results">
            <div className="section-heading">
              <div>
                <h2>Video Transcript</h2>
                <p>Extracted speech from your uploaded video</p>
              </div>
            </div>

            <div className="summary-card">
              <p className="transcript-content">{transcript}</p>
            </div>
          </section>
        )}

        <footer>
          <p>
            VideoMind AI © 2026 | AI Video Summarizer Mini Project
          </p>
        </footer>
      </main>
    </div>
  );
}

export default App;
