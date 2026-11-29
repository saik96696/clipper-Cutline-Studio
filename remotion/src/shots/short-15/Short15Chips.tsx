import React from 'react';
import { AbsoluteFill, Easing, Sequence, interpolate, useCurrentFrame } from 'remotion';
import { Captions, Kicker, PauseCard, ProgressBar, Stamp } from '../../lib/shorts';
import { FONT_DISPLAY, FONT_BODY } from '../../fonts';
import { VO } from './vo.gen';

// =============================================================================
// COMPOSITION CONFIG
// =============================================================================
export const compositionConfig = {
  id: 'Short15Chips',
  durationInSeconds: 42,
  fps: 30,
  width: 1080,
  height: 1920,
};

// =============================================================================
// STYLE CONSTANTS
// =============================================================================
const COLORS = {
  bg: '#070b14',
  panel: '#101829',
  panelBorder: '#23324d',
  teal: '#38bdf8',
  cyan: '#22d3ee',
  gold: '#fbbf24',
  sand: '#f59e0b',
  purple: '#a855f7',
  green: '#34d399',
  copper: '#fb923c',
  text: '#f8fafc',
  muted: '#94a3b8',
} as const;

const EASE_OUT = Easing.bezier(0.33, 1, 0.68, 1);
const EASE_INOUT = Easing.bezier(0.37, 0, 0.63, 1);
const FONT_TE = "'Kohinoor Telugu', 'Telugu Sangam MN', 'Noto Sans Telugu', system-ui, sans-serif";

const clamp01 = (v: number) => Math.max(0, Math.min(1, v));
const prog = (f: number, a: number, b: number) => clamp01((f - a) / Math.max(0.001, b - a));

// Pre-generated sand particles
const SAND_PARTICLES = Array.from({ length: 42 }, (_, i) => {
  const s1 = Math.sin(i * 12.9898) * 43758.5453;
  const s2 = Math.sin(i * 78.233) * 43758.5453;
  const s3 = Math.sin(i * 39.346) * 43758.5453;
  return {
    x: (s1 - Math.floor(s1)) * 220 - 110,
    y: (s2 - Math.floor(s2)) * 140 - 70,
    r: 2.5 + (s3 - Math.floor(s3)) * 4.5,
    phase: (i * 0.4) % 6.28,
  };
});

// Pre-generated wafer die grid coordinates
const WAFER_DIES: Array<{ x: number; y: number; active: boolean }> = [];
for (let row = -5; row <= 5; row++) {
  for (let col = -5; col <= 5; col++) {
    const cx = col * 36;
    const cy = row * 36;
    if (cx * cx + cy * cy < 195 * 195) {
      WAFER_DIES.push({ x: cx, y: cy, active: (Math.abs(row + col) % 3) !== 0 });
    }
  }
}

