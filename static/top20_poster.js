/* CS Manager Save Studio — HLTV Top 20 Poster Studio (2022–2025 Themes)
 * Pure HTML5 Canvas renderer (taint-free) + interactive editor + PNG/HD/Clipboard exporter.
 */

const posterState = {
  initialized: false,
  loaded: false,
  year: null,
  years: [],
  finalized: false,
  top20: [],
  allPlayers: [],
  averages: null,
  basePoster: null,

  // Editable poster fields
  theme: "2025",
  ratingMode: "r2cs2",
  accentColor: "#f0b963",
  rank: 1,
  yearLabel: 2026,
  nickname: "Player",
  realName: "",
  age: 20,
  nationIso2: "",
  teams: "Team",
  footerBrand: "HLTV TOP 20",
  sponsorsText: "CSTV | 1XBET | Skin.Club",
  mvpsText: "",
  evpsText: "",
  firstText: "",
  secondText: "",
  thirdText: "",
  notableText: "",
  stats: {
    kpr: 0.78,
    surviving: 40.0,
    adr: 82.0,
    impact: 1.22,
    kast: 75.0,
    multiKillPct: 19.0,
    roundSwing: 1.85,
    rating: 1.22,
    rating2Cs2: 1.22,
    rating2Csgo: 1.28,
    ratingGame: 1.24,
  },

  // Custom images & transforms
  portraitImg: null,
  portraitScale: 1.0,
  portraitX: 0,
  portraitY: 0,
  portraitFeather: 0.25,
  echo2024: true,
  showSilhouette: true,

  bgImg: null,
  useCustomBg: true,
  bgOpacity: 0.62,
  bgBlur: 0,
  bgDarkness: 0.45,
};

function _tp$(id) {
  return document.getElementById(id);
}

function _tpToast(msg, kind = "ok") {
  if (typeof toast === "function") toast(msg, kind);
}

// ============================================================================
// Vector Flags (Canvas-Native, Zero External Assets)
// ============================================================================

