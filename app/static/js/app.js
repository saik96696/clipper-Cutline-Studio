/**
 * ClipMax Tanglish AI - Frontend Controller
 * Handles UI interactions, live 9:16 mobile mockup sync,
 * clip selection, subtitle editing, and video rendering.
 */

document.addEventListener("DOMContentLoaded", () => {
  const state = {
    currentVideo: null,
    clips: [],
    selectedClip: null,
    subtitles: [],
    originalSubtitles: [],
    stylePreset: "inspire_gold",
    captionMode: "native",
    layoutMode: "square_black",
    activeTaskInterval: null
  };

  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabContents = {
    youtube: document.getElementById("tabYoutube"),
    upload: document.getElementById("tabUpload"),
    gemini_json: document.getElementById("tabGeminiJson"),
    demo: document.getElementById("tabDemo")
  };

  const youtubeUrlInput = document.getElementById("youtubeUrlInput");
  const btnAnalyzeUrl = document.getElementById("btnAnalyzeUrl");
  const videoFileInput = document.getElementById("videoFileInput");
  const btnUploadVideo = document.getElementById("btnUploadVideo");
  const geminiJsonUrlInput = document.getElementById("geminiJsonUrlInput");
  const geminiJsonTextarea = document.getElementById("geminiJsonTextarea");
  const btnImportGeminiJson = document.getElementById("btnImportGeminiJson");
  const onScreenTextCard = document.getElementById("onScreenTextCard");
  const onScreenTextList = document.getElementById("onScreenTextList");
  const chkBurnOnScreenText = document.getElementById("chkBurnOnScreenText");
  const publishingKitCard = document.getElementById("publishingKitCard");
  const publishingKitContent = document.getElementById("publishingKitContent");
  const btnRunDemo = document.getElementById("btnRunDemo");
  const sampleChipLocal = document.getElementById("sampleChipLocal");
  const durationSelect = document.getElementById("durationSelect");
  const layoutSelect = document.getElementById("layoutSelect");
  const btnScriptTanglish = document.getElementById("btnScriptTanglish");
  const btnScriptNative = document.getElementById("btnScriptNative");

  const clipsSection = document.getElementById("clipsSection");
  const clipsGrid = document.getElementById("clipsGrid");
  const clipsCounter = document.getElementById("clipsCounter");

  const studioSection = document.getElementById("studioSection");
  const previewVideo = document.getElementById("previewVideo");
  const youtubePreviewFrame = document.getElementById("youtubePreviewFrame");
  const mockTopBanner = document.getElementById("mockTopBanner");
  const mockBadgeText = document.getElementById("mockBadgeText");
  const mockBannerTitle = document.getElementById("mockBannerTitle");
  const mockSubCard = document.getElementById("mockSubCard");
  const mockSubText = document.getElementById("mockSubText");

  const inputHookTitle = document.getElementById("inputHookTitle");
  const btnAiGenerateHook = document.getElementById("btnAiGenerateHook");
  if (btnAiGenerateHook) {
    btnAiGenerateHook.addEventListener("click", async () => {
      if (!state.subtitles || state.subtitles.length === 0) {
        alert("No transcript subtitles available for this clip.");
        return;
      }
      const origHtml = btnAiGenerateHook.innerHTML;
      btnAiGenerateHook.disabled = true;
      btnAiGenerateHook.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Thinking...';
      try {
        const res = await fetch("/api/generate-hook", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            subtitles: state.subtitles,
            video_title: state.currentVideo ? state.currentVideo.title : ""
          })
        });
        const data = await res.json();
        if (data.success && data.hook_text) {
          inputHookTitle.value = data.hook_text;
          if (state.selectedClip) state.selectedClip.top_banner_text = data.hook_text;
          updatePhoneMock();
        } else {
          alert(data.error || "Failed to generate AI hook.");
        }
      } catch (e) {
        alert("Error generating AI hook: " + e.message);
      } finally {
        btnAiGenerateHook.disabled = false;
        btnAiGenerateHook.innerHTML = origHtml;
      }
    });
  }
  const inputBadgeText = document.getElementById("inputBadgeText");
  const presetCards = document.querySelectorAll(".preset-card");
  const subtitlesList = document.getElementById("subtitlesList");
  const btnReconvertTanglish = document.getElementById("btnReconvertTanglish");

  const inputStartTime = document.getElementById("inputStartTime");
  const inputEndTime = document.getElementById("inputEndTime");
  const durationDisplay = document.getElementById("durationDisplay");
  const btnRenderShort = document.getElementById("btnRenderShort");

  const resultCard = document.getElementById("resultCard");
  const finalRenderedVideo = document.getElementById("finalRenderedVideo");
  const resShortTitle = document.getElementById("resShortTitle");
  const resShortMeta = document.getElementById("resShortMeta");
  const btnDownloadMp4 = document.getElementById("btnDownloadMp4");
  const btnDownloadSrt = document.getElementById("btnDownloadSrt");
  const btnCreateAnother = document.getElementById("btnCreateAnother");

  const progressModal = document.getElementById("progressModal");
  const progressTitle = document.getElementById("progressTitle");
  const progressMessage = document.getElementById("progressMessage");
  const progressBarFill = document.getElementById("progressBarFill");
  const progressPercent = document.getElementById("progressPercent");

  const btnSettings = document.getElementById("btnSettings");
  const settingsModal = document.getElementById("settingsModal");
  const btnCloseSettings = document.getElementById("btnCloseSettings");
  const btnCancelSettings = document.getElementById("btnCancelSettings");
  const btnSaveSettings = document.getElementById("btnSaveSettings");
  const inputGeminiApiKey = document.getElementById("inputGeminiApiKey");
  const aiStatusBadge = document.getElementById("aiStatusBadge");
  const aiStatusText = document.getElementById("aiStatusText");

  const libraryGrid = document.getElementById("libraryGrid");
  const libraryCounter = document.getElementById("libraryCounter");
  const btnRefreshLibrary = document.getElementById("btnRefreshLibrary");

  checkSettings();
  loadRenderedLibrary();

  tabBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      tabBtns.forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      const tabName = btn.getAttribute("data-tab");
      Object.keys(tabContents).forEach(key => {
        tabContents[key].style.display = (key === tabName) ? "block" : "none";
      });
    });
  });

  async function checkSettings() {
    try {
      const res = await fetch("/api/settings");
      const data = await res.json();
      if (data.has_gemini_api_key) {
        aiStatusBadge.className = "status-badge status-active";
        aiStatusText.innerText = "Gemini AI Connected";
      } else {
        aiStatusBadge.className = "status-badge";
        aiStatusBadge.style.background = "rgba(255, 230, 0, 0.15)";
        aiStatusBadge.style.color = "var(--accent-yellow)";
        aiStatusBadge.style.border = "1px solid rgba(255, 230, 0, 0.3)";
        aiStatusText.innerText = "Smart Local Engine";
      }

      const cookieStatusBadge = document.getElementById("cookieStatusBadge");
      if (cookieStatusBadge) {
        if (data.has_cookies) {
          cookieStatusBadge.className = "status-badge status-active";
          cookieStatusBadge.style.background = "rgba(45, 212, 191, 0.15)";
          cookieStatusBadge.style.color = "var(--tertiary)";
          cookieStatusBadge.style.border = "1px solid rgba(45, 212, 191, 0.3)";
          cookieStatusBadge.innerText = "Cookies Active";
        } else {
          cookieStatusBadge.className = "status-badge";
          cookieStatusBadge.style.background = "rgba(239, 68, 68, 0.15)";
          cookieStatusBadge.style.color = "#ef4444";
          cookieStatusBadge.style.border = "1px solid rgba(239, 68, 68, 0.3)";
          cookieStatusBadge.innerText = "No Cookies";
        }
      }
    } catch (e) {
      console.warn("Could not check settings:", e);
    }
  }

  const cookiesFileInput = document.getElementById("cookiesFileInput");
  const cookiesTextInput = document.getElementById("cookiesTextInput");
  if (cookiesFileInput && cookiesTextInput) {
    cookiesFileInput.addEventListener("change", (e) => {
      const file = e.target.files[0];
      if (file) {
        const reader = new FileReader();
        reader.onload = (evt) => {
          cookiesTextInput.value = evt.target.result;
        };
        reader.readAsText(file);
      }
    });
  }

  const inputGeminiPrompt = document.getElementById("inputGeminiPrompt");

  btnSettings.addEventListener("click", async () => {
    settingsModal.classList.add("active");
    if (inputGeminiPrompt) {
      try {
        const res = await fetch("/api/prompt");
        const data = await res.json();
        if (data.success && typeof data.prompt === "string") {
          inputGeminiPrompt.value = data.prompt;
        }
      } catch (e) {
        console.warn("Could not load prompt:", e);
      }
    }
  });
  const closeSettings = () => settingsModal.classList.remove("active");
  btnCloseSettings.addEventListener("click", closeSettings);
  btnCancelSettings.addEventListener("click", closeSettings);

  btnSaveSettings.addEventListener("click", async () => {
    const key = inputGeminiApiKey.value.trim();
    const cookiesText = cookiesTextInput ? cookiesTextInput.value.trim() : "";
    const promptText = inputGeminiPrompt ? inputGeminiPrompt.value : "";
    try {
      if (cookiesText) {
        const cRes = await fetch("/api/save-cookies", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cookies: cookiesText })
        });
        const cData = await cRes.json();
        if (!cRes.ok || !cData.success) {
          alert("Cookies Error: " + (cData.error || "Invalid cookies format"));
          return;
        }
      }

      if (promptText && promptText.trim()) {
        const pRes = await fetch("/api/prompt", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt: promptText })
        });
        const pData = await pRes.json();
        if (!pRes.ok || !pData.success) {
          alert("Prompt Error: " + (pData.error || "Failed to save prompt"));
          return;
        }
      }

      const res = await fetch("/api/save-settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ gemini_api_key: key })
      });
      const data = await res.json();
      if (data.success) {
        closeSettings();
        checkSettings();
        alert("Settings saved successfully!");
      }
    } catch (e) {
      alert("Error saving settings: " + e.message);
    }
  });

  if (btnImportGeminiJson) {
    btnImportGeminiJson.addEventListener("click", async () => {
      const jsonText = geminiJsonTextarea ? geminiJsonTextarea.value.trim() : "";
      const urlVal = geminiJsonUrlInput ? geminiJsonUrlInput.value.trim() : "";
      if (!jsonText) {
        alert("Please paste the Gemini JSON output.");
        return;
      }
      showProgress("Importing Gemini Clips", "Parsing clips, hooks, on-screen text, and metadata...", 35);
      try {
        const captionMode = "native";
        const res = await fetch("/api/import-gemini-json", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            url: urlVal,
            gemini_json: jsonText,
            caption_mode: captionMode
          })
        });
        const data = await res.json();
        hideProgress();
        if (!data.success) {
          alert("Import failed: " + (data.error || "Unknown error"));
          return;
        }
        state.currentVideo = data.video_info;
        state.clips = data.clips || [];
        renderClipsGrid(state.clips, data.video_info);
      } catch (e) {
        hideProgress();
        alert("Error importing JSON: " + e.message);
      }
    });
  }

  btnAnalyzeUrl.addEventListener("click", async () => {
    const url = youtubeUrlInput.value.trim();
    if (!url) {
      alert("Please paste a valid YouTube URL.");
      return;
    }

    showProgress("Analyzing YouTube Video", "Extracting video metadata, transcript, and viral moments (30-40s)...", 20);

    try {
      const targetDur = parseFloat(durationSelect.value) || 35.0;
      const captionMode = "native";
      const res = await fetch("/api/analyze-url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: url,
          target_duration: targetDur,
          caption_mode: captionMode
        })
      });

      const data = await res.json();
      hideProgress();

      if (!data.success) {
        if (data.is_bot_blocked) {
          if (confirm(data.error + "\n\nWould you like to open Settings now to upload your cookies.txt?")) {
            settingsModal.classList.add("active");
          }
        } else {
          alert("Failed to analyze YouTube video: " + (data.error || "Unknown error"));
        }
        return;
      }

      state.currentVideo = data.video_info;
      state.clips = data.clips || [];
      renderClipsGallery(state.clips);

    } catch (err) {
      hideProgress();
      alert("Network or analysis error: " + err.message);
    }
  });

  const runLocalDemo = async () => {
    showProgress("Loading ClipMax Samples", "Loading pre-rendered high retention clips...", 30);
    try {
      const res = await fetch("/api/rendered-shorts");
      const data = await res.json();
      hideProgress();
      loadRenderedLibrary();
      librarySection.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      hideProgress();
      alert("Error loading demo: " + err.message);
    }
  };

  if (btnRunDemo) btnRunDemo.addEventListener("click", runLocalDemo);
  if (sampleChipLocal) {
    sampleChipLocal.addEventListener("click", () => {
      youtubeUrlInput.value = "";
    });
  }

  btnUploadVideo.addEventListener("click", async () => {
    const file = videoFileInput.files[0];
    if (!file) {
      alert("Please select a video file to upload.");
      return;
    }

    const formData = new FormData();
    formData.append("video", file);
    formData.append("caption_mode", "native");
    showProgress("Uploading Video", "Uploading and evaluating retention segments...", 25);

    try {
      const res = await fetch("/api/upload-video", { method: "POST", body: formData });
      const data = await res.json();
      hideProgress();

      if (!data.success) {
        alert("Upload failed: " + (data.error || "Unknown error"));
        return;
      }

      state.currentVideo = data.video_info;
      state.clips = data.clips || [];
      renderClipsGallery(state.clips);
    } catch (err) {
      hideProgress();
      alert("Upload error: " + err.message);
    }
  });

  const currentVideoBanner = document.getElementById("currentVideoBanner");
  const currentVideoThumb = document.getElementById("currentVideoThumb");
  const currentVideoTitle = document.getElementById("currentVideoTitle");
  const currentVideoMeta = document.getElementById("currentVideoMeta");
  const btnBackToClips = document.getElementById("btnBackToClips");
  const currentEditingClipTitle = document.getElementById("currentEditingClipTitle");
  const btnToggleLibrary = document.getElementById("btnToggleLibrary");
  const libraryToggleHeader = document.getElementById("libraryToggleHeader");
  const libraryChevron = document.getElementById("libraryChevron");
  const libraryToggleText = document.getElementById("libraryToggleText");

  if (btnBackToClips) {
    btnBackToClips.addEventListener("click", () => {
      clipsSection.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  function toggleLibraryArchive() {
    if (!libraryGrid) return;
    const isHidden = libraryGrid.style.display === "none";
    libraryGrid.style.display = isHidden ? "flex" : "none";
    if (libraryChevron) {
      libraryChevron.className = isHidden ? "fa-solid fa-chevron-up" : "fa-solid fa-chevron-down";
    }
    if (libraryToggleText) {
      libraryToggleText.innerText = isHidden ? "Hide Archive" : "Show Archive";
    }
  }

  if (btnToggleLibrary) btnToggleLibrary.addEventListener("click", (e) => {
    e.stopPropagation();
    toggleLibraryArchive();
  });
  if (libraryToggleHeader) libraryToggleHeader.addEventListener("click", toggleLibraryArchive);

  function renderClipsGallery(clips) {
    clipsGrid.innerHTML = "";
    clipsCounter.innerText = `${clips.length} Clips`;
    clipsSection.style.display = "block";

    if (state.currentVideo && currentVideoBanner) {
      currentVideoBanner.style.display = "flex";
      if (currentVideoThumb) currentVideoThumb.src = state.currentVideo.thumbnail || "";
      if (currentVideoTitle) currentVideoTitle.innerText = state.currentVideo.title || "YouTube Video";
      if (currentVideoMeta) {
        const mins = Math.floor((state.currentVideo.duration || 0) / 60);
        const secs = Math.floor((state.currentVideo.duration || 0) % 60);
        currentVideoMeta.innerText = `Duration: ${mins}m ${secs}s | Source: ${state.currentVideo.channel || "YouTube"} | ${clips.length} High-Retention Viral Moments Found`;
      }
    }

    clipsSection.scrollIntoView({ behavior: "smooth", block: "start" });

    clips.forEach((clip, index) => {
      const card = document.createElement("div");
      card.className = "clip-card" + (index === 0 ? " selected" : "");
      
      const formatTime = (s) => {
        const m = Math.floor(s / 60);
        const sec = Math.floor(s % 60);
        return `${m}:${sec.toString().padStart(2, "0")}`;
      };

      const sourceBadge = clip.source === "gemini"
        ? `<span class="clip-source-badge source-gemini"><i class="fa-solid fa-wand-magic-sparkles"></i> AI Gemini</span>`
        : `<span class="clip-source-badge source-heuristic"><i class="fa-solid fa-bolt"></i> Heuristic</span>`;

      const viralityMeter = (clip.virality_score != null)
        ? `<span class="virality-meter"><i class="fa-solid fa-fire"></i> ${clip.virality_score}% Viral Score</span>`
        : '';

      const retentionItem = (clip.retention_score != null)
        ? `<div class="score-item"><span class="label">Retention Flow:</span><span class="val">${clip.retention_score}/100</span></div>`
        : '';

      const infoItem = (clip.info_density_score != null)
        ? `<div class="score-item"><span class="label">Info Density:</span><span class="val">${clip.info_density_score}/100</span></div>`
        : '';

      card.innerHTML = `
        <div class="clip-top-meta">
          <span class="clip-duration-badge">
            <i class="fa-solid fa-clock"></i> ${formatTime(clip.start)} - ${formatTime(clip.end)} (${clip.duration}s)
          </span>
          ${sourceBadge}
          ${viralityMeter}
        </div>
        <h4 class="clip-title">${escapeHtml(clip.title)}</h4>
        <p class="clip-reason">${escapeHtml(clip.hook_reason)}</p>
        <div class="scores-row">
          ${retentionItem}
          ${infoItem}
        </div>
        <button class="btn-primary" style="width: 100%; justify-content: center; font-size: 0.88rem; margin-top: 0.5rem;">
          <i class="fa-solid fa-sliders"></i> Open & Customize in Studio
        </button>
      `;

      card.addEventListener("click", () => {
        document.querySelectorAll(".clip-card").forEach(c => c.classList.remove("selected"));
        card.classList.add("selected");
        selectClip(clip, true);
      });

      clipsGrid.appendChild(card);
    });

    if (clips.length > 0) {
      selectClip(clips[0], false);
    }
  }

  function selectClip(clip, shouldScroll = false) {
    state.selectedClip = clip;
    const rawSubs = JSON.parse(JSON.stringify(clip.subtitles || []));
    rawSubs.sort((a, b) => (parseFloat(a.start) || 0) - (parseFloat(b.start) || 0));
    for (let i = 0; i < rawSubs.length - 1; i++) {
      const curStart = parseFloat(rawSubs[i].start) || 0;
      const nxtStart = parseFloat(rawSubs[i + 1].start) || 0;
      let curEnd = parseFloat(rawSubs[i].end) || curStart + 1.5;
      if (curEnd > nxtStart) {
        curEnd = Math.max(curStart + 0.3, nxtStart - 0.05);
        rawSubs[i].end = Math.round(curEnd * 100) / 100;
      }
    }
    state.subtitles = rawSubs;
    state.originalSubtitles = JSON.parse(JSON.stringify(rawSubs));
    state.captionMode = "native";
    state.geminiAudioSynced = false;
    if (btnScriptTanglish && btnScriptNative) {
      btnScriptNative.style.background = "var(--primary)";
      btnScriptNative.style.color = "#fff";
      btnScriptTanglish.style.background = "transparent";
      btnScriptTanglish.style.color = "var(--text-muted)";
    }

    if (currentEditingClipTitle) {
      currentEditingClipTitle.innerText = clip.title || `Clip (${clip.duration}s)`;
    }

    let banner = clip.top_banner_text || "";
    if (!banner || banner.includes("వైరల్ ఇన్‌సైట్") || banner.includes("VIRAL INSIGHT")) {
      banner = "⚡ జీవితంలో ఎప్పటికీ మర్చిపోకూడని పాఠం";
    }
    inputHookTitle.value = banner;
    const channelName = (state.currentVideo && state.currentVideo.channel && state.currentVideo.channel !== "Unknown")
      ? `source: @${state.currentVideo.channel}`
      : "";
    inputBadgeText.value = channelName || "source: @inspirewithsai";
    inputStartTime.value = clip.start;
    inputEndTime.value = clip.end;
    updateDurationDisplay();

    // Auto-select clip's relatable visual preset
    const targetPreset = clip.style_preset || "inspire_gold";
    state.stylePreset = targetPreset;
    presetCards.forEach(c => {
      if (c.getAttribute("data-preset") === targetPreset) {
        c.classList.add("active");
      } else {
        c.classList.remove("active");
      }
    });
    applyPresetToMock(targetPreset);

    updatePhoneMock();
    renderSubtitlesList();
    renderOnScreenTextList(clip);
    renderPublishingKit(clip);

    studioSection.style.display = "block";
    resultCard.style.display = "none";

    if (shouldScroll) {
      studioSection.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    if (state.currentVideo) {
      if (state.currentVideo.filename) {
        if (youtubePreviewFrame) {
          youtubePreviewFrame.style.display = "none";
          youtubePreviewFrame.src = "";
        }
        previewVideo.style.display = "block";
        const videoSrc = `/api/media/${encodeURIComponent(state.currentVideo.filename)}`;
        if (previewVideo.getAttribute("data-src") !== videoSrc) {
          previewVideo.src = videoSrc;
          previewVideo.setAttribute("data-src", videoSrc);
        }
        previewVideo.currentTime = clip.start;
        previewVideo.play().catch(e => console.log("Autoplay unmuted notice:", e));
      } else if (state.currentVideo.id) {
        previewVideo.pause();
        previewVideo.style.display = "none";
        if (youtubePreviewFrame) {
          youtubePreviewFrame.style.display = "block";
          const startSec = Math.floor(clip.start);
          const endSec = Math.ceil(clip.end);
          youtubePreviewFrame.src = `https://www.youtube-nocookie.com/embed/${state.currentVideo.id}?start=${startSec}&end=${endSec}&autoplay=1&mute=1&controls=1&loop=1&playlist=${state.currentVideo.id}`;
        }
      }
    }
  }

  function renderHighlightedWords(targetEl, text) {
    targetEl.innerHTML = "";
    const clean = (text || "").trim();
    if (!clean) return;
    const words = clean.split(" ");
    if (words.length > 0) {
      const span = document.createElement("span");
      span.className = "word-highlight";
      span.textContent = words[0];
      targetEl.appendChild(span);
      if (words.length > 1) {
        targetEl.appendChild(document.createTextNode(" " + words.slice(1).join(" ")));
      }
    }
  }

  previewVideo.addEventListener("timeupdate", () => {
    if (!state.selectedClip || !previewVideo.duration) return;
    const cur = previewVideo.currentTime;

    if (cur >= state.selectedClip.end) {
      previewVideo.currentTime = state.selectedClip.start;
      return;
    }
    if (cur < state.selectedClip.start - 0.5) {
      previewVideo.currentTime = state.selectedClip.start;
      return;
    }

    const relSec = cur - state.selectedClip.start;
    const activeSub = state.subtitles.find(s => relSec >= s.start && relSec < s.end);
    if (activeSub && activeSub.text) {
      if (mockSubCard) mockSubCard.style.display = "block";
      renderHighlightedWords(mockSubText, activeSub.text);
    } else {
      if (mockSubCard) mockSubCard.style.display = "none";
    }
  });

  function updatePhoneMock() {
    const rawHook = inputHookTitle.value.trim() || "🔥 HOOK BANNER";
    const words = rawHook.split(/\s+/);
    if (words.length > 2) {
      const mid = Math.ceil(words.length / 2);
      const line1 = escapeHtml(words.slice(0, mid).join(" "));
      const line2 = escapeHtml(words.slice(mid).join(" "));
      const t = PRESET_THEMES[state.stylePreset] || PRESET_THEMES.inspire_gold;
      mockBannerTitle.innerHTML = `<span style="color:${t.titleColor}">${line1}</span><br><span style="color:#FFFFFF">${line2}</span>`;
    } else {
      mockBannerTitle.innerText = rawHook;
    }
    mockBadgeText.innerText = inputBadgeText.value.trim();

    if (state.subtitles.length > 0) {
      renderHighlightedWords(mockSubText, state.subtitles[0].text);
    }
  }

  inputHookTitle.addEventListener("input", updatePhoneMock);
  inputBadgeText.addEventListener("input", updatePhoneMock);

  const PRESET_THEMES = {
    inspire_gold: { border: "#FFD700", badgeBg: "#FFD700", badgeColor: "#0B0E14", titleColor: "#FFD700", highlight: "#FFD700" },
    crimson_energy: { border: "#FF2A55", badgeBg: "#FF2A55", badgeColor: "#FFFFFF", titleColor: "#FF2A55", highlight: "#FF2A55" },
    emerald_growth: { border: "#00F5A0", badgeBg: "#00F5A0", badgeColor: "#04140D", titleColor: "#00F5A0", highlight: "#00F5A0" },
    royal_purple: { border: "#A855F7", badgeBg: "#A855F7", badgeColor: "#FFFFFF", titleColor: "#C084FC", highlight: "#C084FC" },
    neon_cyan: { border: "var(--accent-cyan)", badgeBg: "var(--accent-cyan)", badgeColor: "#000", titleColor: "var(--accent-cyan)", highlight: "var(--accent-cyan)" },
    beast_yellow: { border: "var(--accent-yellow)", badgeBg: "var(--accent-yellow)", badgeColor: "#000", titleColor: "var(--accent-yellow)", highlight: "var(--accent-yellow)" },
    minimal_dark: { border: "rgba(255,255,255,0.4)", badgeBg: "#fff", badgeColor: "#000", titleColor: "#fff", highlight: "#fff" }
  };

  function applyPresetToMock(presetName) {
    const t = PRESET_THEMES[presetName] || PRESET_THEMES.inspire_gold;
    mockBadgeText.style.background = "transparent";
    mockBadgeText.style.color = "#FFFFFF";
    const mockWm = document.getElementById("mockWatermark");
    if (mockWm) mockWm.style.color = t.highlight;
    mockSubCard.querySelector(".word-highlight")?.style.setProperty("color", t.highlight, "important");
    updatePhoneMock();
  }

  presetCards.forEach(card => {
    card.addEventListener("click", () => {
      presetCards.forEach(c => c.classList.remove("active"));
      card.classList.add("active");
      state.stylePreset = card.getAttribute("data-preset");
      applyPresetToMock(state.stylePreset);
    });
  });

  function renderOnScreenTextList(clip) {
    if (!onScreenTextCard || !onScreenTextList) return;
    const ost = clip.on_screen_text || [];
    if (!ost.length) {
      onScreenTextCard.style.display = "none";
      onScreenTextList.innerHTML = "";
      return;
    }
    onScreenTextCard.style.display = "block";
    onScreenTextList.innerHTML = "";
    ost.forEach((item, idx) => {
      const row = document.createElement("div");
      row.className = "sub-row";
      row.innerHTML = `
        <div class="sub-timing">${Number(item.start || 0).toFixed(1)}s - ${Number(item.end || 0).toFixed(1)}s</div>
        <input type="text" class="sub-input" value="${escapeHtml(item.text || "")}">
      `;
      const inp = row.querySelector("input");
      inp.addEventListener("input", (e) => {
        clip.on_screen_text[idx].text = e.target.value;
      });
      onScreenTextList.appendChild(row);
    });
  }

  function renderPublishingKit(clip) {
    if (!publishingKitCard || !publishingKitContent) return;
    const titles = clip.title_options || [];
    const desc = clip.description || "";
    const hashtags = (clip.hashtags || []).join(" ");
    const tags = (clip.tags || []).join(", ");
    const comment = clip.pinned_comment || "";
    const music = clip.music_mood || "";
    const broll = clip.broll || [];
    const editNotes = clip.edit_notes || [];
    const verify = clip.verify_before_publishing;
    const verifyReason = clip.verify_reason || "";

    if (!titles.length && !desc && !hashtags && !comment && !music && !broll.length) {
      publishingKitCard.style.display = "none";
      return;
    }

    publishingKitCard.style.display = "block";
    const copyBtn = (label, txt) =>
      `<button type="button" class="btn-secondary btn-sm btn-copy-kit" data-copy="${escapeHtml(txt)}" style="padding:2px 8px;font-size:0.72rem;"><i class="fa-regular fa-copy"></i> ${label}</button>`;

    let html = "";
    if (verify) {
      html += `<div style="background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.4);color:#fbbf24;padding:8px 10px;border-radius:6px;font-size:0.78rem;">
        <strong><i class="fa-solid fa-triangle-exclamation"></i> Verify before publishing:</strong> ${escapeHtml(verifyReason)}
      </div>`;
    }
    if (titles.length) {
      html += `<div><strong>Title Options:</strong><ul style="margin:4px 0 0 16px;padding:0;">${titles.map(t => `<li style="margin-bottom:4px;">${escapeHtml(t)} ${copyBtn("Copy", t)}</li>`).join("")}</ul></div>`;
    }
    if (desc) {
      html += `<div><strong>Description:</strong> ${copyBtn("Copy", desc)}<div style="color:var(--text-muted);margin-top:3px;">${escapeHtml(desc)}</div></div>`;
    }
    if (hashtags) {
      html += `<div><strong>Hashtags:</strong> ${copyBtn("Copy", hashtags)}<div style="color:#60a5fa;margin-top:3px;">${escapeHtml(hashtags)}</div></div>`;
    }
    if (tags) {
      html += `<div><strong>Tags:</strong> ${copyBtn("Copy", tags)}<div style="color:var(--text-muted);margin-top:3px;">${escapeHtml(tags)}</div></div>`;
    }
    if (comment) {
      html += `<div><strong>Pinned Comment:</strong> ${copyBtn("Copy", comment)}<div style="color:var(--text-muted);margin-top:3px;">${escapeHtml(comment)}</div></div>`;
    }
    if (music) {
      html += `<div><strong>Music Mood:</strong> <span style="color:var(--text-muted);">${escapeHtml(music)}</span></div>`;
    }
    if (broll.length) {
      html += `<div><strong>B-Roll Ideas:</strong><ul style="margin:4px 0 0 16px;padding:0;color:var(--text-muted);">${broll.map(b => `<li>[#${b.segment_id}] ${escapeHtml(b.idea || "")}</li>`).join("")}</ul></div>`;
    }
    if (editNotes.length) {
      html += `<div><strong>Edit Notes:</strong><ul style="margin:4px 0 0 16px;padding:0;color:var(--text-muted);">${editNotes.map(n => `<li>[#${n.segment_id}] ${escapeHtml(n.note || "")}</li>`).join("")}</ul></div>`;
    }

    publishingKitContent.innerHTML = html;
    publishingKitContent.querySelectorAll(".btn-copy-kit").forEach(btn => {
      btn.addEventListener("click", () => {
        navigator.clipboard?.writeText(btn.getAttribute("data-copy") || "");
        btn.innerHTML = '<i class="fa-solid fa-check"></i> Copied';
        setTimeout(() => { btn.innerHTML = '<i class="fa-regular fa-copy"></i> Copy'; }, 1500);
      });
    });
  }

  function renderSubtitlesList() {
    subtitlesList.innerHTML = "";
    if (state.subtitles.length === 0) {
      subtitlesList.innerHTML = `
        <div style="text-align: center; color: var(--text-dim); padding: 1.5rem;">
          No subtitles found. Click "Re-Tanglish" or add lines manually.
        </div>
      `;
      return;
    }

    state.subtitles.forEach((sub, index) => {
      const row = document.createElement("div");
      row.className = "sub-row";
      row.innerHTML = `
        <div class="sub-timing">
          <i class="fa-regular fa-clock"></i> ${sub.start.toFixed(1)}s - ${sub.end.toFixed(1)}s
        </div>
        <input type="text" class="sub-input" value="${escapeHtml(sub.text)}" data-index="${index}">
        <button class="btn-icon-danger" data-index="${index}" title="Delete line">
          <i class="fa-solid fa-trash-can"></i>
        </button>
      `;

      const input = row.querySelector(".sub-input");
      input.addEventListener("input", (e) => {
        state.subtitles[index].text = e.target.value;
        if (index === 0) updatePhoneMock();
      });

      const delBtn = row.querySelector(".btn-icon-danger");
      delBtn.addEventListener("click", () => {
        state.subtitles.splice(index, 1);
        renderSubtitlesList();
      });

      subtitlesList.appendChild(row);
    });
  }

  async function setScriptMode(mode) {
    state.captionMode = mode;

    if (btnScriptTanglish && btnScriptNative) {
      if (mode === "roman") {
        btnScriptTanglish.style.background = "var(--primary)";
        btnScriptTanglish.style.color = "#fff";
        btnScriptNative.style.background = "transparent";
        btnScriptNative.style.color = "var(--text-muted)";
      } else {
        btnScriptNative.style.background = "var(--primary)";
        btnScriptNative.style.color = "#fff";
        btnScriptTanglish.style.background = "transparent";
        btnScriptTanglish.style.color = "var(--text-muted)";
      }
    }

    if (state.subtitles.length > 0) {
      if (mode === "native" && Array.isArray(state.originalSubtitles) && state.originalSubtitles.length > 0) {
        state.subtitles = JSON.parse(JSON.stringify(state.originalSubtitles));
        renderSubtitlesList();
        updatePhoneMock();
        return;
      }
      showProgress("Converting Script", `Switching captions to ${mode === 'roman' ? 'Tanglish (Roman script)' : 'Telugu script'}...`, 50);
      try {
        const res = await fetch("/api/convert-tanglish", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            subtitles: state.subtitles,
            caption_mode: mode
          })
        });
        const data = await res.json();
        hideProgress();
        if (data.success && data.subtitles) {
          state.subtitles = data.subtitles;
          renderSubtitlesList();
          updatePhoneMock();
        } else {
          alert("Failed to convert subtitles: " + (data.error || "Unknown error"));
        }
      } catch (e) {
        hideProgress();
        alert("Error: " + e.message);
      }
    }
  }

  if (btnScriptTanglish) btnScriptTanglish.addEventListener("click", () => setScriptMode("roman"));
  if (btnScriptNative) btnScriptNative.addEventListener("click", () => setScriptMode("native"));

  function shiftAllSubtitles(deltaSec) {
    if (!state.subtitles || state.subtitles.length === 0) return;
    state.subtitles.forEach(s => {
      s.start = Math.max(0, Math.round((parseFloat(s.start || 0) + deltaSec) * 100) / 100);
      s.end = Math.max(s.start + 0.2, Math.round((parseFloat(s.end || 0) + deltaSec) * 100) / 100);
    });
    renderSubtitlesList();
    updatePhoneMock();
  }
  const btnSyncEarlier = document.getElementById("btnSyncEarlier");
  const btnSyncLater = document.getElementById("btnSyncLater");
  const btnSyncGeminiAudio = document.getElementById("btnSyncGeminiAudio");
  if (btnSyncEarlier) btnSyncEarlier.addEventListener("click", () => shiftAllSubtitles(-0.2));
  if (btnSyncLater) btnSyncLater.addEventListener("click", () => shiftAllSubtitles(0.2));
  if (btnSyncGeminiAudio) {
    btnSyncGeminiAudio.addEventListener("click", async () => {
      const s = parseFloat(inputStartTime.value) || 0.0;
      const e = parseFloat(inputEndTime.value) || 0.0;
      if (e <= s) {
        alert("End time must be greater than start time.");
        return;
      }
      showProgress("Transcribing Clip Audio", "Listening to clip audio with Gemini (Telugu + English)...", 40);
      try {
        const res = await fetch("/api/transcribe-clip-audio", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            url: state.currentVideo ? state.currentVideo.url : null,
            filename: state.currentVideo ? state.currentVideo.filename : null,
            start_time: s,
            end_time: e
          })
        });
        const data = await res.json();
        hideProgress();
        if (data.success && data.subtitles) {
          state.subtitles = data.subtitles;
          state.originalSubtitles = JSON.parse(JSON.stringify(data.subtitles));
          state.geminiAudioSynced = true;
          setScriptMode("native");
          renderSubtitlesList();
          updatePhoneMock();
        } else {
          alert("Audio sync failed: " + (data.error || "Unknown error"));
        }
      } catch (err) {
        hideProgress();
        alert("Audio sync error: " + err.message);
      }
    });
  }

  btnReconvertTanglish.addEventListener("click", async () => {
    if (state.subtitles.length === 0) return;
    const captionMode = state.captionMode || "native";
    setScriptMode(captionMode);
  });

  function updateDurationDisplay() {
    const s = parseFloat(inputStartTime.value) || 0.0;
    const e = parseFloat(inputEndTime.value) || 0.0;
    const dur = Math.max(0, e - s);
    durationDisplay.innerText = `${dur.toFixed(1)}s`;

    if (dur > 40.0) {
      durationDisplay.style.color = "var(--accent-red)";
      durationDisplay.innerText = `${dur.toFixed(1)}s (⚠️ Exceeds 40s ideal limit!)`;
    } else {
      durationDisplay.style.color = "var(--accent-yellow)";
    }
  }

  inputStartTime.addEventListener("input", updateDurationDisplay);
  inputEndTime.addEventListener("input", updateDurationDisplay);

  btnRenderShort.addEventListener("click", async () => {
    const s = parseFloat(inputStartTime.value) || 0.0;
    const e = parseFloat(inputEndTime.value) || 0.0;
    const dur = e - s;

    if (dur <= 0) {
      alert("End time must be greater than start time.");
      return;
    }
    if (dur > 60.0) {
      alert("Short form videos must be below 60 seconds. Please adjust end time.");
      return;
    }

    const payload = {
      url: state.currentVideo ? state.currentVideo.url : null,
      filename: state.currentVideo ? state.currentVideo.filename : null,
      start_time: s,
      end_time: e,
      top_hook_banner: inputHookTitle.value.trim(),
      badge_text: inputBadgeText.value.trim(),
      subtitles: state.subtitles,
      on_screen_text: (chkBurnOnScreenText && chkBurnOnScreenText.checked && state.selectedClip && state.selectedClip.on_screen_text) ? state.selectedClip.on_screen_text : [],
      emphasis_words: (state.selectedClip && state.selectedClip.emphasis_words) ? state.selectedClip.emphasis_words : [],
      layout_mode: layoutSelect.value,
      style_preset: state.stylePreset || "inspire_gold",
      caption_mode: state.captionMode || "native",
      gemini_audio_synced: Boolean(state.geminiAudioSynced),
      english_font: (document.getElementById("fontSelect") && document.getElementById("fontSelect").value) || "arial_black",
      clip_metadata: state.selectedClip ? {
        title_options: state.selectedClip.title_options || [],
        description: state.selectedClip.description || "",
        hashtags: state.selectedClip.hashtags || [],
        tags: state.selectedClip.tags || [],
        pinned_comment: state.selectedClip.pinned_comment || "",
        target_audience: state.selectedClip.target_audience || "",
        share_reason: state.selectedClip.share_reason || "",
        broll: state.selectedClip.broll || [],
        music_mood: state.selectedClip.music_mood || "",
        edit_notes: state.selectedClip.edit_notes || [],
        verify_before_publishing: !!state.selectedClip.verify_before_publishing,
        verify_reason: state.selectedClip.verify_reason || "",
        content_risk: state.selectedClip.content_risk || null,
        virality_score: state.selectedClip.virality_score,
        thumbnail_text: state.selectedClip.thumbnail_text || ""
      } : {}
    };

    showProgress("Initializing Render Engine", "Sending render configuration to FFmpeg & Pillow...", 10);

    try {
      const res = await fetch("/api/render-short", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      if (!data.success) {
        hideProgress();
        alert("Failed to start render: " + (data.error || "Unknown error"));
        return;
      }

      pollTaskProgress(data.task_id);
    } catch (err) {
      hideProgress();
      alert("Render error: " + err.message);
    }
  });

  function pollTaskProgress(taskId) {
    if (state.activeTaskInterval) clearInterval(state.activeTaskInterval);

    state.activeTaskInterval = setInterval(async () => {
      try {
        const res = await fetch(`/api/progress/${taskId}`);
        const task = await res.json();

        if (task.status === "error") {
          clearInterval(state.activeTaskInterval);
          hideProgress();
          alert("Rendering error: " + task.error);
          return;
        }

        updateProgressUI(task.progress || 10, task.message || "Processing video...");

        if (task.status === "done" && task.result) {
          clearInterval(state.activeTaskInterval);
          setTimeout(() => {
            hideProgress();
            displayRenderedResult(task.result);
          }, 600);
        }
      } catch (e) {
        console.warn("Polling error:", e);
      }
    }, 750);
  }

  let archiveSelectMode = false;
  let archiveShortsCache = [];
  const selectedArchiveFiles = new Set();

  const btnSelectArchive = document.getElementById("btnSelectArchive");
  const archiveBulkBar = document.getElementById("archiveBulkBar");
  const archiveSelectedCount = document.getElementById("archiveSelectedCount");
  const btnArchiveSelectAll = document.getElementById("btnArchiveSelectAll");
  const btnArchiveClearAll = document.getElementById("btnArchiveClearAll");
  const btnBulkSaveArchive = document.getElementById("btnBulkSaveArchive");
  const btnBulkDeleteArchive = document.getElementById("btnBulkDeleteArchive");
  const btnCancelSelectArchive = document.getElementById("btnCancelSelectArchive");

  function updateArchiveBulkBar() {
    if (archiveBulkBar) {
      archiveBulkBar.style.display = archiveSelectMode ? "flex" : "none";
    }
    if (archiveSelectedCount) {
      archiveSelectedCount.innerText = `${selectedArchiveFiles.size} selected`;
    }
    if (btnSelectArchive) {
      btnSelectArchive.style.borderColor = archiveSelectMode ? "var(--primary)" : "";
      btnSelectArchive.style.color = archiveSelectMode ? "var(--primary)" : "";
    }
  }

  function renderArchiveTiles() {
    if (!libraryGrid) return;
    libraryGrid.innerHTML = "";
    if (archiveShortsCache.length === 0) {
      libraryGrid.innerHTML = `
        <div style="width: 100%; text-align: center; color: var(--text-dim); padding: 2rem;">
          No rendered shorts yet. Select a clip above and click "Export 1080p MP4".
        </div>
      `;
      return;
    }

    archiveShortsCache.forEach(s => {
      const isSelected = selectedArchiveFiles.has(s.filename);
      const card = document.createElement("div");
      card.className = "archive-icon-tile";
      card.style.cssText = `width: 96px; cursor: pointer; display: flex; flex-direction: column; align-items: center; gap: 5px; padding: 6px; border-radius: 10px; background: var(--bg-card); border: 2px solid ${isSelected ? "var(--primary)" : "var(--border)"}; transition: transform 0.15s, border-color 0.15s; position: relative;`;
      const safeVideoUrl = encodeURI(s.video_url || "");
      const safeTitle = escapeHtml(s.title || s.filename || "");
      card.innerHTML = `
        <div style="position: relative; width: 82px; height: 130px; background: #000; border-radius: 7px; overflow: hidden;">
          <video src="${safeVideoUrl}#t=0.5" preload="metadata" muted playsinline style="width: 100%; height: 100%; object-fit: cover; pointer-events: none;"></video>
          <div style="position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; background: ${isSelected ? "rgba(56,189,248,0.22)" : "rgba(0,0,0,0.28)"};">
            <i class="fa-solid ${archiveSelectMode ? (isSelected ? "fa-circle-check" : "fa-regular fa-circle") : "fa-circle-play"}" style="font-size: 1.5rem; color: ${isSelected ? "#38bdf8" : "rgba(255,255,255,0.9)"}; text-shadow: 0 2px 6px rgba(0,0,0,0.8);"></i>
          </div>
          <span style="position: absolute; bottom: 4px; right: 4px; background: rgba(0,0,0,0.75); color: #FFD700; font-size: 0.62rem; font-weight: 700; padding: 1px 5px; border-radius: 4px;">${s.size_mb}MB</span>
        </div>
        <div style="width: 100%; font-size: 0.7rem; font-weight: 600; color: #e2e8f0; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${safeTitle}">
          ${safeTitle}
        </div>
      `;
      card.addEventListener("mouseenter", () => { if (!isSelected) card.style.borderColor = "var(--primary)"; card.style.transform = "translateY(-2px)"; });
      card.addEventListener("mouseleave", () => { card.style.borderColor = isSelected ? "var(--primary)" : "var(--border)"; card.style.transform = "none"; });
      card.addEventListener("click", () => {
        if (archiveSelectMode) {
          if (selectedArchiveFiles.has(s.filename)) {
            selectedArchiveFiles.delete(s.filename);
          } else {
            selectedArchiveFiles.add(s.filename);
          }
          updateArchiveBulkBar();
          renderArchiveTiles();
        } else {
          openArchiveDetailModal(s);
        }
      });
      libraryGrid.appendChild(card);
    });
  }

  if (btnSelectArchive) {
    btnSelectArchive.addEventListener("click", (e) => {
      e.stopPropagation();
      archiveSelectMode = !archiveSelectMode;
      if (!archiveSelectMode) selectedArchiveFiles.clear();
      if (archiveSelectMode && libraryGrid && libraryGrid.style.display === "none") {
        libraryGrid.style.display = "flex";
        if (libraryChevron) libraryChevron.className = "fa-solid fa-chevron-up";
        if (libraryToggleText) libraryToggleText.innerText = "Hide Archive";
      }
      updateArchiveBulkBar();
      renderArchiveTiles();
    });
  }
  if (btnCancelSelectArchive) {
    btnCancelSelectArchive.addEventListener("click", () => {
      archiveSelectMode = false;
      selectedArchiveFiles.clear();
      updateArchiveBulkBar();
      renderArchiveTiles();
    });
  }
  if (btnArchiveSelectAll) {
    btnArchiveSelectAll.addEventListener("click", () => {
      archiveShortsCache.forEach(s => selectedArchiveFiles.add(s.filename));
      updateArchiveBulkBar();
      renderArchiveTiles();
    });
  }
  if (btnArchiveClearAll) {
    btnArchiveClearAll.addEventListener("click", () => {
      selectedArchiveFiles.clear();
      updateArchiveBulkBar();
      renderArchiveTiles();
    });
  }
  if (btnBulkDeleteArchive) {
    btnBulkDeleteArchive.addEventListener("click", async () => {
      const files = Array.from(selectedArchiveFiles);
      if (!files.length) {
        alert("Select at least one clip first.");
        return;
      }
      if (!confirm(`Permanently delete ${files.length} selected short(s)?`)) return;
      btnBulkDeleteArchive.disabled = true;
      try {
        const res = await fetch("/api/rendered-shorts/bulk-delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filenames: files })
        });
        const data = await res.json();
        if (data.success) {
          selectedArchiveFiles.clear();
          archiveSelectMode = false;
          updateArchiveBulkBar();
          await loadRenderedLibrary();
        } else {
          alert(data.error || "Bulk delete failed.");
        }
      } catch (e) {
        alert("Bulk delete error: " + e.message);
      } finally {
        btnBulkDeleteArchive.disabled = false;
      }
    });
  }
  if (btnBulkSaveArchive) {
    btnBulkSaveArchive.addEventListener("click", async () => {
      const files = Array.from(selectedArchiveFiles);
      if (!files.length) {
        alert("Select at least one clip first.");
        return;
      }
      const origHtml = btnBulkSaveArchive.innerHTML;
      btnBulkSaveArchive.disabled = true;
      btnBulkSaveArchive.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Packaging ZIP...';
      try {
        const res = await fetch("/api/rendered-shorts/bulk-download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filenames: files })
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          alert(err.error || "Failed to package selected shorts.");
          return;
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "cutline_shorts_bundle.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
      } catch (e) {
        alert("Bulk download error: " + e.message);
      } finally {
        btnBulkSaveArchive.disabled = false;
        btnBulkSaveArchive.innerHTML = origHtml;
      }
    });
  }

  async function loadRenderedLibrary() {
    if (!libraryGrid) return;
    try {
      const res = await fetch("/api/rendered-shorts");
      const data = await res.json();
      const shorts = data.shorts || [];
      archiveShortsCache = shorts;
      if (libraryCounter) libraryCounter.innerText = `${shorts.length} Ready`;
      updateArchiveBulkBar();
      renderArchiveTiles();
    } catch (e) {
      console.warn("Could not load library:", e);
    }
  }

  const archiveDetailModal = document.getElementById("archiveDetailModal");
  const btnCloseArchiveModal = document.getElementById("btnCloseArchiveModal");
  const archiveModalVideo = document.getElementById("archiveModalVideo");
  const archiveModalTitle = document.getElementById("archiveModalTitle");
  const archiveModalActions = document.getElementById("archiveModalActions");
  const archiveModalDetails = document.getElementById("archiveModalDetails");

  function closeArchiveModal() {
    if (archiveDetailModal) archiveDetailModal.classList.remove("active");
    if (archiveModalVideo) { archiveModalVideo.pause(); archiveModalVideo.src = ""; }
  }
  if (btnCloseArchiveModal) btnCloseArchiveModal.addEventListener("click", closeArchiveModal);
  if (archiveDetailModal) {
    archiveDetailModal.addEventListener("click", (e) => {
      if (e.target === archiveDetailModal) closeArchiveModal();
    });
  }

  function openArchiveDetailModal(s) {
    if (!archiveDetailModal) return;
    const safeVideoUrl = encodeURI(s.video_url || "");
    const safeFilename = escapeHtml(s.filename || "");
    const safeSrtUrl = s.srt_url ? encodeURI(s.srt_url) : "";
    const meta = s.meta || {};

    if (archiveModalTitle) {
      archiveModalTitle.innerHTML = `<i class="fa-solid fa-film" style="color: var(--primary);"></i> ${escapeHtml(s.title || s.filename)}`;
    }
    if (archiveModalVideo) {
      archiveModalVideo.src = safeVideoUrl;
    }
    if (archiveModalActions) {
      archiveModalActions.innerHTML = `
        <a href="${safeVideoUrl}" download="${safeFilename}" class="btn-primary" style="justify-content: center; text-decoration: none; font-size: 0.82rem;">
          <i class="fa-solid fa-download"></i> Download MP4 (${s.size_mb} MB)
        </a>
        ${safeSrtUrl ? `<a href="${safeSrtUrl}" download class="btn-secondary" style="justify-content: center; text-decoration: none; font-size: 0.8rem;"><i class="fa-solid fa-file-lines"></i> Download SRT</a>` : ""}
        <button type="button" id="btnModalDeleteShort" class="btn-secondary" style="justify-content: center; font-size: 0.8rem; color: #ff4d6d; border-color: rgba(255, 77, 109, 0.4);">
          <i class="fa-solid fa-trash-can"></i> Delete Short
        </button>
      `;
      const delBtn = document.getElementById("btnModalDeleteShort");
      if (delBtn) {
        delBtn.addEventListener("click", async () => {
          if (!confirm(`Delete "${s.filename}" permanently?`)) return;
          delBtn.disabled = true;
          delBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Deleting...';
          try {
            const delRes = await fetch(`/api/rendered-shorts/${encodeURIComponent(s.filename)}`, { method: "DELETE" });
            const delData = await delRes.json();
            if (delData.success) {
              closeArchiveModal();
              await loadRenderedLibrary();
            } else {
              alert("Failed to delete: " + (delData.error || "Unknown error"));
              delBtn.disabled = false;
            }
          } catch (err) {
            alert("Delete error: " + err.message);
            delBtn.disabled = false;
          }
        });
      }
    }

    if (archiveModalDetails) {
      const copyBtn = (txt) => `<button type="button" class="btn-secondary btn-sm btn-copy-modal" data-copy="${escapeHtml(txt)}" style="padding: 2px 8px; font-size: 0.72rem;"><i class="fa-regular fa-copy"></i> Copy</button>`;
      let html = `<div style="display:flex;flex-wrap:wrap;gap:8px;padding:10px;background:var(--bg-card);border:1px solid var(--border);border-radius:8px;">
        <span><strong>File:</strong> ${safeFilename}</span>
        ${meta.duration ? `<span>&bull; <strong>Duration:</strong> ${meta.duration}s</span>` : ""}
        ${meta.layout_mode ? `<span>&bull; <strong>Layout:</strong> ${escapeHtml(meta.layout_mode)}</span>` : ""}
        ${meta.style_preset ? `<span>&bull; <strong>Preset:</strong> ${escapeHtml(meta.style_preset)}</span>` : ""}
        ${meta.virality_score != null ? `<span>&bull; <strong>Score:</strong> ${meta.virality_score}/100</span>` : ""}
      </div>`;

      if (meta.top_hook_banner) {
        html += `<div><strong>Top Hook Headline:</strong> ${copyBtn(meta.top_hook_banner)}<div style="color:#FFD700;font-weight:700;margin-top:3px;">${escapeHtml(meta.top_hook_banner)}</div></div>`;
      }
      if (meta.badge_text) {
        html += `<div><strong>Source Attribution:</strong> <span style="color:var(--text-muted);">${escapeHtml(meta.badge_text)}</span></div>`;
      }
      let kitHtml = "";
      if (meta.verify_before_publishing) {
        kitHtml += `<div style="background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.4);color:#fbbf24;padding:8px 10px;border-radius:6px;font-size:0.78rem;"><strong><i class="fa-solid fa-triangle-exclamation"></i> Verify before publishing:</strong> ${escapeHtml(meta.verify_reason || "")}</div>`;
      }
      if (meta.title_options && meta.title_options.length) {
        kitHtml += `<div><strong>Title Options:</strong><ul style="margin:4px 0 0 16px;padding:0;">${meta.title_options.map(t => `<li style="margin-bottom:4px;">${escapeHtml(t)} ${copyBtn(t)}</li>`).join("")}</ul></div>`;
      }
      if (meta.description) {
        kitHtml += `<div><strong>Description:</strong> ${copyBtn(meta.description)}<div style="color:var(--text-muted);margin-top:3px;">${escapeHtml(meta.description)}</div></div>`;
      }
      if (meta.hashtags && meta.hashtags.length) {
        const hs = meta.hashtags.join(" ");
        kitHtml += `<div><strong>Hashtags:</strong> ${copyBtn(hs)}<div style="color:#60a5fa;margin-top:3px;">${escapeHtml(hs)}</div></div>`;
      }
      if (meta.tags && meta.tags.length) {
        const tg = meta.tags.join(", ");
        kitHtml += `<div><strong>Tags:</strong> ${copyBtn(tg)}<div style="color:var(--text-muted);margin-top:3px;">${escapeHtml(tg)}</div></div>`;
      }
      if (meta.pinned_comment) {
        kitHtml += `<div><strong>Pinned Comment:</strong> ${copyBtn(meta.pinned_comment)}<div style="color:var(--text-muted);margin-top:3px;">${escapeHtml(meta.pinned_comment)}</div></div>`;
      }
      if (meta.music_mood) {
        kitHtml += `<div><strong>Music Mood:</strong> <span style="color:var(--text-muted);">${escapeHtml(meta.music_mood)}</span></div>`;
      }
      if (meta.broll && meta.broll.length) {
        kitHtml += `<div><strong>B-Roll Ideas:</strong><ul style="margin:4px 0 0 16px;padding:0;color:var(--text-muted);">${meta.broll.map(b => `<li>[#${b.segment_id}] ${escapeHtml(b.idea || "")}</li>`).join("")}</ul></div>`;
      }
      if (meta.edit_notes && meta.edit_notes.length) {
        kitHtml += `<div><strong>Edit Notes:</strong><ul style="margin:4px 0 0 16px;padding:0;color:var(--text-muted);">${meta.edit_notes.map(n => `<li>[#${n.segment_id}] ${escapeHtml(n.note || "")}</li>`).join("")}</ul></div>`;
      }
      if (!kitHtml) {
        kitHtml = `<div style="color:var(--text-muted);">Older export — full publishing &amp; production metadata is saved automatically for all newly rendered shorts.</div>`;
      }

      html += `
        <div class="subtitles-editor-card" style="margin: 0;">
          <div class="section-title">
            <i class="fa-solid fa-rocket" style="color: var(--tertiary);"></i>
            <span>Publishing &amp; production kit</span>
          </div>
          <div style="font-size: 0.82rem; display: flex; flex-direction: column; gap: 10px;">
            ${kitHtml}
          </div>
        </div>
      `;

      archiveModalDetails.innerHTML = html;
      archiveModalDetails.querySelectorAll(".btn-copy-modal").forEach(btn => {
        btn.addEventListener("click", () => {
          navigator.clipboard?.writeText(btn.getAttribute("data-copy") || "");
          btn.innerHTML = '<i class="fa-solid fa-check"></i> Copied';
          setTimeout(() => { btn.innerHTML = '<i class="fa-regular fa-copy"></i> Copy'; }, 1500);
        });
      });
    }

    archiveDetailModal.classList.add("active");
  }

  if (btnRefreshLibrary) btnRefreshLibrary.addEventListener("click", loadRenderedLibrary);

  function displayRenderedResult(result) {
    const videoUrl = `/api/download/${result.filename}`;
    const srtUrl = `/api/download/${result.srt_filename}`;

    finalRenderedVideo.src = videoUrl;
    resShortTitle.innerText = inputHookTitle.value.trim();
    resShortMeta.innerText = `Duration: ${result.duration}s | 1080x1920 (9:16 Shorts Ratio) | Burned Captions`;

    btnDownloadMp4.href = videoUrl;
    btnDownloadMp4.setAttribute("download", result.filename);

    btnDownloadSrt.href = srtUrl;
    btnDownloadSrt.setAttribute("download", result.srt_filename);

    resultCard.style.display = "block";
    resultCard.scrollIntoView({ behavior: "smooth", block: "start" });
    loadRenderedLibrary();
  }

  btnCreateAnother.addEventListener("click", () => {
    studioSection.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  function showProgress(title, message, percent) {
    progressTitle.innerText = title;
    progressMessage.innerText = message;
    progressBarFill.style.width = `${percent}%`;
    progressPercent.innerText = `${percent}%`;
    progressModal.classList.add("active");
  }

  function updateProgressUI(percent, message) {
    progressBarFill.style.width = `${percent}%`;
    progressPercent.innerText = `${percent}%`;
    if (message) progressMessage.innerText = message;
  }

  function hideProgress() {
    progressModal.classList.remove("active");
    if (state.activeTaskInterval) clearInterval(state.activeTaskInterval);
  }

  function escapeHtml(str) {
    return (str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
});
