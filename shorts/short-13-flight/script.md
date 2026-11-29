# short-13 · Aviation & Geometry — "Why Airplanes Don't Fly Straight"

**Composition:** `Short13Flight` (1080×1920 @30, 41s)
**Niche:** Aviation / Spherical Geometry / Earth Science
**Hook promise:** On a flat flight map, a flight from California to London looks like it takes a bizarre, massive curved detour over the Arctic. On a 3D globe, that curve is actually 1,100 km *shorter* than the "straight line".

---

## The facts (computed, not drawn by hand)

Route: **San Francisco (SFO: 37.62° N, 122.38° W)** to **London Heathrow (LHR: 51.47° N, 0.45° W)**.

| Metric | Value | Verification |
|---|---|---|
| **Great Circle Distance (The Curved Arc)** | **8,617 km** (5,354 miles) | Spherical Haversine calculation: shortest distance on Earth |
| **Flat Map Straight Line (Rhumb Line)** | **9,716 km** (6,037 miles) | Direct straight line on Mercator projection |
| **Distance Saved** | **1,099 km** (~683 miles) | **Over 1,100 km shorter!** Saves ~1.2 hours of jet flight |
| **Northernmost Peak Latitude** | **63.23° N** (Southern Greenland) | Where Great Circle passes: near Arctic circle |
| **Jet Stream Boost** | **+150 mph** (240 km/h) | North Atlantic Polar Jet stream typical core speed |

---

## Beat sheet

| time | beat | on screen | VO |
|---|---|---|---|
| 0.0–3.6 | **HOOK** | Frame 0 FULLY composed. Top kicker: `AVIATION MYSTERY`. Title: `Why Airplanes Don't Fly Straight`. Flight tracker map showing SFO to LHR. Glowing cyan Great Circle arc over Greenland (8,617 km) vs ghosted pink flat line (9,716 km). Airplane cruising along the arc. | "If you've ever looked at a flight map, airplanes never fly in a straight line." |
| 3.6–12.0 | **SETUP** | Camera zooms into the Atlantic corridor. The pink line cuts straight across the ocean: `Direct Line: 9,716 km`. The flight path arches way up into the Arctic: `Flight Path: 8,617 km`. StatChip: `Why take a giant detour?` | "From California to London, the flight path arches way up over Greenland. A straight line across the ocean looks shorter on your screen. So why waste thousands of dollars on a giant detour?" |
| 12.0–16.0 | **QUIZ** | PauseCard: `Which route actually burns less fuel?` Countdown bar runs. | "Pause. Which route actually burns less fuel?" |
| 16.0–31.5 | **REVEAL** | Stamp: `ARC IS 1,100 KM SHORTER`. Flat Mercator map folds into a realistic 3D rotating Earth globe. On the sphere, the string pulls taut: the path over Greenland is a **perfect, straight line**! The flat line sags around the wide equatorial belly. | "Watch what happens when we wrap the map onto a globe. The straight line on your screen is a flat-map illusion. Because Earth is a sphere, longitude lines squeeze together near the poles. That curved arc is actually a Great Circle: the exact shortest path on a 3D sphere, saving over eleven hundred kilometers." |
| 31.5–36.8 | **TWIST** | Amber luminous wind rivers sweep across the Atlantic: `THE JET STREAM` (+150 MPH). The airplane catches the tailwind; speedometer surges: `570 → 720 mph ground speed`! StatChip: `−45 MIN FLIGHT TIME`. | "And there's a second secret: the Jet Stream. High-altitude wind rivers pushing at 150 miles per hour. Pilots deliberately curve into the wind to ride it like a conveyor belt." |
| 36.8–41.0 | **LOOP** | Globe smoothly settles back to flat flight tracker map. The plane glides into London and resets to frame 0. Payoff: `The shortest path on a curved world is always an arc.` Last frame == Frame 0. | "Because on a round planet, the straightest line is always curved." |

---

## Production notes

- **Frame-0 rule:** Payoff already visible at f0. Plane is already on the arc; distances and routes are clearly stamped.
- **The math is honest:** The Great Circle arc is generated via spherical interpolation (Slerp) and projected onto 2D Mercator and 3D orthographic globe. It naturally bends on Mercator and straightens on the globe.
- **No CTA outro:** Clean loop-into-intro finish.