// =============================================================================
// REUSABLE VECTOR ART COMPONENTS
// =============================================================================
const CpuChipGraphic: React.FC<{ scale?: number; glow?: number; label?: string }> = ({
  scale = 1,
  glow = 1,
  label = '3nm CPU',
}) => {
  const pins = Array.from({ length: 9 }, (_, i) => -96 + i * 24);
  return (
    <g transform={`scale(${scale})`}>
      {/* Pins on all 4 sides */}
      {pins.map((p, idx) => (
        <React.Fragment key={idx}>
          <rect x={p - 3} y={-136} width={6} height={22} rx={2} fill={COLORS.gold} opacity={0.85} />
          <rect x={p - 3} y={114} width={6} height={22} rx={2} fill={COLORS.gold} opacity={0.85} />
          <rect x={-136} y={p - 3} width={22} height={6} rx={2} fill={COLORS.gold} opacity={0.85} />
          <rect x={114} y={p - 3} width={22} height={6} rx={2} fill={COLORS.gold} opacity={0.85} />
        </React.Fragment>
      ))}
      {/* Green fiberglass substrate */}
      <rect x={-118} y={-118} width={236} height={236} rx={20} fill="#064e3b" stroke={COLORS.green} strokeWidth={3} />
      {/* Silicon/Copper heat spreader */}
      <rect
        x={-84}
        y={-84}
        width={168}
        height={168}
        rx={14}
        fill="#1e293b"
        stroke={COLORS.cyan}
        strokeWidth={3.5}
      />
      {/* Inner glowing die */}
      <rect
        x={-54}
        y={-54}
        width={108}
        height={108}
        rx={8}
        fill="#0c4a6e"
        stroke={COLORS.teal}
        strokeWidth={2}
        opacity={0.7 + 0.3 * glow}
      />
      {/* Microscopic trace lines */}
      <path
        d="M -40 -20 H 40 M -40 0 H 40 M -40 20 H 40 M -20 -40 V 40 M 0 -40 V 40 M 20 -40 V 40"
        stroke={COLORS.cyan}
        strokeWidth={1.5}
        opacity={0.45 * glow}
      />
      <text
        x={0}
        y={6}
        textAnchor="middle"
        fill="#ffffff"
        fontSize={22}
        fontFamily={FONT_DISPLAY}
        fontWeight={800}
      >
        {label}
      </text>
    </g>
  );
};

