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
    stylePreset: "inspire_gold",
    captionMode: "roman",
    layoutMode: "blur_bg",
    activeTaskInterval: null
  };

  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabContents = {
    youtube: document.getElementById("tabYoutube"),
    upload: document.getElementById("tabUpload"),
    demo: document.getElementById("tabDemo")
  };

  const youtubeUrlInput = document.getElementById("youtubeUrlInput");
  const btnAnalyzeUrl = document.getElementById("btnAnalyzeUrl");
  const videoFileInput = document.getElementById("videoFileInput");
  const btnUploadVideo = document.getElementById("btnUploadVideo");
  const btnRunDemo = document.getElementById("btnRunDemo");
  const sampleChipLocal = document.getElementById("sampleChipLocal");
  const durationSelect = document.getElementById("durationSelect");
  const layoutSelect = document.getElementById("layoutSelect");
  const captionModeSelect = document.getElementById("captionModeSelect");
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

  btnSettings.addEventListener("click", () => settingsModal.classList.add("active"));
  const closeSettings = () => settingsModal.classList.remove("active");
  btnCloseSettings.addEventListener("click", closeSettings);
  btnCancelSettings.addEventListener("click", closeSettings);

  btnSaveSettings.addEventListener("click", async () => {
    const key = inputGeminiApiKey.value.trim();
    const cookiesText = cookiesTextInput ? cookiesTextInput.value.trim() : "";
    try {
      if (cookiesText) {
        await fetch("/api/save-cookies", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cookies: cookiesText })
        });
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

  btnAnalyzeUrl.addEventListener("click", async () => {
    const url = youtubeUrlInput.value.trim();
    if (!url) {
      alert("Please paste a valid YouTube URL.");
      return;
    }

    showProgress("Analyzing YouTube Video", "Extracting video metadata, transcript, and viral moments (30-40s)...", 20);

    try {
      const targetDur = parseFloat(durationSelect.value) || 35.0;
      const captionMode = captionModeSelect ? captionModeSelect.value : "native";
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

  btnRunDemo.addEventListener("click", runLocalDemo);
  sampleChipLocal.addEventListener("click", () => {
    youtubeUrlInput.value = "https://www.youtube.com/watch?v=BQO7qvAxLxg";
    btnAnalyzeUrl.click();
  });

  btnUploadVideo.addEventListener("click", async () => {
    const file = videoFileInput.files[0];
    if (!file) {
      alert("Please select a video file to upload.");
      return;
    }

    const formData = new FormData();
    formData.append("video", file);
    if (captionModeSelect) {
      formData.append("caption_mode", captionModeSelect.value);
    }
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

    if (currentEditingClipTitle) {
      currentEditingClipTitle.innerText = clip.title || `Clip (${clip.duration}s)`;
    }

    let banner = clip.top_banner_text || "";
    if (!banner || banner.includes("వైరల్ ఇన్‌సైట్") || banner.includes("VIRAL INSIGHT")) {
      banner = "⚡ జీవితంలో ఎప్పటికీ మర్చిపోకూడని పాఠం";
    }
    inputHookTitle.value = banner;
    inputBadgeText.value = clip.badge_text || "💡 ప్రో సీక్రెట్";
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

    updatePhoneMock();
    renderSubtitlesList();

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
    mockBannerTitle.innerText = inputHookTitle.value.trim() || "🔥 HOOK BANNER";
    mockBadgeText.innerText = inputBadgeText.value.trim() || "💡 PRO SECRET";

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
    mockTopBanner.style.borderColor = t.border;
    mockBadgeText.style.background = t.badgeBg;
    mockBadgeText.style.color = t.badgeColor;
    mockBannerTitle.style.color = t.titleColor;
    mockSubCard.querySelector(".word-highlight")?.style.setProperty("color", t.highlight, "important");
  }

  presetCards.forEach(card => {
    card.addEventListener("click", () => {
      presetCards.forEach(c => c.classList.remove("active"));
      card.classList.add("active");
      state.stylePreset = card.getAttribute("data-preset");
      applyPresetToMock(state.stylePreset);
    });
  });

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
    if (captionModeSelect) captionModeSelect.value = mode;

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

  btnReconvertTanglish.addEventListener("click", async () => {
    if (state.subtitles.length === 0) return;
    const captionMode = state.captionMode || (captionModeSelect ? captionModeSelect.value : "roman");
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
      layout_mode: layoutSelect.value,
      style_preset: state.stylePreset || "inspire_gold",
      caption_mode: state.captionMode || (captionModeSelect ? captionModeSelect.value : "roman")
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

  async function loadRenderedLibrary() {
    if (!libraryGrid) return;
    try {
      const res = await fetch("/api/rendered-shorts");
      const data = await res.json();
      const shorts = data.shorts || [];
      if (libraryCounter) libraryCounter.innerText = `${shorts.length} Ready`;
      libraryGrid.innerHTML = "";

      if (shorts.length === 0) {
        libraryGrid.innerHTML = `
          <div style="grid-column: 1/-1; text-align: center; color: var(--text-dim); padding: 2rem;">
            No rendered shorts yet. Select a clip above and click "Render 9:16 Short".
          </div>
        `;
        return;
      }

      shorts.forEach(s => {
        const card = document.createElement("div");
        card.className = "archive-item-card";
        card.style.cssText = "display: flex; gap: 14px; background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 12px; align-items: center; width: 100%; box-sizing: border-box;";
        const safeVideoUrl = encodeURI(s.video_url || "");
        const safeFilename = escapeHtml(s.filename || "");
        const safeTitle = escapeHtml(s.title || "");
        const safeSrtUrl = s.srt_url ? encodeURI(s.srt_url) : "";
        card.innerHTML = `
          <div style="width: 76px; height: 124px; flex-shrink: 0; background: #000; border-radius: 6px; overflow: hidden;">
            <video src="${safeVideoUrl}" controls playsinline style="width: 100%; height: 100%; object-fit: cover;"></video>
          </div>
          <div style="flex: 1; min-width: 0;">
            <div style="font-size: 0.72rem; color: #FFD700; font-weight: 700; margin-bottom: 4px;">
              <i class="fa-solid fa-box-archive"></i> Saved Export &bull; 1080×1920
            </div>
            <h4 style="font-size: 0.92rem; font-weight: 600; color: #fff; margin: 0 0 6px 0; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;">${safeTitle}</h4>
            <div style="font-size: 0.75rem; color: var(--text-dim);">
              Size: ${s.size_mb} MB &bull; MP4
            </div>
          </div>
          <div style="display: flex; flex-direction: column; gap: 6px; flex-shrink: 0;">
            <a href="${safeVideoUrl}" download="${safeFilename}" class="btn-primary" style="font-size: 0.75rem; padding: 6px 14px; text-decoration: none; justify-content: center;">
              <i class="fa-solid fa-download"></i> MP4
            </a>
            ${safeSrtUrl ? `
              <a href="${safeSrtUrl}" download class="btn-secondary" style="font-size: 0.75rem; padding: 4px 10px; text-decoration: none; justify-content: center;">
                <i class="fa-solid fa-file-lines"></i> SRT
              </a>
            ` : ""}
            <button class="btn-secondary btn-delete-archive" data-filename="${safeFilename}" style="font-size: 0.75rem; padding: 4px 10px; color: #ff4d6d; border-color: rgba(255, 77, 109, 0.4); cursor: pointer;" title="Delete this short">
              <i class="fa-solid fa-trash-can"></i> Delete
            </button>
          </div>
        `;
        libraryGrid.appendChild(card);
      });

      libraryGrid.querySelectorAll(".btn-delete-archive").forEach(btn => {
        btn.addEventListener("click", async (e) => {
          e.preventDefault();
          e.stopPropagation();
          const fname = btn.dataset.filename;
          if (!fname) return;
          if (!confirm(`Are you sure you want to delete "${fname}"? This will permanently remove the short.`)) {
            return;
          }
          btn.disabled = true;
          btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
          try {
            const delRes = await fetch(`/api/rendered-shorts/${encodeURIComponent(fname)}`, {
              method: "DELETE"
            });
            const delData = await delRes.json();
            if (delData.success) {
              await loadRenderedLibrary();
            } else {
              alert("Failed to delete clip: " + (delData.error || "Unknown error"));
              btn.disabled = false;
              btn.innerHTML = '<i class="fa-solid fa-trash-can"></i>';
            }
          } catch (err) {
            alert("Delete request error: " + err.message);
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-trash-can"></i>';
          }
        });
      });
    } catch (e) {
      console.warn("Could not load library:", e);
    }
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
