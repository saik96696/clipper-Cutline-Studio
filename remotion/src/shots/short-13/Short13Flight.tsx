import React from 'react';
import { AbsoluteFill, Sequence, interpolate, useCurrentFrame } from 'remotion';
import { BigTitle, Captions, Kicker, PauseCard, ProgressBar, Stamp } from '../../lib/shorts';
import { makeMapScale, WorldLayer, Graticule } from '../../lib/map';
import { Globe, makeView } from '../../lib/orbit';
import { VO } from './vo.gen';

// =============================================================================
// COMPOSITION CONFIG
// =============================================================================
export const compositionConfig = {
  id: 'Short13Flight',
  durationInSeconds: 41,
  fps: 30,
  width: 1080,
  height: 1920,
};

const TEAL = '#4ecdc4'; // The true path: Great Circle route (shortest on sphere)
const CORAL = '#e8879f'; // The flat-map illusion: Rhumb line (straight on flat map)
const GOLD = '#f5d76e'; // The Jet Stream (wind rivers)
const INDIGO = '#6366F1';
const OCEAN_2D = '#0a101d';
const LAND_2D = '#192638';
const BORDER_2D = '#283c54';

const toRad = (d: number) => (d * Math.PI) / 180;
const toDeg = (r: number) => (r * 180) / Math.PI;

// SFO -> LHR Coordinates
const SFO = { lon: -122.38, lat: 37.62 };
const LHR = { lon: -0.45, lat: 51.47 };

// 3D vector representation
const toVec3 = (lon: number, lat: number): [number, number, number] => {
  const p = toRad(lat);
  const l = toRad(lon);
  return [Math.cos(p) * Math.cos(l), Math.cos(p) * Math.sin(l), Math.sin(p)];
};

const V_SFO = toVec3(SFO.lon, SFO.lat);
const V_LHR = toVec3(LHR.lon, LHR.lat);
const DOT = V_SFO[0] * V_LHR[0] + V_SFO[1] * V_LHR[1] + V_SFO[2] * V_LHR[2];
const OMEGA = Math.acos(Math.max(-1, Math.min(1, DOT)));
const SIN_OMEGA = Math.sin(OMEGA);

// Spherical Linear Interpolation (Great Circle)
const gcPoint = (t: number): { lon: number; lat: number } => {
  const s0 = Math.sin((1 - t) * OMEGA) / SIN_OMEGA;
  const s1 = Math.sin(t * OMEGA) / SIN_OMEGA;
  const x = s0 * V_SFO[0] + s1 * V_LHR[0];
  const y = s0 * V_SFO[1] + s1 * V_LHR[1];
  const z = s0 * V_SFO[2] + s1 * V_LHR[2];
  const lat = toDeg(Math.asin(Math.max(-1, Math.min(1, z))));
  const lon = toDeg(Math.atan2(y, x));
  return { lon, lat };
};

// Rhumb Line (straight on flat Mercator)
const rhumbPoint = (t: number): { lon: number; lat: number } => ({
  lon: SFO.lon + t * (LHR.lon - SFO.lon),
  lat: SFO.lat + t * (LHR.lat - SFO.lat),
});

// Precompute 60 samples for smooth SVG curve rendering
const GC_SAMPLES = Array.from({ length: 61 }, (_, i) => gcPoint(i / 60));
const RHUMB_SAMPLES = Array.from({ length: 61 }, (_, i) => rhumbPoint(i / 60));

// 2D Mercator Map scale: Focused on North America, North Atlantic, and Western Europe
const SCALE_2D = makeMapScale([-145, 25], [15, 78], { x: 30, y: 440, w: 1020 });

// 3D Orthographic projection helper
const D2R = Math.PI / 180;
const orthoPt = (lon: number, lat: number, lon0: number, lat0: number): [number, number, number] => {
  const la = lat * D2R;
  const dl = (lon - lon0) * D2R;
  const l0 = lat0 * D2R;
  return [
    Math.cos(la) * Math.sin(dl),
    Math.cos(l0) * Math.sin(la) - Math.sin(l0) * Math.cos(la) * Math.cos(dl),
    Math.sin(l0) * Math.sin(la) + Math.cos(l0) * Math.cos(la) * Math.cos(dl),
  ];
};