// =============================================================================
// MAIN COMPONENT
// =============================================================================
export const Short15Chips: React.FC = () => {
  const frame = useCurrentFrame();

  // Stage visibility opacities (smooth crossfades, Frame 0 === Frame 1260 for seamless loop)
  const hookFadeOut = 1 - EASE_INOUT(prog(frame, 155, 172));
  const loopFadeIn = EASE_INOUT(prog(frame, 1055, 1085));
  const hookOpacity = frame < 500 ? hookFadeOut : loopFadeIn;

  const setupOpacity = EASE_INOUT(prog(frame, 160, 176)) * (1 - EASE_INOUT(prog(frame, 412, 428)));
  const revealOpacity = EASE_INOUT(prog(frame, 570, 590)) * (1 - EASE_INOUT(prog(frame, 865, 885)));
  const twistOpacity = EASE_INOUT(prog(frame, 870, 890)) * (1 - EASE_INOUT(prog(frame, 1055, 1080)));

  // Active step badge for header
  let stepLabel = 'చిప్ తయారీ • 3NM PROCESSOR';
  let stepColor: string = COLORS.cyan;
  if (frame >= 165 && frame < 420) {
    stepLabel = 'దశ 1: సిలికాన్ శుద్ధి & వేఫర్';
    stepColor = COLORS.gold;
  } else if (frame >= 420 && frame < 580) {
    stepLabel = 'మీకు తెలుసా? • SCALE CHECK';
    stepColor = COLORS.gold;
  } else if (frame >= 580 && frame < 875) {
    stepLabel = 'దశ 2: 13.5NM EUV లేజర్ లిథోగ్రఫీ';
    stepColor = COLORS.purple;
  } else if (frame >= 875 && frame < 1065) {
    stepLabel = 'దశ 3: డైసింగ్, టెస్టింగ్ & ప్యాకేజింగ్';
    stepColor = COLORS.green;
  }

  // Subtle ambient pulse for chip glow
  const pulse = 0.75 + 0.25 * Math.sin(frame * 0.14);

  // Setup stage animations: Czochralski ingot pull -> wafer slice
  const ingotPull = EASE_OUT(prog(frame, 175, 270));
  const waferSlide = EASE_OUT(prog(frame, 290, 355));
  const waferRot = interpolate(frame, [290, 425], [0, 35], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

  // Reveal stage animations: EUV laser scan & 3D transistor layers
  const laserPulse = 0.5 + 0.5 * Math.sin(frame * 0.85);
  const laserScanX = Math.sin(frame * 0.12) * 140;
  const layerBuild1 = EASE_OUT(prog(frame, 640, 700));
  const layerBuild2 = EASE_OUT(prog(frame, 700, 760));
  const layerBuild3 = EASE_OUT(prog(frame, 760, 820));

  // Twist stage animations: Dicing -> Binning -> Heat Spreader cap
  const diceSplit = EASE_OUT(prog(frame, 885, 935));
  const binCheck = EASE_OUT(prog(frame, 945, 985));
  const ihsDrop = EASE_OUT(prog(frame, 995, 1045));

  return (
    <AbsoluteFill style={{ backgroundColor: COLORS.bg, color: COLORS.text, overflow: 'hidden' }}>
      {/* AMBIENT CIRCUIT GRID BACKGROUND */}
      <svg style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0.14 }}>
        <defs>
          <pattern id="chipBgGrid" width="64" height="64" patternUnits="userSpaceOnUse">
            <path d="M 64 0 L 0 0 0 64" fill="none" stroke={COLORS.teal} strokeWidth="1" />
            <circle cx="0" cy="0" r="2" fill={COLORS.cyan} />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#chipBgGrid)" />
      </svg>

      {/* PERSISTENT HEADER */}
      <Kicker text={stepLabel} color={stepColor} y={70} at={-10} />
      <div style={{ position: 'absolute', top: 158, left: 40, right: 40, textAlign: 'center' }}>
        <div
          style={{
            fontFamily: FONT_TE,
            fontWeight: 700,
            fontSize: 64,
            lineHeight: 1.15,
            color: '#ffffff',
          }}
        >
          ఇసుక నుండి
        </div>
        <div
          style={{
            fontFamily: FONT_TE,
            fontWeight: 700,
            fontSize: 66,
            lineHeight: 1.15,
            color: COLORS.cyan,
            textShadow: `0 0 28px ${COLORS.cyan}55`,
          }}
        >
          సూపర్ కంప్యూటర్ చిప్!
        </div>
      </div>

      {/* =================================================================== */}
      {/* SCENE 1 & LOOP: HOOK SPLIT CARD (Sand -> Processor)                  */}
      {/* =================================================================== */}
      {hookOpacity > 0.01 && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            opacity: hookOpacity,
          }}
        >
          <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
            {/* Top card: Quartz Sand (SiO2) */}
            <g transform="translate(540, 560)">
              <rect
                x={-380}
                y={-150}
                width={760}
                height={270}
                rx={28}
                fill={COLORS.panel}
                stroke={COLORS.sand}
                strokeWidth={2.5}
              />
              {/* Sand mound */}
              <path
                d="M -220 75 Q -80 -55 60 75 Z"
                fill={COLORS.sand}
                opacity={0.28}
              />
              {SAND_PARTICLES.map((p, idx) => (
                <circle
                  key={idx}
                  cx={-80 + p.x}
                  cy={10 + p.y * 0.55 + Math.sin(frame * 0.08 + p.phase) * 4}
                  r={p.r}
                  fill={idx % 3 === 0 ? '#fde68a' : COLORS.gold}
                  opacity={0.88}
                />
              ))}
              <text
                x={190}
                y={-22}
                textAnchor="middle"
                fill={COLORS.gold}
                fontSize={36}
                fontFamily={FONT_DISPLAY}
                fontWeight={800}
              >
                QUARTZ SAND
              </text>
              <text
                x={190}
                y={24}
                textAnchor="middle"
                fill={COLORS.muted}
                fontSize={24}
                fontFamily={FONT_BODY}
                fontWeight={600}
              >
                Raw Silicon Dioxide (SiO₂)
              </text>
            </g>

            {/* Arrow Connector */}
            <g transform="translate(540, 742)">
              <line x1={0} y1={-38} x2={0} y2={38} stroke={COLORS.cyan} strokeWidth={4} strokeDasharray="6 6" />
              <polygon points="-14,22 14,22 0,42" fill={COLORS.cyan} />
              <rect x={40} y={-20} width={220} height={40} rx={20} fill="#0c4a6e" stroke={COLORS.cyan} strokeWidth={1.5} />
              <text x={150} y={7} textAnchor="middle" fill={COLORS.cyan} fontSize={18} fontFamily={FONT_DISPLAY} fontWeight={700}>
                3,000+ FAB STEPS
              </text>
            </g>

            {/* Bottom card: Finished 3nm CPU */}
            <g transform="translate(540, 1000)">
              <rect
                x={-380}
                y={-180}
                width={760}
                height={360}
                rx={28}
                fill={COLORS.panel}
                stroke={COLORS.cyan}
                strokeWidth={2.5}
              />
              <g transform="translate(-145, 0)">
                <CpuChipGraphic scale={0.95} glow={pulse} label="3nm CPU" />
              </g>
              <text
                x={165}
                y={-35}
                textAnchor="middle"
                fill="#ffffff"
                fontSize={36}
                fontFamily={FONT_DISPLAY}
                fontWeight={800}
              >
                100 BILLION
              </text>
              <text
                x={165}
                y={12}
                textAnchor="middle"
                fill={COLORS.cyan}
                fontSize={30}
                fontFamily={FONT_DISPLAY}
                fontWeight={700}
              >
                TRANSISTORS
              </text>
              <rect x={55} y={42} width={220} height={44} rx={12} fill="#064e3b" stroke={COLORS.green} strokeWidth={1.5} />
              <text x={165} y={71} textAnchor="middle" fill={COLORS.green} fontSize={20} fontFamily={FONT_BODY} fontWeight={700}>
                READY TO COMPUTE
              </text>
            </g>
          </svg>
        </div>
      )}

      {/* =================================================================== */}
      {/* SCENE 2: SETUP — SILICON INGOT PULL & WAFER SLICING                 */}
      {/* =================================================================== */}
      {setupOpacity > 0.01 && (
        <div style={{ position: 'absolute', inset: 0, opacity: setupOpacity }}>
          <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
            {/* Left/Top Card: Czochralski Ingot Furnace */}
            <g transform="translate(540, 560)">
              <rect x={-420} y={-190} width={840} height={350} rx={26} fill={COLORS.panel} stroke={COLORS.panelBorder} strokeWidth={2} />
              <text x={-380} y={-135} fill={COLORS.gold} fontSize={26} fontFamily={FONT_DISPLAY} fontWeight={800}>
                1. CZOCHRALSKI CRYSTAL PULL (1400°C)
              </text>

              {/* Crucible bowl */}
              <path d="M -290 70 Q -290 130 -180 130 Q -70 130 -70 70 Z" fill="#b45309" stroke={COLORS.gold} strokeWidth={3} />
              <ellipse cx={-180} cy={70} rx={110} ry={22} fill={COLORS.gold} opacity={0.85} />

              {/* Pulling Ingot Cylinder */}
              <g transform={`translate(-180, ${75 - ingotPull * 70})`}>
                <rect x={-48} y={-65} width={96} height={125} rx={12} fill="#475569" stroke="#cbd5e1" strokeWidth={2.5} />
                <ellipse cx={0} cy={-65} rx={48} ry={14} fill="#94a3b8" />
                <ellipse cx={0} cy={60} rx={48} ry={14} fill="#334155" />
                {/* Seed shaft */}
                <rect x={-6} y={-105} width={12} height={40} fill="#cbd5e1" />
              </g>

              {/* Spec readout */}
              <g transform="translate(140, -10)">
                <rect x={-160} y={-75} width={360} height={175} rx={18} fill="#0b1120" stroke={COLORS.gold} strokeWidth={1.5} />
                <text x={20} y={-22} textAnchor="middle" fill="#ffffff" fontSize={44} fontFamily={FONT_DISPLAY} fontWeight={800}>
                  99.9999999%
                </text>
                <text x={20} y={20} textAnchor="middle" fill={COLORS.gold} fontSize={22} fontFamily={FONT_BODY} fontWeight={700}>
                  "NINE NINES" PURE SILICON
                </text>
                <text x={20} y={62} textAnchor="middle" fill={COLORS.muted} fontSize={19} fontFamily={FONT_BODY}>
                  Single-crystal silicon ingot
                </text>
              </g>
            </g>

            {/* Bottom Card: Diamond Sawing -> 300mm Wafer */}
            <g transform={`translate(540, ${975 + (1 - waferSlide) * 45})`} opacity={waferSlide}>
              <rect x={-420} y={-205} width={840} height={410} rx={26} fill={COLORS.panel} stroke={COLORS.cyan} strokeWidth={2} />
              <text x={-380} y={-150} fill={COLORS.cyan} fontSize={26} fontFamily={FONT_DISPLAY} fontWeight={800}>
                2. DIAMOND WAFER SLICING (300mm)
              </text>

              {/* Rotating Iridescent Silicon Wafer */}
              <g transform={`translate(-140, 20) rotate(${waferRot})`}>
                <circle cx={0} cy={0} r={145} fill="#1e293b" stroke={COLORS.cyan} strokeWidth={3} />
                <circle cx={0} cy={0} r={138} fill="url(#waferSheen)" opacity={0.35} />
                {WAFER_DIES.map((d, idx) => (
                  <rect
                    key={idx}
                    x={d.x * 0.65 - 10}
                    y={d.y * 0.65 - 10}
                    width={18}
                    height={18}
                    rx={2}
                    fill={d.active ? COLORS.teal : '#334155'}
                    opacity={0.75}
                  />
                ))}
              </g>

              {/* Spec callout */}
              <g transform="translate(215, 20)">
                <text x={0} y={-40} textAnchor="middle" fill="#ffffff" fontSize={38} fontFamily={FONT_DISPLAY} fontWeight={800}>
                  0.77 mm
                </text>
                <text x={0} y={0} textAnchor="middle" fill={COLORS.cyan} fontSize={22} fontFamily={FONT_BODY} fontWeight={700}>
                  MIRROR-POLISHED
                </text>
                <text x={0} y={38} textAnchor="middle" fill={COLORS.muted} fontSize={20} fontFamily={FONT_BODY}>
                  Flatness within atoms
                </text>
              </g>
            </g>
          </svg>
        </div>
      )}

      {/* =================================================================== */}
      {/* SCENE 3: QUIZ PAUSE CARD                                            */}
      {/* =================================================================== */}
      {frame >= 420 && frame < 580 && (
        <Sequence from={420} durationInFrames={160}>
          <PauseCard
            title="ఆగండి! (PAUSE)"
            subtitle="ఈ సర్క్యూట్లు ఎంత చిన్నవిగా ఉంటాయి?"
            durSec={5.3}
            accent={COLORS.gold}
            y={840}
          />
        </Sequence>
      )}

      {/* =================================================================== */}
      {/* SCENE 4: REVEAL — EUV PHOTOLITHOGRAPHY & NANOSCALE ETCHING          */}
      {/* =================================================================== */}
      {revealOpacity > 0.01 && (
        <div style={{ position: 'absolute', inset: 0, opacity: revealOpacity }}>
          <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
            {/* Top EUV Laser Chamber */}
            <g transform="translate(540, 595)">
              <rect x={-420} y={-230} width={840} height={460} rx={26} fill={COLORS.panel} stroke={COLORS.purple} strokeWidth={2.5} />
              <text x={-380} y={-175} fill={COLORS.purple} fontSize={26} fontFamily={FONT_DISPLAY} fontWeight={800}>
                3. EUV PHOTOLITHOGRAPHY (13.5nm LIGHT)
              </text>

              {/* Laser Emitter */}
              <rect x={-70} y={-140} width={140} height={46} rx={10} fill="#3b0764" stroke={COLORS.purple} strokeWidth={2} />
              <text x={0} y={-110} textAnchor="middle" fill="#e9d5ff" fontSize={18} fontFamily={FONT_DISPLAY} fontWeight={700}>
                EUV SOURCE
              </text>

              {/* Scanning Laser Beam */}
              <polygon
                points={`-22,-94 22,-94 ${laserScanX + 45},135 ${laserScanX - 45},135`}
                fill={COLORS.purple}
                opacity={0.22 + 0.25 * laserPulse}
              />
              <line
                x1={0}
                y1={-94}
                x2={laserScanX}
                y2={135}
                stroke="#e879f9"
                strokeWidth={5}
                opacity={0.7 + 0.3 * laserPulse}
              />

              {/* Mask / Reticle */}
              <rect x={-160} y={-20} width={320} height={16} rx={4} fill="#1e293b" stroke={COLORS.cyan} strokeWidth={2} />
              <text x={240} y={-6} fill={COLORS.cyan} fontSize={18} fontFamily={FONT_BODY} fontWeight={700}>
                CIRCUIT MASK
              </text>

              {/* Silicon Wafer target */}
              <ellipse cx={0} cy={145} rx={240} ry={34} fill="#0c4a6e" stroke={COLORS.cyan} strokeWidth={3} />
              <circle cx={laserScanX} cy={138} r={14 + 6 * laserPulse} fill="#f0abfc" opacity={0.8} />

              <text x={0} y={208} textAnchor="middle" fill="#f0abfc" fontSize={22} fontFamily={FONT_BODY} fontWeight={700}>
                50,000 molten tin laser pulses / second
              </text>
            </g>

            {/* Bottom Zoomed 3D Transistor Layers */}
            <g transform="translate(540, 1020)">
              <rect x={-420} y={-160} width={840} height={320} rx={26} fill={COLORS.panel} stroke={COLORS.teal} strokeWidth={2} />
              <text x={-380} y={-108} fill={COLORS.teal} fontSize={26} fontFamily={FONT_DISPLAY} fontWeight={800}>
                4. ETCHING &amp; 3D COPPER INTERCONNECTS
              </text>

              {/* Layer 1: Silicon Base */}
              <g opacity={layerBuild1} transform={`translate(0, ${(1 - layerBuild1) * 20})`}>
                <rect x={-320} y={70} width={640} height={36} rx={6} fill="#334155" stroke="#64748b" strokeWidth={1.5} />
                <text x={0} y={94} textAnchor="middle" fill="#e2e8f0" fontSize={18} fontFamily={FONT_BODY} fontWeight={700}>
                  SILICON SUBSTRATE (DOPED CHANNELS)
                </text>
              </g>

              {/* Layer 2: 3nm FinFET Transistors */}
              <g opacity={layerBuild2} transform={`translate(0, ${(1 - layerBuild2) * 20})`}>
                {[-240, -144, -48, 48, 144, 240].map((gx, idx) => (
                  <rect key={idx} x={gx - 22} y={14} width={44} height={52} rx={6} fill={COLORS.teal} opacity={0.85} />
                ))}
                <text x={0} y={-2} textAnchor="middle" fill={COLORS.cyan} fontSize={18} fontFamily={FONT_BODY} fontWeight={700}>
                  3nm TRANSISTOR GATES (BILLIONS)
                </text>
              </g>

              {/* Layer 3: Copper Wiring */}
              <g opacity={layerBuild3} transform={`translate(0, ${(1 - layerBuild3) * 20})`}>
                <rect x={-290} y={-52} width={580} height={24} rx={6} fill={COLORS.copper} opacity={0.9} />
                <text x={0} y={-34} textAnchor="middle" fill="#1e293b" fontSize={17} fontFamily={FONT_DISPLAY} fontWeight={800}>
                  COPPER MICRO-WIRING (15+ LAYERS)
                </text>
              </g>
            </g>
          </svg>
        </div>
      )}

      {/* STAMP ON REVEAL (positioned cleanly below cards, above captions) */}
      {frame >= 595 && frame < 750 && (
        <Stamp text="DNA కంటే చిన్నవి!" at={600} color={COLORS.purple} x={540} y={1275} size={64} rotate={-4} />
      )}

      {/* =================================================================== */}
      {/* SCENE 5: TWIST — DICING, BINNING & FINAL PACKAGING                  */}
      {/* =================================================================== */}
      {twistOpacity > 0.01 && (
        <div style={{ position: 'absolute', inset: 0, opacity: twistOpacity }}>
          <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
            {/* Top Card: Laser Dicing & Binning */}
            <g transform="translate(540, 565)">
              <rect x={-420} y={-185} width={840} height={330} rx={26} fill={COLORS.panel} stroke={COLORS.green} strokeWidth={2} />
              <text x={-380} y={-130} fill={COLORS.green} fontSize={26} fontFamily={FONT_DISPLAY} fontWeight={800}>
                5. LASER DICING &amp; SPEED BINNING
              </text>

              {/* 4 Individual Dies separating */}
              {[
                { dx: -1, dy: -1, tag: '5.4 GHz ✓', ok: true },
                { dx: 1, dy: -1, tag: '5.4 GHz ✓', ok: true },
                { dx: -1, dy: 1, tag: '4.8 GHz ✓', ok: true },
                { dx: 1, dy: 1, tag: 'BINNED ✗', ok: false },
              ].map((d, idx) => (
                <g
                  key={idx}
                  transform={`translate(${d.dx * (48 + diceSplit * 44)}, ${20 + d.dy * (36 + diceSplit * 28)})`}
                >
                  <rect
                    x={-68}
                    y={-34}
                    width={136}
                    height={68}
                    rx={10}
                    fill={d.ok ? '#064e3b' : '#450a0a'}
                    stroke={d.ok ? COLORS.green : '#ef4444'}
                    strokeWidth={2}
                  />
                  <text
                    x={0}
                    y={6}
                    textAnchor="middle"
                    fill="#ffffff"
                    fontSize={20}
                    fontFamily={FONT_DISPLAY}
                    fontWeight={800}
                    opacity={binCheck}
                  >
                    {d.tag}
                  </text>
                </g>
              ))}
            </g>

            {/* Bottom Card: Substrate + IHS Cap -> Final Chip */}
            <g transform="translate(540, 965)">
              <rect x={-420} y={-205} width={840} height={410} rx={26} fill={COLORS.panel} stroke={COLORS.cyan} strokeWidth={2.5} />
              <text x={-380} y={-150} fill={COLORS.cyan} fontSize={26} fontFamily={FONT_DISPLAY} fontWeight={800}>
                6. SUBSTRATE &amp; HEAT SPREADER SEAL
              </text>

              {/* Base CPU */}
              <g transform="translate(0, 20)">
                <CpuChipGraphic scale={1.15} glow={pulse} label="READY" />
              </g>

              {/* Metal Heat Spreader dropping onto die */}
              <g transform={`translate(0, ${20 - (1 - ihsDrop) * 90})`} opacity={ihsDrop}>
                <rect x={-96} y={-96} width={192} height={192} rx={16} fill="#334155" stroke="#cbd5e1" strokeWidth={4} opacity={0.92} />
                <text x={0} y={-10} textAnchor="middle" fill="#ffffff" fontSize={28} fontFamily={FONT_DISPLAY} fontWeight={800}>
                  IHS SEALED
                </text>
                <text x={0} y={24} textAnchor="middle" fill={COLORS.cyan} fontSize={20} fontFamily={FONT_BODY} fontWeight={700}>
                  READY FOR YOUR DEVICE
                </text>
              </g>
            </g>
          </svg>
        </div>
      )}

      {/* GLOBAL PROGRESS BAR & WORD-SYNCED CAPTIONS */}
      <ProgressBar color={COLORS.cyan} />
      <div style={{ fontFamily: FONT_TE }}>
        <Captions lines={VO} y={1450} accent={COLORS.cyan} />
      </div>
    </AbsoluteFill>
  );
};

export default Short15Chips;