function drawPosterFlag(ctx, isoRaw, x, y, w, h) {
  const iso = String(isoRaw || "").trim().toUpperCase();
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, 3);
  ctx.clip();

  const hStripes = (cols) => {
    const sh = h / cols.length;
    cols.forEach((c, i) => {
      ctx.fillStyle = c;
      ctx.fillRect(x, y + i * sh, w, sh + 0.6);
    });
  };
  const vStripes = (cols) => {
    const sw = w / cols.length;
    cols.forEach((c, i) => {
      ctx.fillStyle = c;
      ctx.fillRect(x + i * sw, y, sw + 0.6, h);
    });
  };
  const nordic = (bg, crossBg, crossInner) => {
    ctx.fillStyle = bg;
    ctx.fillRect(x, y, w, h);
    const cx = x + w * 0.34;
    const cy = y + h * 0.5;
    if (crossInner) {
      ctx.fillStyle = crossBg;
      ctx.fillRect(cx - w * 0.11, y, w * 0.22, h);
      ctx.fillRect(x, cy - h * 0.16, w, h * 0.32);
      ctx.fillStyle = crossInner;
      ctx.fillRect(cx - w * 0.06, y, w * 0.12, h);
      ctx.fillRect(x, cy - h * 0.09, w, h * 0.18);
    } else {
      ctx.fillStyle = crossBg;
      ctx.fillRect(cx - w * 0.08, y, w * 0.16, h);
      ctx.fillRect(x, cy - h * 0.12, w, h * 0.24);
    }
  };

  if (iso === "UA") hStripes(["#0057b7", "#ffd700"]);
  else if (iso === "EE") hStripes(["#0072ce", "#111111", "#ffffff"]);
  else if (iso === "RU") hStripes(["#ffffff", "#0039a6", "#d52b1e"]);
  else if (iso === "PL") hStripes(["#ffffff", "#dc143c"]);
  else if (iso === "DE") hStripes(["#111111", "#dd0000", "#ffce00"]);
  else if (iso === "NL") hStripes(["#ae1c28", "#ffffff", "#21468b"]);
  else if (iso === "HU") hStripes(["#ce2939", "#ffffff", "#477050"]);
  else if (iso === "BG") hStripes(["#ffffff", "#00966e", "#d62612"]);
  else if (iso === "LT") hStripes(["#fdb913", "#006a44", "#c1272d"]);
  else if (iso === "LV") {
    ctx.fillStyle = "#9e3039";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x, y + h * 0.4, w, h * 0.2);
  } else if (iso === "AT") hStripes(["#ed2939", "#ffffff", "#ed2939"]);
  else if (iso === "AR") {
    hStripes(["#74acdf", "#ffffff", "#74acdf"]);
    ctx.fillStyle = "#f6b40e";
    ctx.beginPath();
    ctx.arc(x + w * 0.5, y + h * 0.5, Math.min(w, h) * 0.13, 0, Math.PI * 2);
    ctx.fill();
  } else if (iso === "FR") vStripes(["#002395", "#ffffff", "#ed2939"]);
  else if (iso === "IT") vStripes(["#009246", "#ffffff", "#ce2b37"]);
  else if (iso === "BE") vStripes(["#111111", "#fdda24", "#ef3340"]);
  else if (iso === "RO") vStripes(["#002b7f", "#fcd116", "#ce1126"]);
  else if (iso === "IE") vStripes(["#169b62", "#ffffff", "#ff883e"]);
  else if (iso === "DK") nordic("#c60c30", "#ffffff");
  else if (iso === "SE") nordic("#006aa7", "#fecc00");
  else if (iso === "FI") nordic("#ffffff", "#003580");
  else if (iso === "NO") nordic("#ba0c2f", "#ffffff", "#00205b");
  else if (iso === "IS") nordic("#02529c", "#ffffff", "#dc1e35");
  else if (iso === "CH") {
    ctx.fillStyle = "#d52b1e";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x + w * 0.42, y + h * 0.2, w * 0.16, h * 0.6);
    ctx.fillRect(x + w * 0.26, y + h * 0.4, w * 0.48, h * 0.2);
  } else if (iso === "IL") {
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#0038b8";
    ctx.fillRect(x, y + h * 0.14, w, h * 0.14);
    ctx.fillRect(x, y + h * 0.72, w, h * 0.14);
    ctx.strokeStyle = "#0038b8";
    ctx.lineWidth = 1.4;
    const cx = x + w * 0.5, cy = y + h * 0.5, rr = h * 0.18;
    ctx.beginPath();
    ctx.moveTo(cx, cy - rr);
    ctx.lineTo(cx + rr * 0.86, cy + rr * 0.5);
    ctx.lineTo(cx - rr * 0.86, cy + rr * 0.5);
    ctx.closePath();
    ctx.moveTo(cx, cy + rr);
    ctx.lineTo(cx + rr * 0.86, cy - rr * 0.5);
    ctx.lineTo(cx - rr * 0.86, cy - rr * 0.5);
    ctx.closePath();
    ctx.stroke();
  } else if (iso === "BR") {
    ctx.fillStyle = "#009c3b";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#ffdf00";
    ctx.beginPath();
    ctx.moveTo(x + w * 0.5, y + h * 0.12);
    ctx.lineTo(x + w * 0.88, y + h * 0.5);
    ctx.lineTo(x + w * 0.5, y + h * 0.88);
    ctx.lineTo(x + w * 0.12, y + h * 0.5);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle = "#002776";
    ctx.beginPath();
    ctx.arc(x + w * 0.5, y + h * 0.5, h * 0.2, 0, Math.PI * 2);
    ctx.fill();
  } else if (iso === "US") {
    for (let i = 0; i < 7; i++) {
      ctx.fillStyle = i % 2 === 0 ? "#b22234" : "#ffffff";
      ctx.fillRect(x, y + (i * h) / 7, w, h / 7 + 0.5);
    }
    ctx.fillStyle = "#3c3b6e";
    ctx.fillRect(x, y, w * 0.45, (h * 4) / 7);
  } else if (iso === "CA") {
    vStripes(["#ff0000", "#ffffff", "#ff0000"]);
    ctx.fillStyle = "#ff0000";
    ctx.beginPath();
    ctx.arc(x + w * 0.5, y + h * 0.5, h * 0.17, 0, Math.PI * 2);
    ctx.fill();
  } else if (iso === "GB") {
    ctx.fillStyle = "#012169";
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.moveTo(x, y); ctx.lineTo(x + w, y + h);
    ctx.moveTo(x + w, y); ctx.lineTo(x, y + h);
    ctx.stroke();
    ctx.strokeStyle = "#c8102e";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(x, y); ctx.lineTo(x + w, y + h);
    ctx.moveTo(x + w, y); ctx.lineTo(x, y + h);
    ctx.stroke();
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x + w * 0.41, y, w * 0.18, h);
    ctx.fillRect(x, y + h * 0.36, w, h * 0.28);
    ctx.fillStyle = "#c8102e";
    ctx.fillRect(x + w * 0.44, y, w * 0.12, h);
    ctx.fillRect(x, y + h * 0.41, w, h * 0.18);
  } else if (iso === "CZ") {
    hStripes(["#ffffff", "#d7141a"]);
    ctx.fillStyle = "#11457e";
    ctx.beginPath();
    ctx.moveTo(x, y); ctx.lineTo(x + w * 0.48, y + h * 0.5); ctx.lineTo(x, y + h);
    ctx.closePath();
    ctx.fill();
  } else if (iso === "SK") {
    hStripes(["#ffffff", "#0b4ea2", "#ee1c25"]);
    ctx.fillStyle = "#ee1c25";
    ctx.fillRect(x + w * 0.2, y + h * 0.25, w * 0.22, h * 0.5);
  } else if (iso === "RS") {
    hStripes(["#c6363c", "#0c4076", "#ffffff"]);
  } else if (iso === "HR") {
    hStripes(["#ff0000", "#ffffff", "#171796"]);
  } else if (iso === "BA") {
    ctx.fillStyle = "#002395";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#fecb00";
    ctx.beginPath();
    ctx.moveTo(x + w * 0.25, y); ctx.lineTo(x + w * 0.8, y); ctx.lineTo(x + w * 0.8, y + h);
    ctx.closePath();
    ctx.fill();
  } else if (iso === "TR") {
    ctx.fillStyle = "#e30a17";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#ffffff";
    ctx.beginPath(); ctx.arc(x + w * 0.42, y + h * 0.5, h * 0.25, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#e30a17";
    ctx.beginPath(); ctx.arc(x + w * 0.47, y + h * 0.5, h * 0.2, 0, Math.PI * 2); ctx.fill();
  } else if (iso === "KZ") {
    ctx.fillStyle = "#00afca";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#fec50c";
    ctx.beginPath(); ctx.arc(x + w * 0.5, y + h * 0.48, h * 0.2, 0, Math.PI * 2); ctx.fill();
  } else if (iso === "CN") {
    ctx.fillStyle = "#de2910";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#ffde00";
    ctx.beginPath(); ctx.arc(x + w * 0.24, y + h * 0.3, h * 0.16, 0, Math.PI * 2); ctx.fill();
  } else if (iso === "MN") {
    vStripes(["#c4272f", "#015197", "#c4272f"]);
    ctx.fillStyle = "#f9cf02";
    ctx.fillRect(x + w * 0.1, y + h * 0.25, w * 0.12, h * 0.5);
  } else if (iso === "AU" || iso === "NZ") {
    ctx.fillStyle = "#012169";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#c8102e";
    ctx.fillRect(x + w * 0.18, y, w * 0.08, h * 0.5);
    ctx.fillRect(x, y + h * 0.2, w * 0.44, h * 0.1);
    ctx.fillStyle = iso === "AU" ? "#ffffff" : "#cc142b";
    ctx.beginPath(); ctx.arc(x + w * 0.72, y + h * 0.3, h * 0.1, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(x + w * 0.76, y + h * 0.7, h * 0.1, 0, Math.PI * 2); ctx.fill();
  } else if (iso === "ES") {
    ctx.fillStyle = "#aa151b";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#f1bf00";
    ctx.fillRect(x, y + h * 0.25, w, h * 0.5);
  } else if (iso === "PT") {
    ctx.fillStyle = "#ff0000";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#006600";
    ctx.fillRect(x, y, w * 0.4, h);
  } else if (iso === "JP") {
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#bc002d";
    ctx.beginPath(); ctx.arc(x + w * 0.5, y + h * 0.5, h * 0.28, 0, Math.PI * 2); ctx.fill();
  } else if (iso === "KR") {
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#cd2e3a";
    ctx.beginPath(); ctx.arc(x + w * 0.5, y + h * 0.5, h * 0.25, Math.PI, 0); ctx.fill();
    ctx.fillStyle = "#0047a0";
    ctx.beginPath(); ctx.arc(x + w * 0.5, y + h * 0.5, h * 0.25, 0, Math.PI); ctx.fill();
  } else if (iso === "BY") {
    hStripes(["#c8313e", "#c8313e", "#4aa657"]);
  } else if (iso === "MK") {
    ctx.fillStyle = "#d20000";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#ffe600";
    ctx.beginPath(); ctx.arc(x + w * 0.5, y + h * 0.5, h * 0.22, 0, Math.PI * 2); ctx.fill();
  } else {
    ctx.fillStyle = "#26344d";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#cbd5e1";
    ctx.font = `700 ${Math.round(h * 0.6)}px "Segoe UI", sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(iso || "--", x + w * 0.5, y + h * 0.55);
  }
  ctx.strokeStyle = "rgba(255,255,255,0.22)";
  ctx.lineWidth = 1;
  ctx.strokeRect(x, y, w, h);
  ctx.restore();
}

// ============================================================================
// Canvas Helpers & Themes
// ============================================================================

const POSTER_THEMES = {
  "2025": {
    bgTop: "#17110a",
    bgBot: "#090705",
    panelBg: "rgba(20, 14, 9, 0.72)",
    panelBorder: "rgba(240, 185, 99, 0.42)",
    accent: "#f0be6d",
    accentDim: "rgba(240, 190, 109, 0.28)",
    barBg: "rgba(255, 255, 255, 0.08)",
    barFill: "#d6cec4",
    ratingGood: "#f0be6d",
    ratingMid: "#d99b4e",
    textMain: "#f8f4ed",
    textMuted: "#cbc2b6",
    divider: "/",
  },
  "2024": {
    bgTop: "#131315",
    bgBot: "#080809",
    panelBg: "rgba(18, 18, 21, 0.76)",
    panelBorder: "rgba(255, 255, 255, 0.14)",
    accent: "#f2c379",
    accentDim: "rgba(242, 195, 121, 0.35)",
    barBg: "rgba(255, 255, 255, 0.08)",
    barFill: "#d2d5dc",
    ratingGood: "#7ed926",
    ratingMid: "#d9a936",
    textMain: "#f5f5f7",
    textMuted: "#c2c5ce",
    divider: "//",
  },
  "2023": {
    bgTop: "#161922",
    bgBot: "#0b0d12",
    panelBg: "rgba(17, 20, 28, 0.80)",
    panelBorder: "rgba(240, 194, 120, 0.65)",
    accent: "#efc78a",
    accentDim: "rgba(239, 199, 138, 0.35)",
    barBg: "rgba(255, 255, 255, 0.09)",
    barFill: "#9aa5be",
    ratingGood: "#73d61e",
    ratingMid: "#d9a936",
    textMain: "#f6f7fb",
    textMuted: "#c6ccd8",
    divider: "//",
  },
  "2022": {
    bgTop: "#1d2a45",
    bgBot: "#0e1526",
    panelBg: "rgba(17, 25, 44, 0.78)",
    panelBorder: "rgba(165, 192, 232, 0.22)",
    accent: "#efb568",
    accentDim: "rgba(239, 181, 104, 0.35)",
    barBg: "rgba(255, 255, 255, 0.09)",
    barFill: "#b5cbe3",
    ratingGood: "#76d820",
    ratingMid: "#d9a936",
    textMain: "#f3f6fc",
    textMuted: "#c6d2e4",
    divider: "//",
  },
};

function _tpLines(txt, maxLines = 12) {
  return String(txt || "")
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, maxLines);
}

function _tpDrawFittedText(ctx, text, x, y, maxW, fontSpec, color, align = "left") {
  ctx.save();
  ctx.font = fontSpec;
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  let out = String(text || "");
  if (ctx.measureText(out).width > maxW && maxW > 20) {
    while (out.length > 3 && ctx.measureText(out + "...").width > maxW) {
      out = out.slice(0, -1);
    }
    out = out.trimEnd() + "...";
  }
  ctx.fillText(out, x, y);
  ctx.restore();
}

function _tpDrawTrophyIcon(ctx, x, y, size, color) {
  ctx.save();
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(x - size * 0.42, y - size * 0.42);
  ctx.lineTo(x + size * 0.42, y - size * 0.42);
  ctx.lineTo(x + size * 0.28, y + size * 0.05);
  ctx.lineTo(x - size * 0.28, y + size * 0.05);
  ctx.closePath();
  ctx.fill();
  ctx.fillRect(x - size * 0.09, y + size * 0.05, size * 0.18, size * 0.25);
  ctx.fillRect(x - size * 0.28, y + size * 0.28, size * 0.56, size * 0.11);
  ctx.restore();
}

function _tpDrawSectionHeader(ctx, title, x, y, width, themeId, accent) {
  ctx.save();
  ctx.font = '800 17px "Bahnschrift", "Segoe UI", sans-serif';
  const tw = ctx.measureText(title).width;
  if (themeId === "2025") {
    const bw = tw + 24;
    ctx.fillStyle = "rgba(18, 12, 8, 0.94)";
    ctx.strokeStyle = accent;
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.roundRect(x, y - 14, bw, 26, 4);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = accent;
    ctx.textBaseline = "middle";
    ctx.fillText(title, x + 12, y - 0.5);
    ctx.beginPath();
    ctx.moveTo(x + bw + 6, y - 1);
    ctx.lineTo(x + width, y - 1);
    ctx.strokeStyle = "rgba(240, 185, 99, 0.35)";
    ctx.lineWidth = 1;
    ctx.stroke();
  } else {
    ctx.fillStyle = "#ffffff";
    ctx.textBaseline = "middle";
    ctx.fillText(title, x, y);
    if (themeId === "2024") {
      ctx.fillStyle = accent;
      ctx.fillRect(x, y + 12, Math.min(width * 0.25, tw + 16), 2);
    }
  }
  ctx.restore();
}

function _tpHexToRgba(hex, alpha) {
  const m = String(hex || "#f0b963").replace("#", "");
  if (m.length !== 6) return `rgba(240,185,99,${alpha})`;
  const r = parseInt(m.slice(0, 2), 16);
  const g = parseInt(m.slice(2, 4), 16);
  const b = parseInt(m.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

function _tpDrawPortraitLayer(ctx, img, dx, dy, dw, dh, monoEcho, feather) {
  if (!img) return;
  const off = document.createElement("canvas");
  off.width = Math.max(2, Math.round(dw));
  off.height = Math.max(2, Math.round(dh));
  const octx = off.getContext("2d");
  if (monoEcho) {
    octx.filter = "grayscale(100%) contrast(115%) brightness(92%)";
  }
  octx.drawImage(img, 0, 0, off.width, off.height);
  octx.filter = "none";

  // Bottom + subtle side alpha feather so raw rectangular photos blend seamlessly
  const fade = Math.max(0.05, Math.min(0.65, Number(feather ?? 0.25)));
  octx.globalCompositeOperation = "destination-in";
  const gBot = octx.createLinearGradient(0, 0, 0, off.height);
  gBot.addColorStop(0, "rgba(0,0,0,1)");
  gBot.addColorStop(Math.max(0.25, 1 - fade), "rgba(0,0,0,1)");
  gBot.addColorStop(1, "rgba(0,0,0,0)");
  octx.fillStyle = gBot;
  octx.fillRect(0, 0, off.width, off.height);

  if (fade > 0.12) {
    const gSide = octx.createLinearGradient(0, 0, off.width, 0);
    gSide.addColorStop(0, "rgba(0,0,0,0)");
    gSide.addColorStop(0.12, "rgba(0,0,0,1)");
    gSide.addColorStop(0.92, "rgba(0,0,0,1)");
    gSide.addColorStop(1, "rgba(0,0,0,0)");
    octx.fillStyle = gSide;
    octx.fillRect(0, 0, off.width, off.height);
  }
  ctx.drawImage(off, dx, dy);
}

function _tpDrawSilhouetteFallback(ctx, x, y, w, h, accent, teamTag) {
  ctx.save();
  const cx = x + w * 0.54;
  const grad = ctx.createRadialGradient(cx, y + h * 0.28, 30, cx, y + h * 0.45, w * 0.72);
  grad.addColorStop(0, _tpHexToRgba(accent, 0.26));
  grad.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = grad;
  ctx.fillRect(x, y, w, h);

  // Stylized player bust silhouette
  ctx.fillStyle = "rgba(18, 22, 30, 0.92)";
  ctx.strokeStyle = _tpHexToRgba(accent, 0.45);
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(cx, y + h * 0.22, 74, 92, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(cx - 190, y + h * 0.95);
  ctx.quadraticCurveTo(cx - 170, y + h * 0.42, cx - 52, y + h * 0.36);
  ctx.lineTo(cx + 52, y + h * 0.36);
  ctx.quadraticCurveTo(cx + 175, y + h * 0.42, cx + 195, y + h * 0.95);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Jersey accent stripe + hint text
  ctx.fillStyle = _tpHexToRgba(accent, 0.25);
  ctx.fillRect(cx - 95, y + h * 0.52, 190, 8);
  ctx.fillStyle = "rgba(255,255,255,0.42)";
  ctx.font = '700 18px "Bahnschrift", "Segoe UI", sans-serif';
  ctx.textAlign = "center";
  ctx.fillText(String(teamTag || "PLAYER").slice(0, 14).toUpperCase(), cx, y + h * 0.62);
  ctx.font = '500 13px "Segoe UI", sans-serif';
  ctx.fillStyle = "rgba(255,255,255,0.34)";
  ctx.fillText("Drop or paste (Ctrl+V) portrait PNG", cx, y + h * 0.67);
  ctx.restore();
}

function renderTop20PosterToCanvas(targetCanvas, targetW = 1200, targetH = 1380) {
  if (!targetCanvas) return;
  const W = 1200;
  const H = 1380;
  targetCanvas.width = targetW;
  targetCanvas.height = targetH;

  const ctx = targetCanvas.getContext("2d");
  ctx.save();
  ctx.scale(targetW / W, targetH / H);

  const st = posterState;
  const themeId = POSTER_THEMES[st.theme] ? st.theme : "2025";
  const th = POSTER_THEMES[themeId];
  const accent = st.accentColor || th.accent;

  // 1. Base Background + Glow
  const bgG = ctx.createLinearGradient(0, 0, W, H);
  bgG.addColorStop(0, th.bgTop);
  bgG.addColorStop(1, th.bgBot);
  ctx.fillStyle = bgG;
  ctx.fillRect(0, 0, W, H);

  // Ambient bokeh / arena glow
  const glowR = ctx.createRadialGradient(930, 360, 40, 930, 360, 620);
  glowR.addColorStop(0, _tpHexToRgba(accent, themeId === "2022" ? 0.14 : 0.26));
  glowR.addColorStop(0.55, _tpHexToRgba(accent, 0.06));
  glowR.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = glowR;
  ctx.fillRect(0, 0, W, H);

  // Custom Background Photo (only drawn when Use Custom BG is checked)
  const hasCustomBg = Boolean(st.useCustomBg && st.bgImg);
  if (hasCustomBg) {
    ctx.save();
    ctx.globalAlpha = Math.max(0.05, Math.min(1, Number(st.bgOpacity ?? 0.62)));
    if ((st.bgBlur || 0) > 0) ctx.filter = `blur(${Number(st.bgBlur)}px)`;
    const scaleCover = Math.max(W / st.bgImg.width, H / st.bgImg.height);
    const bw = st.bgImg.width * scaleCover;
    const bh = st.bgImg.height * scaleCover;
    ctx.drawImage(st.bgImg, (W - bw) * 0.5, (H - bh) * 0.5, bw, bh);
    ctx.filter = "none";
    ctx.restore();

    const darkAlpha = Math.max(0, Math.min(0.92, Number(st.bgDarkness ?? 0.45)));
    const vig = ctx.createLinearGradient(0, 0, W, 0);
    vig.addColorStop(0, `rgba(10, 8, 6, ${Math.min(0.95, darkAlpha + 0.32)})`);
    vig.addColorStop(0.62, `rgba(10, 8, 6, ${darkAlpha})`);
    vig.addColorStop(1, `rgba(10, 8, 6, ${Math.max(0.15, darkAlpha - 0.18)})`);
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, W, H);
  } else {
    // Subtle bokeh particles when custom BG is off or not set
    ctx.save();
    for (let i = 0; i < 24; i++) {
      const bx = 700 + ((i * 97) % 480);
      const by = 90 + ((i * 173) % 1160);
      const br = 3 + ((i * 7) % 9);
      ctx.fillStyle = _tpHexToRgba(accent, 0.08 + (i % 4) * 0.04);
      ctx.beginPath();
      ctx.arc(bx, by, br, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  // 2024 Monochrome Portrait Echo behind cards
  if (themeId === "2024" && st.echo2024 && st.portraitImg) {
    ctx.save();
    ctx.globalAlpha = 0.22;
    const ew = 520;
    const eh = (st.portraitImg.height / st.portraitImg.width) * ew;
    _tpDrawPortraitLayer(ctx, st.portraitImg, 470, 35, ew, Math.min(720, eh), true, 0.35);
    ctx.restore();
  }

  // 2. Right Side Portrait Cutout & Ghost Rank
  if (themeId === "2023") {
    ctx.save();
    ctx.font = '900 220px "Bahnschrift", "Impact", sans-serif';
    ctx.fillStyle = "rgba(255,255,255,0.035)";
    ctx.textAlign = "center";
    ctx.fillText(`#${st.rank}`, 980, 1085);
    ctx.restore();
  }

  const pZoneX = 690;
  const pZoneY = 85;
  const pZoneW = 500;
  const pZoneH = 910;
  if (st.portraitImg) {
    const baseFit = Math.min(pZoneW / st.portraitImg.width, pZoneH / st.portraitImg.height) * 1.15;
    const sc = baseFit * (Number(st.portraitScale) || 1.0);
    const pw = st.portraitImg.width * sc;
    const ph = st.portraitImg.height * sc;
    const px = pZoneX + (pZoneW - pw) * 0.5 + Number(st.portraitX || 0);
    const py = pZoneY + Math.max(0, pZoneH - ph) * 0.35 + Number(st.portraitY || 0);
    _tpDrawPortraitLayer(ctx, st.portraitImg, px, py, pw, ph, false, st.portraitFeather);
  } else if (st.showSilhouette && !(hasCustomBg && themeId === "2025")) {
    _tpDrawSilhouetteFallback(ctx, pZoneX, pZoneY + 30, pZoneW, pZoneH - 80, accent, st.teams.split("•")[0]);
  }

  // Seamless full-width bottom fade + soft radial rank vignette (zero rectangular seam)
  const botWash = ctx.createLinearGradient(0, 920, 0, H);
  botWash.addColorStop(0, "rgba(0,0,0,0)");
  botWash.addColorStop(1, "rgba(6,6,8,0.52)");
  ctx.fillStyle = botWash;
  ctx.fillRect(0, 920, W, H - 920);

  const rankGlow = ctx.createRadialGradient(975, 1140, 20, 975, 1140, 380);
  rankGlow.addColorStop(0, "rgba(6,6,8,0.74)");
  rankGlow.addColorStop(0.65, "rgba(6,6,8,0.34)");
  rankGlow.addColorStop(1, "rgba(6,6,8,0)");
  ctx.fillStyle = rankGlow;
  ctx.fillRect(580, 760, 620, H - 760);

  // 2023 Signature Left Outer Card Frame
  if (themeId === "2023") {
    ctx.save();
    ctx.fillStyle = "rgba(14, 17, 25, 0.80)";
    ctx.strokeStyle = "rgba(255,255,255,0.22)";
    ctx.lineWidth = 1.5;
    ctx.fillRect(36, 28, 718, 1300);
    ctx.strokeRect(36, 28, 718, 1300);
    // Gold top & bottom center wedges
    ctx.fillStyle = accent;
    ctx.fillRect(36, 28, 718, 5);
    ctx.fillRect(36, 1323, 718, 5);
    ctx.beginPath();
    ctx.moveTo(285, 28); ctx.lineTo(505, 28); ctx.lineTo(485, 39); ctx.lineTo(305, 39);
    ctx.closePath(); ctx.fill();
    ctx.beginPath();
    ctx.moveTo(285, 1328); ctx.lineTo(505, 1328); ctx.lineTo(485, 1317); ctx.lineTo(305, 1317);
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }

  // Left Column Geometry
  const L = 56;
  const LW = themeId === "2023" ? 678 : 720;

  // 3. Header Block (Nickname + Flag + Real Name + Age + Teams)
  const nickText = themeId === "2025" ? String(st.nickname || "").toUpperCase() : String(st.nickname || "");
  if (themeId === "2025") {
    const hdrG = ctx.createLinearGradient(L, 38, L + 540, 178);
    hdrG.addColorStop(0, "rgba(24, 17, 10, 0.92)");
    hdrG.addColorStop(1, "rgba(42, 31, 18, 0.45)");
    ctx.save();
    ctx.fillStyle = hdrG;
    ctx.strokeStyle = _tpHexToRgba(accent, 0.48);
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.roundRect(L, 36, 560, 146, 8);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
    _tpDrawFittedText(ctx, nickText, L + 22, 86, 515, '900 72px "Bahnschrift", "Arial Black", sans-serif', accent, "left");
    drawPosterFlag(ctx, st.nationIso2, L + 22, 137, 32, 21);
    const meta = [st.realName, st.age ? `${st.age} years` : "", st.teams].filter(Boolean).join("  •  ");
    _tpDrawFittedText(ctx, meta, L + 66, 148, 470, '500 20px "Segoe UI", sans-serif', th.textMain, "left");
  } else if (themeId === "2022") {
    const hdrG = ctx.createLinearGradient(L, 34, L + 580, 172);
    hdrG.addColorStop(0, "rgba(18, 28, 49, 0.88)");
    hdrG.addColorStop(1, "rgba(28, 42, 72, 0.35)");
    ctx.fillStyle = hdrG;
    ctx.fillRect(L, 34, 620, 138);
    _tpDrawFittedText(ctx, nickText, L + 18, 86, 580, '900 74px "Bahnschrift", "Segoe UI", sans-serif', accent, "left");
    drawPosterFlag(ctx, st.nationIso2, L + 18, 132, 34, 22);
    const meta = [st.realName, st.age ? `${st.age} years` : "", st.teams].filter(Boolean).join("  •  ");
    _tpDrawFittedText(ctx, meta, L + 64, 143, 535, '500 20px "Segoe UI", sans-serif', th.textMain, "left");
  } else {
    _tpDrawFittedText(ctx, nickText, L, 84, LW - 20, '900 78px "Bahnschrift", "Segoe UI", sans-serif', accent, "left");
    drawPosterFlag(ctx, st.nationIso2, L, 134, 34, 22);
    const meta = [st.realName, st.age ? `${st.age} years` : "", st.teams].filter(Boolean).join("  •  ");
    _tpDrawFittedText(ctx, meta, L + 46, 145, LW - 60, '500 20px "Segoe UI", sans-serif', th.textMain, "left");
  }

  // 4. MVP & EVP Awards
  const mvpY = 208;
  const colGap = 20;
  const mvpW = Math.round(LW * 0.42);
  const evpW = LW - mvpW - colGap;
  _tpDrawSectionHeader(ctx, "MVP AWARDS", L, mvpY, mvpW, themeId, accent);
  _tpDrawSectionHeader(ctx, "EVP AWARDS", L + mvpW + colGap, mvpY, evpW, themeId, accent);

  const mvpBoxY = mvpY + 20;
  const mvpItems = _tpLines(st.mvpsText, 12);
  const evpItems = _tpLines(st.evpsText, 12);
  const _awPerCol = (arr) => Math.ceil(arr.length / (arr.length > 3 ? 2 : 1));
  const maxAwardRows = Math.max(_awPerCol(mvpItems), _awPerCol(evpItems), 1);
  const awardRowStep = maxAwardRows >= 5 ? 17.5 : maxAwardRows >= 4 ? 19.5 : 24;
  const awardBoxH = Math.max(92, Math.round(maxAwardRows * awardRowStep + 22));
  [
    { x: L, w: mvpW, items: mvpItems },
    { x: L + mvpW + colGap, w: evpW, items: evpItems },
  ].forEach((blk) => {
    ctx.save();
    ctx.fillStyle = th.panelBg;
    ctx.strokeStyle = th.panelBorder;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.roundRect(blk.x, mvpBoxY, blk.w, awardBoxH, 5);
    ctx.fill();
    ctx.stroke();

    const list = blk.items;
    const cols = list.length > 3 ? 2 : 1;
    const perCol = Math.ceil(list.length / cols);
    const cw = (blk.w - 22) / cols;
    const rowStep = perCol >= 5 ? 17.5 : perCol >= 4 ? 19.5 : 24;
    const fontSz = perCol >= 5 ? "13px" : perCol >= 4 ? "13.5px" : "14.5px";
    list.forEach((ev, idx) => {
      const ci = Math.floor(idx / perCol);
      const ri = idx % perCol;
      const ex = blk.x + 12 + ci * cw;
      const ey = mvpBoxY + 17 + ri * rowStep;
      ctx.fillStyle = accent;
      ctx.fillRect(ex, ey - 6, 3, 12);
      _tpDrawFittedText(ctx, ev, ex + 9, ey, cw - 14, `600 ${fontSz} "Segoe UI", sans-serif`, th.textMain, "left");
    });
    ctx.restore();
  });

  // 5. Event Placings / Notable Team Achievements
  const plHeadY = mvpBoxY + awardBoxH + 28;
  const plTitle = themeId === "2024" ? "EVENT PLACINGS" : "NOTABLE TEAM ACHIEVEMENTS";
  _tpDrawSectionHeader(ctx, plTitle, L, plHeadY, LW, themeId, accent);

  const plCols = [
    { label: "1ST", label23: "1st", num: "1", items: _tpLines(st.firstText, 12), color: "#f2c15a", bg23: ["rgba(189,144,58,0.42)", "rgba(86,67,30,0.12)"] },
    { label: "2ND", label23: "2nd", num: "2", items: _tpLines(st.secondText, 12), color: "#d4d8e2", bg23: ["rgba(182,188,200,0.34)", "rgba(70,75,85,0.12)"] },
    { label: "3RD", label23: "3rd", num: "3", items: _tpLines(st.thirdText, 12), color: "#d88a4a", bg23: ["rgba(176,104,50,0.40)", "rgba(78,44,22,0.12)"] },
  ];
  const maxPlRows = Math.max(5, plCols[0].items.length, plCols[1].items.length, plCols[2].items.length);
  const plStep = maxPlRows >= 10 ? 16 : maxPlRows >= 7 ? 18 : 21;
  const plFont = maxPlRows >= 9 ? '500 12px "Segoe UI", sans-serif' : maxPlRows >= 7 ? '500 13px "Segoe UI", sans-serif' : '500 14px "Segoe UI", sans-serif';
  const plBoxY = plHeadY + 20;
  const plBoxH = Math.max(166, Math.round(54 + maxPlRows * plStep + 10));
  ctx.save();
  ctx.fillStyle = th.panelBg;
  ctx.strokeStyle = th.panelBorder;
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.roundRect(L, plBoxY, LW, plBoxH, 5);
  ctx.fill();
  ctx.stroke();

  const pColW = LW / 3;
  plCols.forEach((col, i) => {
    const cx = L + i * pColW;
    if (themeId === "2023") {
      const cg = ctx.createLinearGradient(cx, plBoxY, cx + pColW, plBoxY);
      cg.addColorStop(0, col.bg23[0]);
      cg.addColorStop(1, col.bg23[1]);
      ctx.fillStyle = cg;
      ctx.fillRect(cx + 1, plBoxY + 1, pColW - 2, plBoxH - 2);
    }
    if (i > 0) {
      ctx.strokeStyle = "rgba(255,255,255,0.08)";
      ctx.beginPath();
      ctx.moveTo(cx, plBoxY + 12);
      ctx.lineTo(cx, plBoxY + plBoxH - 12);
      ctx.stroke();
    }
    if (themeId === "2024" || themeId === "2025") {
      ctx.fillStyle = col.color;
      ctx.beginPath();
      ctx.roundRect(cx + 14, plBoxY + 13, 22, 22, 5);
      ctx.fill();
      ctx.fillStyle = "#111";
      ctx.font = '900 14px "Segoe UI", sans-serif';
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(col.num, cx + 25, plBoxY + 24.5);
      ctx.fillStyle = col.color;
      ctx.font = '800 18px "Bahnschrift", "Segoe UI", sans-serif';
      ctx.textAlign = "left";
      ctx.fillText(col.label, cx + 44, plBoxY + 24.5);
    } else {
      _tpDrawTrophyIcon(ctx, cx + 24, plBoxY + 25, 16, col.color);
      ctx.fillStyle = col.color;
      ctx.font = '800 19px "Bahnschrift", "Segoe UI", sans-serif';
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      ctx.fillText(themeId === "2023" ? col.label23 : col.label, cx + 38, plBoxY + 25);
    }

    const evList = col.items.length ? col.items : ["-"];
    evList.forEach((ev, idx) => {
      _tpDrawFittedText(ctx, ev, cx + 15, plBoxY + 52 + idx * plStep, pColW - 24, plFont, th.textMain, "left");
    });
  });
  ctx.restore();

  // 6. Personal Stats Bars
  const psHeadY = plBoxY + plBoxH + 28;
  _tpDrawSectionHeader(ctx, "PERSONAL STATS", L, psHeadY, LW, themeId, accent);

  const s = st.stats;
  const avg = st.averages || { kpr: 0.67, surviving: 31.0, adr: 73.0, impact: 1.05, kast: 71.0, multiKillPct: 16.8, roundSwing: 0.0, rating: 1.04, rating2Cs2: 1.04, rating2Csgo: 1.10 };
  const activeRating = st.ratingMode === "game10" ? Number(s.ratingGame ?? s.rating) : st.ratingMode === "r2csgo" ? Number(s.rating2Csgo ?? s.rating) : Number(s.rating2Cs2 ?? s.rating);
  const avgRating = st.ratingMode === "game10" ? Number(avg.rating || 1.0) : st.ratingMode === "r2csgo" ? Number(avg.rating2Csgo || 1.06) : Number(avg.rating2Cs2 || 1.0);

  const statRows = themeId === "2025"
    ? [
        { label: "KPR", val: Number(s.kpr), fmt: (v) => v.toFixed(2), avg: avg.kpr || 0.67, span: 0.30 },
        { label: "SURVIVING", val: Number(s.surviving), fmt: (v) => `${v.toFixed(1)}%`, avg: avg.surviving || 31.0, span: 24.0 },
        { label: "ADR", val: Number(s.adr), fmt: (v) => v.toFixed(1), avg: avg.adr || 73.0, span: 35.0 },
        { label: "MULTI-KILLS", val: Number(s.multiKillPct), fmt: (v) => `${v.toFixed(1)}%`, avg: avg.multiKillPct || 16.8, span: 12.0 },
        { label: "KAST", val: Number(s.kast), fmt: (v) => `${v.toFixed(1)}%`, avg: avg.kast || 71.0, span: 18.0 },
        { label: "ROUND SWING", val: Number(s.roundSwing), fmt: (v) => `${v >= 0 ? "+" : ""}${v.toFixed(2)}%`, avg: avg.roundSwing || 0.0, span: 5.5 },
        { label: "RATING", val: activeRating, fmt: (v) => v.toFixed(2), avg: avgRating, span: 0.45, isRating: true },
      ]
    : [
        { label: "KPR", val: Number(s.kpr), fmt: (v) => v.toFixed(2), avg: avg.kpr || 0.67, span: 0.30 },
        { label: "SURVIVING", val: Number(s.surviving), fmt: (v) => `${v.toFixed(1)}%`, avg: avg.surviving || 31.0, span: 24.0 },
        { label: "ADR", val: Number(s.adr), fmt: (v) => v.toFixed(1), avg: avg.adr || 73.0, span: 35.0 },
        { label: "IMPACT", val: Number(s.impact), fmt: (v) => v.toFixed(2), avg: avg.impact || 1.05, span: 0.65 },
        { label: "KAST", val: Number(s.kast), fmt: (v) => `${v.toFixed(1)}%`, avg: avg.kast || 71.0, span: 18.0 },
        { label: "RATING", val: activeRating, fmt: (v) => v.toFixed(2), avg: avgRating, span: 0.45, isRating: true },
      ];

  const psBoxY = psHeadY + 20;
  const psBoxH = themeId === "2025" ? 250 : 236;
  ctx.save();
  ctx.fillStyle = th.panelBg;
  ctx.strokeStyle = th.panelBorder;
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.roundRect(L, psBoxY, LW, psBoxH, 5);
  ctx.fill();
  ctx.stroke();

  const barX = L + 165;
  const barW = LW - 265;
  const avgX = barX + barW * 0.5;
  const topPad = 32;
  const rowH = (psBoxH - topPad - 12) / statRows.length;

  ctx.fillStyle = "rgba(255,255,255,0.68)";
  ctx.font = '700 12.5px "Segoe UI", sans-serif';
  ctx.textAlign = "center";
  ctx.fillText("AVERAGE", avgX, psBoxY + 19);

  statRows.forEach((row, idx) => {
    const ry = psBoxY + topPad + idx * rowH + rowH * 0.5;
    ctx.fillStyle = th.textMuted;
    ctx.font = '700 15px "Bahnschrift", "Segoe UI", sans-serif';
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(row.label, L + 16, ry);

    const bh = rowH * 0.56;
    ctx.fillStyle = th.barBg;
    ctx.beginPath();
    ctx.roundRect(barX, ry - bh * 0.5, barW, bh, 3);
    ctx.fill();

    const norm = Math.max(0.08, Math.min(0.98, 0.5 + ((row.val - row.avg) / row.span) * 0.44));
    const fillW = barW * norm;
    const gBar = ctx.createLinearGradient(barX, 0, barX + fillW, 0);
    if (row.isRating) {
      const good = row.val >= row.avg ? th.ratingGood : th.ratingMid;
      gBar.addColorStop(0, _tpHexToRgba(good, 0.25));
      gBar.addColorStop(1, good);
    } else {
      gBar.addColorStop(0, "rgba(255,255,255,0.08)");
      gBar.addColorStop(1, th.barFill);
    }
    ctx.fillStyle = gBar;
    ctx.beginPath();
    ctx.roundRect(barX, ry - bh * 0.5, fillW, bh, 3);
    ctx.fill();

    ctx.fillStyle = "#ffffff";
    ctx.font = '700 15px "Segoe UI", sans-serif';
    ctx.textAlign = "left";
    ctx.fillText(row.fmt(row.val), barX + fillW + 10, ry);
  });

  // Vertical AVERAGE reference line across all bars
  ctx.strokeStyle = "rgba(255, 255, 255, 0.65)";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(avgX, psBoxY + 24);
  ctx.lineTo(avgX, psBoxY + psBoxH - 12);
  ctx.stroke();
  ctx.restore();

  // 7. Notable Stats (2-Column Bullets)
  const nsHeadY = psBoxY + psBoxH + 28;
  _tpDrawSectionHeader(ctx, "NOTABLE STATS", L, nsHeadY, LW, themeId, accent);

  const nsBoxY = nsHeadY + 20;
  const nsMaxBottom = themeId === "2022" ? 1258 : themeId === "2023" ? 1304 : 1344;
  const nsBoxH = Math.max(190, nsMaxBottom - nsBoxY);
  ctx.save();
  ctx.fillStyle = th.panelBg;
  ctx.strokeStyle = th.panelBorder;
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.roundRect(L, nsBoxY, LW, nsBoxH, 5);
  ctx.fill();
  ctx.stroke();

  const bullets = _tpLines(st.notableText, 24);
  const halfN = Math.ceil(bullets.length / 2);
  const maxRows = Math.max(halfN, 1);
  const bStep = Math.min(31, (nsBoxH - 26) / maxRows);
  const bColW = (LW - 34) / 2;
  const bFont = bStep < 22 ? '500 13.5px "Segoe UI", sans-serif' : '500 15px "Segoe UI", sans-serif';

  bullets.forEach((bTxt, idx) => {
    const col = idx < halfN ? 0 : 1;
    const row = col === 0 ? idx : idx - halfN;
    const bx = L + 16 + col * (bColW + 12);
    const by = nsBoxY + 22 + row * bStep;
    ctx.fillStyle = accent;
    ctx.beginPath();
    ctx.arc(bx + 4, by, 3, 0, Math.PI * 2);
    ctx.fill();
    _tpDrawFittedText(ctx, bTxt, bx + 14, by, bColW - 18, bFont, th.textMain, "left");
  });
  ctx.restore();

  // 8. Bottom Right Rank Badge (#RANK), Event Title & Sponsors
  const rcX = 975;
  ctx.save();
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  if (themeId === "2022") {
    ctx.font = '900 120px "Bahnschrift", "Impact", sans-serif';
    ctx.lineWidth = 5;
    ctx.strokeStyle = accent;
    ctx.shadowColor = _tpHexToRgba(accent, 0.75);
    ctx.shadowBlur = 22;
    ctx.strokeText(`#${st.rank}`, rcX, 1085);
    ctx.shadowBlur = 0;
    ctx.fillStyle = "#162038";
    ctx.fillText(`#${st.rank}`, rcX, 1085);
  } else {
    ctx.font = '900 126px "Bahnschrift", "Impact", sans-serif';
    ctx.fillStyle = accent;
    ctx.shadowColor = "rgba(0,0,0,0.65)";
    ctx.shadowBlur = 18;
    ctx.fillText(`#${st.rank}`, rcX, 1085);
    ctx.shadowBlur = 0;
    if (themeId === "2023") {
      ctx.fillStyle = _tpHexToRgba(accent, 0.65);
      ctx.fillRect(rcX - 88, 1152, 176, 2);
    }
  }

  const yrStr = `${st.footerBrand || "HLTV TOP 20"} ${th.divider} ${st.yearLabel}`;
  ctx.fillStyle = "#ffffff";
  ctx.font = '700 20px "Bahnschrift", "Segoe UI", sans-serif';
  ctx.fillText(yrStr, rcX, themeId === "2022" ? 1178 : 1192);

  // Sponsors strip (3 boxed logos for 2022, inline crisp badge row for 2023/2024/2025)
  const spItems = String(st.sponsorsText || "")
    .split("|")
    .map((x) => x.trim())
    .filter(Boolean)
    .slice(0, 3);
  if (spItems.length) {
    if (themeId === "2022") {
      const boxW = 352;
      const boxGap = 16;
      const startX = L;
      const boxY = 1280;
      for (let i = 0; i < 3; i++) {
        const bx = startX + i * (boxW + boxGap);
        ctx.fillStyle = "rgba(18, 26, 46, 0.92)";
        ctx.strokeStyle = "rgba(255,255,255,0.16)";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.roundRect(bx, boxY, boxW, 64, 4);
        ctx.fill();
        ctx.stroke();
        if (spItems[i]) {
          ctx.fillStyle = "#ffffff";
          ctx.font = '800 24px "Bahnschrift", "Segoe UI", sans-serif';
          ctx.fillText(spItems[i], bx + boxW * 0.5, boxY + 33);
        }
      }
    } else if (themeId === "2023") {
      ctx.fillStyle = "rgba(12, 14, 20, 0.92)";
      ctx.strokeStyle = "rgba(255,255,255,0.22)";
      ctx.beginPath();
      ctx.roundRect(800, 1228, 350, 62, 5);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#ffffff";
      ctx.font = '800 22px "Bahnschrift", "Segoe UI", sans-serif';
      ctx.fillText(spItems.join("    "), rcX, 1260);
    } else {
      ctx.fillStyle = "#ffffff";
      ctx.font = '800 20px "Bahnschrift", "Segoe UI", sans-serif';
      ctx.fillText(spItems.join("   •   "), rcX, 1246);
    }
  }
  ctx.restore();

  ctx.restore();
}

// ============================================================================
// UI State Sync, Data Loading & Controls
// ============================================================================

function _tpApplyPosterPayload(p) {
  if (!p) return;
  posterState.basePoster = p;
  posterState.rank = Number(p.rank || 1);
  posterState.yearLabel = Number(p.year || posterState.year || 2026);
  posterState.nickname = p.nickname || "";
  posterState.realName = p.realName || "";
  posterState.age = Number(p.age || 20);
  posterState.nationIso2 = p.nationIso2 || "";
  posterState.teams = p.teams || "Free Agent";
  posterState.mvpsText = (p.mvps || []).join("\n");
  posterState.evpsText = (p.evps || []).join("\n");
  posterState.firstText = (p.placings?.first || []).join("\n");
  posterState.secondText = (p.placings?.second || []).join("\n");
  posterState.thirdText = (p.placings?.third || []).join("\n");
  posterState.notableText = (p.notableStats || []).join("\n");
  posterState.stats = { ...(p.stats || {}) };
  _tpFillInputsFromState();
  _tpRender();
}

function _tpFillInputsFromState() {
  const s = posterState;
  const setVal = (id, v) => {
    const el = _tp$(id);
    if (el) el.value = v ?? "";
  };
  setVal("tpRank", s.rank);
  setVal("tpYearLabel", s.yearLabel);
  setVal("tpTheme", s.theme);
  setVal("tpRatingMode", s.ratingMode);
  setVal("tpAccentColor", s.accentColor);
  setVal("tpNickname", s.nickname);
  setVal("tpRealName", s.realName);
  setVal("tpAge", s.age);
  setVal("tpNationIso2", s.nationIso2);
  setVal("tpTeams", s.teams);
  setVal("tpFooterBrand", s.footerBrand);
  setVal("tpSponsorsText", s.sponsorsText);
  setVal("tpMvpsText", s.mvpsText);
  setVal("tpEvpsText", s.evpsText);
  setVal("tpFirstText", s.firstText);
  setVal("tpSecondText", s.secondText);
  setVal("tpThirdText", s.thirdText);
  setVal("tpNotableText", s.notableText);

  setVal("tpStatKpr", s.stats.kpr ?? 0);
  setVal("tpStatSurviving", s.stats.surviving ?? 0);
  setVal("tpStatAdr", s.stats.adr ?? 0);
  setVal("tpStatImpact", s.stats.impact ?? 0);
  setVal("tpStatKast", s.stats.kast ?? 0);
  setVal("tpStatMulti", s.stats.multiKillPct ?? 0);
  setVal("tpStatSwing", s.stats.roundSwing ?? 0);
  const shownR = s.ratingMode === "game10" ? s.stats.ratingGame : s.ratingMode === "r2csgo" ? s.stats.rating2Csgo : s.stats.rating2Cs2;
  setVal("tpStatRating", Number(shownR ?? s.stats.rating ?? 0).toFixed(2));
}

function _tpReadInputsIntoState() {
  const s = posterState;
  const val = (id, def = "") => (_tp$(id) ? _tp$(id).value : def);
  s.theme = val("tpTheme", "2025");
  s.ratingMode = val("tpRatingMode", "r2cs2");
  s.accentColor = val("tpAccentColor", "#f0be6d");
  s.rank = Math.max(1, Number(val("tpRank", 1) || 1));
  s.yearLabel = Number(val("tpYearLabel", 2026) || 2026);
  s.nickname = val("tpNickname", "");
  s.realName = val("tpRealName", "");
  s.age = Number(val("tpAge", 20) || 20);
  s.nationIso2 = val("tpNationIso2", "").toUpperCase();
  s.teams = val("tpTeams", "");
  s.footerBrand = val("tpFooterBrand", "HLTV TOP 20");
  s.sponsorsText = val("tpSponsorsText", "");
  s.mvpsText = val("tpMvpsText", "");
  s.evpsText = val("tpEvpsText", "");
  s.firstText = val("tpFirstText", "");
  s.secondText = val("tpSecondText", "");
  s.thirdText = val("tpThirdText", "");
  s.notableText = val("tpNotableText", "");

  s.stats.kpr = Number(val("tpStatKpr", 0) || 0);
  s.stats.surviving = Number(val("tpStatSurviving", 0) || 0);
  s.stats.adr = Number(val("tpStatAdr", 0) || 0);
  s.stats.impact = Number(val("tpStatImpact", 0) || 0);
  s.stats.kast = Number(val("tpStatKast", 0) || 0);
  s.stats.multiKillPct = Number(val("tpStatMulti", 0) || 0);
  s.stats.roundSwing = Number(val("tpStatSwing", 0) || 0);
  const rNum = Number(val("tpStatRating", 1.0) || 0);
  if (s.ratingMode === "game10") s.stats.ratingGame = rNum;
  else if (s.ratingMode === "r2csgo") s.stats.rating2Csgo = rNum;
  else s.stats.rating2Cs2 = rNum;

  s.portraitScale = Number(val("tpPortScale", 1) || 1);
  s.portraitX = Number(val("tpPortX", 0) || 0);
  s.portraitY = Number(val("tpPortY", 0) || 0);
  s.portraitFeather = Number(val("tpPortFeather", 0.25) || 0);
  s.echo2024 = _tp$("tpEcho2024") ? _tp$("tpEcho2024").checked : true;
  s.showSilhouette = _tp$("tpShowSilhouette") ? _tp$("tpShowSilhouette").checked : true;
  s.useCustomBg = _tp$("tpUseCustomBg") ? _tp$("tpUseCustomBg").checked : true;
  s.bgOpacity = Number(val("tpBgOpacity", 0.62) || 0);
  s.bgBlur = Number(val("tpBgBlur", 0) || 0);
  s.bgDarkness = Number(val("tpBgDarkness", 0.45) || 0);
}

function _tpRender() {
  renderTop20PosterToCanvas(_tp$("tpCanvas"), 1200, 1380);
}

function _tpPopulatePickers() {
  const yrSel = _tp$("tpYearSelect");
  if (yrSel) {
    yrSel.innerHTML = (posterState.years || [])
      .map((y) => `<option value="${y}" ${y === posterState.year ? "selected" : ""}>${y}</option>`)
      .join("");
  }

  const selPid = posterState.basePoster?.playerId || 0;
  const pSel = _tp$("tpPlayerSelect");
  if (pSel) {
    const q = (_tp$("tpPlayerSearch")?.value || "").trim().toLowerCase();
    const t20Opts = (posterState.top20 || [])
      .filter((r) => !q || r.name.toLowerCase().includes(q) || r.teamName.toLowerCase().includes(q))
      .map((r) => `<option value="${r.playerId}" ${r.playerId === selPid ? "selected" : ""}>#${r.rank} ${r.name} (${r.teamName} • ${Number(r.rating).toFixed(2)})</option>`)
      .join("");
    const t20Set = new Set((posterState.top20 || []).map((r) => r.playerId));
    const otherOpts = (posterState.allPlayers || [])
      .filter((r) => !t20Set.has(r.playerId) && (!q || r.name.toLowerCase().includes(q) || r.teamName.toLowerCase().includes(q)))
      .slice(0, 80)
      .map((r) => `<option value="${r.playerId}" ${r.playerId === selPid ? "selected" : ""}>${r.name} (${r.teamName} • ${Number(r.rating).toFixed(2)})</option>`)
      .join("");
    pSel.innerHTML =
      (t20Opts ? `<optgroup label="Top 20 (${posterState.year})">${t20Opts}</optgroup>` : "") +
      (otherOpts ? `<optgroup label="Other Active Players">${otherOpts}</optgroup>` : "");
  }
}

async function studioLoadTop20Poster(year = null, playerId = null) {
  try {
    const qs = new URLSearchParams();
    if (year) qs.set("year", String(year));
    if (playerId) qs.set("player_id", String(playerId));
    const qStr = qs.toString();
    const res = await api(`/api/studio/top20/poster${qStr ? `?${qStr}` : ""}`);
    if (!res.loaded) return;
    posterState.loaded = true;
    posterState.year = res.year;
    posterState.years = res.years || [];
    posterState.finalized = Boolean(res.finalized);
    posterState.top20 = res.top20 || [];
    posterState.allPlayers = res.allPlayers || [];
    posterState.averages = res.averages || null;
    if (_tp$("tpStatusNote")) {
      _tp$("tpStatusNote").textContent = `${res.finalized ? "Finalized Top 20" : "Projected Top 20"} • ${res.year} (${res.poster?.stats?.maps || 0} maps for ${res.poster?.nickname || "—"})`;
    }
    _tpApplyPosterPayload(res.poster);
    _tpPopulatePickers();
  } catch (err) {
    _tpToast(`Poster load failed: ${err.message}`, "err");
  }
}

function _tpLoadImageFile(file, targetKind) {
  if (!file || !file.type.startsWith("image/")) {
    _tpToast("Please select a PNG/JPG/WebP image file.", "err");
    return;
  }
  const reader = new FileReader();
  reader.onload = () => {
    const img = new Image();
    img.onload = () => {
      if (targetKind === "bg") {
        posterState.bgImg = img;
        posterState.useCustomBg = true;
        if (_tp$("tpUseCustomBg")) _tp$("tpUseCustomBg").checked = true;
        _tpToast(`Loaded custom background (${img.width}×${img.height})`, "ok");
      } else {
        posterState.portraitImg = img;
        _tpToast(`Loaded player portrait (${img.width}×${img.height})`, "ok");
      }
      _tpRender();
    };
    img.src = String(reader.result);
  };
  reader.readAsDataURL(file);
}

function _tpLoadImageUrl(rawUrl, targetKind) {
  const clean = String(rawUrl || "").trim();
  if (!clean) {
    _tpToast("Paste an image URL first.", "err");
    return;
  }
  const isData = clean.startsWith("data:image/");
  const isHttp = /^https?:\/\//i.test(clean);
  if (!isData && !isHttp) {
    _tpToast("URL must start with http://, https://, or data:image/", "err");
    return;
  }
  const src = isData ? clean : `/api/studio/proxy-image?url=${encodeURIComponent(clean)}`;
  const img = new Image();
  img.onload = () => {
    if (targetKind === "bg") {
      posterState.bgImg = img;
      posterState.useCustomBg = true;
      if (_tp$("tpUseCustomBg")) _tp$("tpUseCustomBg").checked = true;
      _tpToast(`Loaded background from URL (${img.width}×${img.height})`, "ok");
    } else {
      posterState.portraitImg = img;
      _tpToast(`Loaded portrait from URL (${img.width}×${img.height})`, "ok");
    }
    _tpRender();
  };
  img.onerror = () => {
    _tpToast("Could not load image URL (host blocked hotlinking, invalid URL, or not an image).", "err");
  };
  img.src = src;
}

function _tpDownloadPng(w, h, suffix) {
  const tmp = document.createElement("canvas");
  renderTop20PosterToCanvas(tmp, w, h);
  const link = document.createElement("a");
  const safeName = (posterState.nickname || "player").replace(/[^a-z0-9_-]+/gi, "_");
  link.download = `top20_${posterState.yearLabel}_rank${posterState.rank}_${safeName}_${posterState.theme}${suffix}.png`;
  link.href = tmp.toDataURL("image/png");
  link.click();
  _tpToast(`Exported ${w}×${h} PNG poster`, "ok");
}

async function _tpCopyPngToClipboard() {
  try {
    const tmp = document.createElement("canvas");
    renderTop20PosterToCanvas(tmp, 1200, 1380);
    const blob = await new Promise((resolve) => tmp.toBlob(resolve, "image/png"));
    if (!blob || !navigator.clipboard?.write) {
      throw new Error("Clipboard image write not supported in this browser");
    }
    await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
    _tpToast("Copied poster PNG to clipboard!", "ok");
  } catch (err) {
    _tpToast(`Copy failed: ${err.message}`, "err");
  }
}

function studioInitTop20Poster() {
  if (posterState.initialized) return;
  posterState.initialized = true;

  _tp$("tpYearSelect")?.addEventListener("change", () => {
    const yr = Number(_tp$("tpYearSelect").value || 0);
    if (yr) studioLoadTop20Poster(yr, null);
  });

  _tp$("tpPlayerSelect")?.addEventListener("change", () => {
    const pid = Number(_tp$("tpPlayerSelect").value || 0);
    if (pid) studioLoadTop20Poster(posterState.year, pid);
  });

  _tp$("tpPlayerSearch")?.addEventListener("input", () => _tpPopulatePickers());

  const stepTop20 = (delta) => {
    if (!posterState.top20.length) return;
    const curPid = posterState.basePoster?.playerId || 0;
    let idx = posterState.top20.findIndex((r) => r.playerId === curPid);
    if (idx < 0) idx = 0;
    const nextIdx = (idx + delta + posterState.top20.length) % posterState.top20.length;
    studioLoadTop20Poster(posterState.year, posterState.top20[nextIdx].playerId);
  };
  _tp$("btnTpPrevRank")?.addEventListener("click", () => stepTop20(-1));
  _tp$("btnTpNextRank")?.addEventListener("click", () => stepTop20(1));

  // Theme change updates default accent palette automatically unless user tweaks afterward
  _tp$("tpTheme")?.addEventListener("change", () => {
    const tid = _tp$("tpTheme").value;
    const th = POSTER_THEMES[tid];
    if (th && _tp$("tpAccentColor")) {
      _tp$("tpAccentColor").value = th.accent;
    }
    _tpReadInputsIntoState();
    _tpRender();
  });

  _tp$("tpRatingMode")?.addEventListener("change", () => {
    const mode = _tp$("tpRatingMode").value;
    posterState.ratingMode = mode;
    const s = posterState.stats;
    const r = mode === "game10" ? s.ratingGame : mode === "r2csgo" ? s.rating2Csgo : s.rating2Cs2;
    if (_tp$("tpStatRating")) _tp$("tpStatRating").value = Number(r ?? 1.0).toFixed(2);
    _tpRender();
  });

  const liveIds = [
    "tpAccentColor", "tpRank", "tpYearLabel", "tpNickname", "tpRealName", "tpAge",
    "tpNationIso2", "tpTeams", "tpFooterBrand", "tpSponsorsText",
    "tpMvpsText", "tpEvpsText", "tpFirstText", "tpSecondText", "tpThirdText", "tpNotableText",
    "tpStatKpr", "tpStatSurviving", "tpStatAdr", "tpStatImpact", "tpStatKast",
    "tpStatMulti", "tpStatSwing", "tpStatRating",
    "tpPortScale", "tpPortX", "tpPortY", "tpPortFeather", "tpEcho2024", "tpShowSilhouette", "tpUseCustomBg",
    "tpBgOpacity", "tpBgBlur", "tpBgDarkness",
  ];
  liveIds.forEach((id) => {
    const el = _tp$(id);
    if (!el) return;
    const evName = el.type === "checkbox" || el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(evName, () => {
      _tpReadInputsIntoState();
      _tpRender();
    });
  });

  // Portrait & Custom BG File Inputs + Drag/Drop
  _tp$("tpPortFile")?.addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (f) _tpLoadImageFile(f, "portrait");
  });
  _tp$("tpBgFile")?.addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (f) _tpLoadImageFile(f, "bg");
  });
  _tp$("btnTpClearPort")?.addEventListener("click", () => {
    posterState.portraitImg = null;
    if (_tp$("tpPortFile")) _tp$("tpPortFile").value = "";
    _tpRender();
  });
  _tp$("btnTpClearBg")?.addEventListener("click", () => {
    posterState.bgImg = null;
    if (_tp$("tpBgFile")) _tp$("tpBgFile").value = "";
    if (_tp$("tpBgUrl")) _tp$("tpBgUrl").value = "";
    _tpRender();
  });
  _tp$("btnTpLoadPortUrl")?.addEventListener("click", () => _tpLoadImageUrl(_tp$("tpPortUrl")?.value, "portrait"));
  _tp$("btnTpLoadBgUrl")?.addEventListener("click", () => _tpLoadImageUrl(_tp$("tpBgUrl")?.value, "bg"));
  _tp$("tpPortUrl")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      _tpLoadImageUrl(_tp$("tpPortUrl")?.value, "portrait");
    }
  });
  _tp$("tpBgUrl")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      _tpLoadImageUrl(_tp$("tpBgUrl")?.value, "bg");
    }
  });

  const wireDrop = (id, kind) => {
    const dz = _tp$(id);
    if (!dz) return;
    dz.addEventListener("dragover", (e) => {
      e.preventDefault();
      dz.classList.add("dragover");
    });
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", (e) => {
      e.preventDefault();
      dz.classList.remove("dragover");
      const f = e.dataTransfer?.files?.[0];
      if (f) _tpLoadImageFile(f, kind);
    });
  };
  wireDrop("tpPortDrop", "portrait");
  wireDrop("tpBgDrop", "bg");

  // Ctrl+V paste portrait when Poster Studio is active
  document.addEventListener("paste", (e) => {
    const panel = _tp$("stSub-stTop20Poster");
    if (!panel || !panel.classList.contains("active")) return;
    const item = Array.from(e.clipboardData?.items || []).find((it) => it.type.startsWith("image/"));
    if (item) {
      const f = item.getAsFile();
      if (f) _tpLoadImageFile(f, "portrait");
    }
  });

  _tp$("btnTpExportPng")?.addEventListener("click", () => _tpDownloadPng(1200, 1380, ""));
  _tp$("btnTpExportHd")?.addEventListener("click", () => _tpDownloadPng(2000, 2300, "_HD"));
  _tp$("btnTpCopyPng")?.addEventListener("click", () => _tpCopyPngToClipboard());
  _tp$("btnTpResetSave")?.addEventListener("click", () => {
    if (posterState.basePoster) {
      _tpApplyPosterPayload(posterState.basePoster);
      _tpToast("Reset text/stats back to save data", "ok");
    }
  });
}

function studioResetPosterCache() {
  posterState.loaded = false;
}

window.studioLoadTop20Poster = studioLoadTop20Poster;
window.studioInitTop20Poster = studioInitTop20Poster;
window.studioResetPosterCache = studioResetPosterCache;

studioInitTop20Poster();