// Airplane Icon
const AirplaneIcon: React.FC<{ x: number; y: number; angleDeg: number; size?: number; color?: string }> = ({
  x,
  y,
  angleDeg,
  size = 32,
  color = '#ffffff',
}) => (
  <g transform={`translate(${x}, ${y}) rotate(${angleDeg}) translate(${-size / 2}, ${-size / 2})`}>
    <svg width={size} height={size} viewBox="0 0 24 24" fill={color}>
      <path d="M21 16v-2l-8-5V3.5c0-.83-.67-1.5-1.5-1.5S10 2.67 10 3.5V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z" />
    </svg>
  </g>
);

export const Short13Flight: React.FC = () => {
  const frame = useCurrentFrame();

  // Mode: 0 = Flat Map (f0-f470), morph to 1 = 3D Globe (f480-f940), morph back to 0 (f950-f1230)
  const isGlobe = frame >= 480 && frame <= 950;
  const globeFade = interpolate(frame, [470, 500, 930, 960], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  // Camera globe rotation
  const globeLon0 = interpolate(frame, [480, 940], [-65, -30], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const globeLat0 = 48;
  const globeView = makeView(540, 880, 360);

  // Flight progress: loops continuously
  let flightT = 0.35;
  if (frame < 480) {
    flightT = interpolate(frame, [0, 470], [0.15, 0.95], { extrapolateRight: 'clamp' });
  } else if (frame < 950) {
    flightT = interpolate(frame, [480, 940], [0.1, 0.9], { extrapolateRight: 'clamp' });
  } else {
    flightT = interpolate(frame, [950, 1230], [0.4, 1.0], { extrapolateRight: 'clamp' });
  }

  // Current plane coordinates on Great Circle
  const planeCoord = gcPoint(flightT);
  const nextPlaneCoord = gcPoint(Math.min(1, flightT + 0.02));

  // 2D Pixel positions
  const [sfo2X, sfo2Y] = SCALE_2D.px(SFO.lon, SFO.lat);
  const [lhr2X, lhr2Y] = SCALE_2D.px(LHR.lon, LHR.lat);
  const [plane2X, plane2Y] = SCALE_2D.px(planeCoord.lon, planeCoord.lat);
  const [next2X, next2Y] = SCALE_2D.px(nextPlaneCoord.lon, nextPlaneCoord.lat);
  const planeAngle2D = (Math.atan2(next2Y - plane2Y, next2X - plane2X) * 180) / Math.PI + 90;

  // 2D SVG paths
  const gc2DPath = GC_SAMPLES.map((pt, i) => {
    const [px, py] = SCALE_2D.px(pt.lon, pt.lat);
    return `${i === 0 ? 'M' : 'L'}${px.toFixed(1)} ${py.toFixed(1)}`;
  }).join(' ');

  const rhumb2DPath = RHUMB_SAMPLES.map((pt, i) => {
    const [px, py] = SCALE_2D.px(pt.lon, pt.lat);
    return `${i === 0 ? 'M' : 'L'}${px.toFixed(1)} ${py.toFixed(1)}`;
  }).join(' ');

  // 3D Plane coordinates
  const [opX, opY, opZ] = orthoPt(planeCoord.lon, planeCoord.lat, globeLon0, globeLat0);
  const [npX, npY] = orthoPt(nextPlaneCoord.lon, nextPlaneCoord.lat, globeLon0, globeLat0);
  const plane3X = globeView.cx + opX * globeView.rPx;
  const plane3Y = globeView.cy - opY * globeView.rPx;
  const next3X = globeView.cx + npX * globeView.rPx;
  const next3Y = globeView.cy - npY * globeView.rPx;
  const planeAngle3D = (Math.atan2(next3Y - plane3Y, next3X - plane3X) * 180) / Math.PI + 90;

  // 3D Great Circle SVG path
  const gc3DPoints = GC_SAMPLES.map((pt) => {
    const [x, y, z] = orthoPt(pt.lon, pt.lat, globeLon0, globeLat0);
    return { x: globeView.cx + x * globeView.rPx, y: globeView.cy - y * globeView.rPx, visible: z > -0.05 };
  });
  const gc3DPath = gc3DPoints
    .filter((p) => p.visible)
    .map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(' ');

  // 3D Rhumb SVG path
  const rhumb3DPoints = RHUMB_SAMPLES.map((pt) => {
    const [x, y, z] = orthoPt(pt.lon, pt.lat, globeLon0, globeLat0);
    return { x: globeView.cx + x * globeView.rPx, y: globeView.cy - y * globeView.rPx, visible: z > -0.05 };
  });
  const rhumb3DPath = rhumb3DPoints
    .filter((p) => p.visible)
    .map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(' ');

  const jetActive = frame >= 940 && frame <= 1120;

  return (
    <AbsoluteFill style={{ backgroundColor: '#070c16', color: '#ffffff', overflow: 'hidden' }}>
      {/* BACKGROUND GRID */}
      <svg style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0.15 }}>
        <defs>
          <pattern id="flightGrid" width="60" height="60" patternUnits="userSpaceOnUse">
            <path d="M 60 0 L 0 0 0 60" fill="none" stroke="#6366F1" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#flightGrid)" />
      </svg>

      {/* TOP HEADER */}
      <Kicker text="AVIATION MYSTERY" color={INDIGO} y={80} />
      <BigTitle
        lines={[{ text: 'Why Airplanes' }, { text: "Don't Fly Straight", color: TEAL }]}
        y={150}
        size={80}
        warm={true}
      />

      {/* VIEW 1: 2D FLAT MERCATOR FLIGHT TRACKER */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          opacity: 1 - globeFade,
          pointerEvents: isGlobe ? 'none' : 'auto',
        }}
      >
        <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
          <defs>
            <clipPath id="map2DClip">
              <rect
                x={SCALE_2D.box.x}
                y={SCALE_2D.box.y}
                width={SCALE_2D.box.w}
                height={SCALE_2D.box.h}
                rx={16}
              />
            </clipPath>
            <filter id="glowTeal" x="-20%" y="-20%" width="140%" height="140%">
              <feDropShadow dx="0" dy="0" stdDeviation="6" floodColor={TEAL} floodOpacity="0.8" />
            </filter>
          </defs>

          {/* Map Background card */}
          <rect
            x={SCALE_2D.box.x}
            y={SCALE_2D.box.y}
            width={SCALE_2D.box.w}
            height={SCALE_2D.box.h}
            rx={16}
            fill={OCEAN_2D}
            stroke={BORDER_2D}
            strokeWidth={2}
          />

          <g clipPath="url(#map2DClip)">
            {/* World continents */}
            <WorldLayer scale={SCALE_2D} fill={LAND_2D} stroke={BORDER_2D} opacity={0.9} />
            <Graticule scale={SCALE_2D} lats={[20, 40, 60, 80]} opacity={0.2} color="#456182" />

            {/* Flat direct line (Coral) */}
            <path
              d={rhumb2DPath}
              fill="none"
              stroke={CORAL}
              strokeWidth={3}
              strokeDasharray="8 6"
              opacity={0.8}
            />

            {/* Great Circle arc (Cyan glowing) */}
            <path
              d={gc2DPath}
              fill="none"
              stroke={TEAL}
              strokeWidth={4.5}
              filter="url(#glowTeal)"
            />

            {/* SFO & LHR Airport Markers */}
            <circle cx={sfo2X} cy={sfo2Y} r={7} fill={TEAL} />
            <circle cx={sfo2X} cy={sfo2Y} r={14} fill="none" stroke={TEAL} strokeWidth={1.5} opacity={0.6} />
            <text x={sfo2X - 10} y={sfo2Y + 28} fill="#ffffff" fontSize={20} fontWeight={600} fontFamily="Inter">
              SFO
            </text>

            <circle cx={lhr2X} cy={lhr2Y} r={7} fill={TEAL} />
            <circle cx={lhr2X} cy={lhr2Y} r={14} fill="none" stroke={TEAL} strokeWidth={1.5} opacity={0.6} />
            <text x={lhr2X - 15} y={lhr2Y - 16} fill="#ffffff" fontSize={20} fontWeight={600} fontFamily="Inter">
              LHR
            </text>

            {/* Airplane cruising on 2D */}
            <AirplaneIcon x={plane2X} y={plane2Y} angleDeg={planeAngle2D} color="#ffffff" size={34} />
          </g>

          {/* Map Title Badge */}
          <g transform={`translate(${SCALE_2D.box.x + 20}, ${SCALE_2D.box.y + 36})`}>
            <rect width={210} height={32} rx={6} fill="rgba(10,16,29,0.85)" stroke={BORDER_2D} strokeWidth={1} />
            <text x={12} y={22} fill="#8baac9" fontSize={14} fontFamily="JetBrains Mono" fontWeight={500}>
              MERCATOR PROJECTION
            </text>
          </g>
        </svg>

        {/* STATS COMPARISON CARDS */}
        <div
          style={{
            position: 'absolute',
            top: SCALE_2D.box.y + SCALE_2D.box.h + 24,
            left: 60,
            right: 60,
            display: 'flex',
            flexDirection: 'column',
            gap: 12,
          }}
        >
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              backgroundColor: '#111b2b',
              padding: '16px 24px',
              borderRadius: 14,
              border: `1.5px solid ${CORAL}66`,
            }}
          >
            <div>
              <div style={{ color: CORAL, fontSize: 15, fontFamily: 'Space Grotesk', fontWeight: 600 }}>
                FLAT MAP "DIRECT" LINE
              </div>
              <div style={{ color: '#8899aa', fontSize: 14, fontFamily: 'Inter' }}>Looks straight on flat 2D maps</div>
            </div>
            <div style={{ color: '#ffffff', fontSize: 26, fontFamily: 'JetBrains Mono', fontWeight: 700 }}>
              9,716 km
            </div>
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              backgroundColor: '#111b2b',
              padding: '16px 24px',
              borderRadius: 14,
              border: `1.5px solid ${TEAL}`,
              boxShadow: `0 0 20px ${TEAL}22`,
            }}
          >
            <div>
              <div style={{ color: TEAL, fontSize: 15, fontFamily: 'Space Grotesk', fontWeight: 600 }}>
                GREAT CIRCLE FLIGHT PATH
              </div>
              <div style={{ color: '#8899aa', fontSize: 14, fontFamily: 'Inter' }}>Arcs north over Greenland</div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ color: TEAL, fontSize: 26, fontFamily: 'JetBrains Mono', fontWeight: 700 }}>
                8,617 km
              </div>
              <div style={{ color: '#5ec8c0', fontSize: 13, fontFamily: 'JetBrains Mono' }}>−1,100 km SHORTER</div>
            </div>
          </div>
        </div>
      </div>

      {/* VIEW 2: 3D GLOBE TRANSFORMATION */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          opacity: globeFade,
          pointerEvents: !isGlobe ? 'none' : 'auto',
        }}
      >
        <svg width={1080} height={1920} style={{ position: 'absolute', inset: 0 }}>
          <defs>
            <filter id="glow3D" x="-20%" y="-20%" width="140%" height="140%">
              <feDropShadow dx="0" dy="0" stdDeviation="8" floodColor={TEAL} floodOpacity="0.9" />
            </filter>
          </defs>

          {/* 3D Realistic Globe */}
          <Globe
            view={globeView}
            lon0={globeLon0}
            lat0={globeLat0}
            ocean="#122438"
            land="#253e56"
            landStroke="#3b5d7d"
            terminator={true}
          />

          {/* Atmosphere halo */}
          <circle
            cx={globeView.cx}
            cy={globeView.cy}
            r={globeView.rPx + 5}
            fill="none"
            stroke="#6366F1"
            strokeWidth={3}
            opacity={0.35}
          />

          {/* Flat line projected onto 3D sphere: visibly curves/droops south! */}
          {rhumb3DPath && (
            <path
              d={rhumb3DPath}
              fill="none"
              stroke={CORAL}
              strokeWidth={3}
              strokeDasharray="8 6"
              opacity={0.65}
            />
          )}

          {/* Great Circle projected onto 3D sphere: A perfectly taut straight line! */}
          {gc3DPath && (
            <path
              d={gc3DPath}
              fill="none"
              stroke={TEAL}
              strokeWidth={5}
              filter="url(#glow3D)"
            />
          )}

          {/* 3D Airplane */}
          {opZ > 0 && (
            <AirplaneIcon x={plane3X} y={plane3Y} angleDeg={planeAngle3D} color="#ffffff" size={38} />
          )}

          {/* Globe Label */}
          <g transform="translate(60, 440)">
            <rect width={240} height={36} rx={8} fill="rgba(15,25,40,0.9)" stroke="#3b5d7d" strokeWidth={1.5} />
            <text x={16} y={24} fill={TEAL} fontSize={16} fontFamily="Space Grotesk" fontWeight={700}>
              3D EARTH SPHERE
            </text>
          </g>
        </svg>

        {/* 3D EXPLANATION BADGE */}
        <div
          style={{
            position: 'absolute',
            top: 1240,
            left: 60,
            right: 60,
            backgroundColor: 'rgba(17, 27, 43, 0.95)',
            padding: '20px 24px',
            borderRadius: 16,
            border: `1.5px solid ${TEAL}`,
            boxShadow: `0 8px 32px rgba(0,0,0,0.4)`,
          }}
        >
          <div style={{ color: TEAL, fontSize: 18, fontFamily: 'Space Grotesk', fontWeight: 700, marginBottom: 6 }}>
            THE SHORTEST PATH ON A SPHERE IS A GREAT CIRCLE
          </div>
          <div style={{ color: '#c4d4e4', fontSize: 16, fontFamily: 'Inter', lineHeight: 1.4 }}>
            Longitude lines pinch together at the poles. Flying near the top of the globe cuts off{' '}
            <strong style={{ color: '#ffffff' }}>1,100 kilometers</strong> of distance!
          </div>
        </div>
      </div>

      {/* QUIZ CARD (frame 360-480 = 12s-16s) */}
      {frame >= 360 && frame < 480 && (
        <Sequence from={360} durationInFrames={120}>
          <PauseCard
            title="PAUSE"
            subtitle="Which route burns less fuel?"
            durSec={4}
            accent={GOLD}
            y={840}
          />
        </Sequence>
      )}

      {/* REVEAL STAMP: -1,100 KM SHORTER (frame 490-640) */}
      {frame >= 490 && frame < 650 && (
        <Stamp text="1,100 KM SHORTER" at={495} color={TEAL} x={540} y={880} size={76} rotate={-6} />
      )}

      {/* TWIST: JET STREAM OVERLAY (frame 940-1110 = 31.3s - 37s) */}
      {jetActive && (
        <div
          style={{
            position: 'absolute',
            top: 440,
            left: 60,
            right: 60,
            zIndex: 25,
            backgroundColor: 'rgba(20, 25, 38, 0.95)',
            border: `2px solid ${GOLD}`,
            borderRadius: 18,
            padding: 24,
            boxShadow: `0 0 35px ${GOLD}33`,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <div style={{ color: GOLD, fontSize: 20, fontFamily: 'Space Grotesk', fontWeight: 700 }}>
              SECRET #2: THE JET STREAM
            </div>
            <div
              style={{
                fontFamily: 'JetBrains Mono',
                fontWeight: 700,
                fontSize: 14,
                color: '#000',
                background: GOLD,
                padding: '4px 12px',
                borderRadius: 8,
              }}
            >
              +150 MPH TAILWIND
            </div>
          </div>

          <div style={{ color: '#d6e2ed', fontSize: 16, fontFamily: 'Inter', lineHeight: 1.4, marginBottom: 16 }}>
            High-altitude wind rivers blow at 150+ mph. Pilots bend routes directly into the current:
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: '1fr 1fr 1fr',
              gap: 12,
              backgroundColor: '#0d131f',
              padding: '14px 16px',
              borderRadius: 12,
            }}
          >
            <div>
              <div style={{ color: '#8899aa', fontSize: 12, fontFamily: 'JetBrains Mono' }}>AIRSPEED</div>
              <div style={{ color: '#ffffff', fontSize: 20, fontFamily: 'JetBrains Mono', fontWeight: 700 }}>
                570 mph
              </div>
            </div>
            <div>
              <div style={{ color: '#8899aa', fontSize: 12, fontFamily: 'JetBrains Mono' }}>WIND BOOST</div>
              <div style={{ color: GOLD, fontSize: 20, fontFamily: 'JetBrains Mono', fontWeight: 700 }}>
                +150 mph
              </div>
            </div>
            <div>
              <div style={{ color: '#8899aa', fontSize: 12, fontFamily: 'JetBrains Mono' }}>GROUND SPEED</div>
              <div style={{ color: TEAL, fontSize: 20, fontFamily: 'JetBrains Mono', fontWeight: 700 }}>
                720 mph
              </div>
            </div>
          </div>
        </div>
      )}

      {/* PROGRESS BAR & CAPTIONS AT ROOT (GLOBAL TIME) */}
      <ProgressBar color={TEAL} />
      <Captions lines={VO} y={1500} accent={TEAL} />
    </AbsoluteFill>
  );
};

export default Short13Flight;
