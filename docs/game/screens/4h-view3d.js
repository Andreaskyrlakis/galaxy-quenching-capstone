// ==================================================================================================
// # FILE: screens/4h-view3d.js  ·  PART 4h · SCREENS: the 3D view and its time bar
// #   The 3D screen shows the real gas cells and stars of the galaxy, moment by moment. This file runs
// #   the time bar under the view: it moves between the saved moments (snapshots), fades one cloud of
// #   particles into the next, and shows the galaxy's numbers at that moment. The 3D drawing itself is
// #   done by viewer3d.js (part 3), loaded only the first time the player opens this screen.
// #   Read it after: 4g-fullscreen.js.   Then: 4i-opening.js.
// ==================================================================================================

import { drawTimeCurve } from "../charts.js";
import { byId, gameData, mediaFile, REDUCED_MOTION, SECONDS_PER_SNAPSHOT_3D, state } from "../game.js";
import { showScreen } from "./4a-screens.js";

// ? A "snapshot" is a moment the simulation saved: snapshot 78 is the moment of the bet, 84 is a billion years later.


// ==================================================================================================
// # 4h · THE TIME BAR'S MEMORY
// ==================================================================================================

// The 3D drawing (class GalaxyViewer from viewer3d.js), made the first time the 3D view opens.
export let viewer;

// The time bar:
//   steps:          the saved moments it can show (snapshot numbers)
//   denseSteps:     those that also have a dense copy (more particles, for full screen)
//   position:       where the bar is (a snapshot number, between two while fading)
//   playing:        whether time is moving;   dragging: whether the player is dragging the bar
//   settleTarget:   the saved moment the bar glides to (or null)
//   lastFrameTime:  the time of the last frame (to know how much time passed)
//   galaxyId:       the galaxy these steps belong to
const timeBar = { steps: [78, 84], denseSteps: [], position: 78, playing: false, dragging: false, settleTarget: null, lastFrameTime: 0, galaxyId: null };

// A list of snapshot numbers from game.json ([72, ...] or [{snap: 72}, ...]), sorted and without repeats, or null.
function snapshotList(value) {
  if (!Array.isArray(value) || !value.length) return null;
  const numbers = new Set();
  for (const entry of value) {
    if (typeof entry === "object") numbers.add(entry.snap);
    else numbers.add(entry);
  }
  return [...numbers].sort((a, b) => a - b);
}

// I set up the time bar for a new galaxy: its saved moments, its range, the start at the moment of the bet.
// Runs when the 3D screen opens on a galaxy it has not shown yet.
function setupTimeBar(galaxy) {
  const lastSnapshot = gameData.snapshots[gameData.snapshots.length - 1];
  timeBar.steps = snapshotList(galaxy.cloud_steps) || [gameData.decision_snapshot, lastSnapshot];
  if (galaxy.cloud_full) timeBar.denseSteps = snapshotList(galaxy.cloud_full_steps) || [gameData.decision_snapshot, lastSnapshot];
  else timeBar.denseSteps = [];
  const scrub = byId("t3-scrub");
  scrub.min = timeBar.steps[0];
  scrub.max = timeBar.steps[timeBar.steps.length - 1];
  if (timeBar.steps.includes(gameData.decision_snapshot)) timeBar.position = gameData.decision_snapshot;
  else timeBar.position = timeBar.steps[0];
  timeBar.playing = false;
  timeBar.settleTarget = null;
  timeBar.galaxyId = galaxy.id;
  // "How this was made": whether the bar steps through every saved moment, or only jumps between two
  let everyStep = true;
  for (let i = 1; i < timeBar.steps.length; i++) {
    if (timeBar.steps[i] - timeBar.steps[i - 1] !== 1) everyStep = false;
  }
  if (everyStep) {
    byId("made-3d").textContent = "Its time bar steps through the moments the simulation really saved, about 160 million years apart. Between two of them the two clouds fade into each other; no particle is moved or invented.";
  } else {
    byId("made-3d").textContent = "For this galaxy the 3D view has two saved moments so far: the moment of your bet and a billion years later. Its time bar jumps from one to the other, with no blend; no particle is moved or invented.";
  }
  byId("t3-play").setAttribute("aria-pressed", "false");
}


// ==================================================================================================
// # 4h · WHAT TO DRAW AT A POSITION OF THE BAR
// ==================================================================================================

// The cloud of particles of one snapshot: the dense copy in full screen when it exists, else the light one.
// Asking for a cloud also starts its download (viewer.get returns null until it is there).
function cloudAt(snapshot) {
  const galaxy = state.galaxy;
  const scale = galaxy.cloud_scale_kpc;
  const index = galaxy.series.snap.indexOf(snapshot);
  let masses = null;
  if (index >= 0) masses = { mstar: galaxy.series.mstar[index], mgas: galaxy.series.mgas[index] };
  const denseFile = mediaFile(galaxy, `cloud_full_${snapshot}.bin`);
  const lightFile = mediaFile(galaxy, `cloud_${snapshot}.bin`);
  if (viewer.full && timeBar.denseSteps.includes(snapshot) && !viewer.failed.has(denseFile)) {
    const denseCloud = viewer.get(denseFile, scale, masses);
    if (denseCloud) return { frame: denseCloud, dense: true };
    const lightCloud = viewer.get(lightFile, scale, masses);   // the light copy while the dense one loads
    return { frame: lightCloud, dense: false, loadingDense: true };
  }
  return { frame: viewer.get(lightFile, scale, masses), dense: false, failed: viewer.failed.has(lightFile) };
}

// Where a position of the bar falls: between saved moments a and b; `weight` is how much of b shows (0 to 1).
// * The films' rule for the crossfade: the first quarter shows moment a alone, then a smooth fade to b.
function blendAt(position) {
  const steps = timeBar.steps;
  for (let k = 0; k < steps.length - 1; k++) {
    if (position < steps[k + 1]) {
      const a = steps[k];
      const b = steps[k + 1];
      const u = Math.max(0, (position - a) / (b - a));
      // two moments that are not next to each other (only 78 and 84 exist): a plain cut, no fade
      if (b - a > 1) return { a, b, weight: u >= 0.5 ? 1 : 0, cut: true };
      const x = Math.min(1, Math.max(0, (u - 0.25) / 0.75));
      return { a, b, weight: x * x * (3 - 2 * x) };   // "smoothstep": a fade that starts and ends gently
    }
  }
  return { a: steps[steps.length - 1], b: null, weight: 0 };
}

// How long ago a position of the bar is, in billion years (in proportion between two snapshots).
function billionYearsAgoAt(position) {
  const series = state.galaxy.series;
  const i = Math.max(0, series.snap.indexOf(Math.floor(position)));
  const j = Math.min(series.snap.length - 1, i + 1);
  return series.lookback[i] + (position - Math.floor(position)) * (series.lookback[j] - series.lookback[i]);
}

// One frame of the 3D screen: the clouds of the moment, the time bar and its words, the numbers, the loading line.
function draw3dFrame() {
  const blend = blendAt(timeBar.position);
  const cloudA = cloudAt(blend.a);
  let cloudB = null;
  if (blend.b !== null && blend.weight > 0) cloudB = cloudAt(blend.b);
  if (cloudA.frame && (!cloudB || cloudB.frame)) viewer.display(cloudA.frame, cloudB ? cloudB.frame : null, blend.weight);
  else if (cloudA.frame) viewer.display(cloudA.frame, null, 0);   // the next moment is still loading: hold this one
  // I warm up the next saved moment, so playing never waits long
  const current = blend.b === null ? blend.a : blend.b;
  const next = timeBar.steps[timeBar.steps.indexOf(current) + 1];
  if (next !== undefined) cloudAt(next);

  const shownSnapshot = blend.weight >= 1 ? blend.b : blend.a;
  let barPosition = timeBar.position;
  if (blend.cut) barPosition = shownSnapshot;      // across a cut, time and cursor jump with the cloud
  showTimeBar(blend, shownSnapshot, barPosition);
  showNumbersNow(barPosition);
  showLoadState(cloudA);
}

// The words under the time bar: what this moment is.
function momentInWords(blend, shownSnapshot) {
  if (blend.weight > 0 && blend.weight < 1) return "blend of two saved moments";
  if (shownSnapshot === gameData.decision_snapshot) return "the moment of your bet";
  if (shownSnapshot === gameData.snapshots[gameData.snapshots.length - 1]) return "a billion years after your bet";
  return "a saved moment";
}

// The time bar: how long ago, what this moment is, the cursor and the curve of star formation.
function showTimeBar(blend, shownSnapshot, barPosition) {
  const lookback = billionYearsAgoAt(barPosition);
  byId("t3-when").textContent = lookback.toFixed(2);
  byId("t3-note").textContent = momentInWords(blend, shownSnapshot);
  const scrub = byId("t3-scrub");
  if (!timeBar.dragging) scrub.value = String(timeBar.position);
  scrub.setAttribute("aria-valuetext", `${lookback.toFixed(2)} billion years ago`);
  drawTimeCurve(byId("t3-curve"), gameData, state.galaxy, timeBar.steps[0], timeBar.steps[timeBar.steps.length - 1], barPosition, timeBar.steps);
}

// Under the view: a file that could not load, or how many particles are drawn (and whether in full detail).
function showLoadState(cloud) {
  const status = byId("viewer-status");
  const detail = byId("viewer-detail");
  if (cloud.failed) {
    status.hidden = false;
    status.textContent = "The 3D file of this moment could not be loaded.";
  } else {
    status.hidden = true;
  }
  if (cloud.frame) {
    const particleCount = cloud.frame.counts.gas + cloud.frame.counts.stars;
    if (cloud.loadingDense) detail.textContent = "loading full detail…";
    else detail.textContent = `${particleCount.toLocaleString("en")} particles${cloud.dense ? ", full detail" : ""}`;
  } else if (!cloud.failed) {
    detail.textContent = "loading…";
  }
}

// A number as the 3D screen shows it: "–" when unknown, "0", "< 0.01", two decimals below 10, else one.
function numberInWords(value) {
  if (value === null || !Number.isFinite(value)) return "–";
  if (value <= 0) return "0";
  if (value < 0.01) return "< 0.01";
  if (value < 10) return value.toFixed(2);
  return value.toFixed(1);
}

// The numbers last written (I only rewrite them when they change).
let numbersShown = "";

// The galaxy's numbers at the moment shown in 3D: billions of Suns of stars and of gas, and new Suns a year.
// Between two saved moments: in proportion, like the time bar.
function showNumbersNow(position) {
  const series = state.galaxy.series;
  const i = Math.max(0, series.snap.indexOf(Math.floor(position)));
  const j = Math.min(series.snap.length - 1, i + 1);
  const u = position - Math.floor(position);
  // one of the galaxy's numbers at this position (null if the series does not have it)
  const valueAt = (name) => {
    const values = series[name];
    if (!Array.isArray(values) || values[i] === null || values[j] === null) return null;
    return values[i] + u * (values[j] - values[i]);
  };
  const stars = valueAt("mstar");
  const gas = valueAt("mgas");
  const starsText = numberInWords(stars === null ? null : stars / 1e9);
  const gasText = numberInWords(gas === null ? null : gas / 1e9);
  const starFormationText = numberInWords(valueAt("sfr"));
  const allText = [starsText, gasText, starFormationText].join("|");
  if (allText === numbersShown) return;
  numbersShown = allText;
  byId("r3-stars").textContent = starsText;
  byId("r3-gas").textContent = gasText;
  byId("r3-sfr").textContent = starFormationText;
}

// The colour key beside the 3D view shows only the colours on screen.
function updateColourKey() {
  const layerIsOn = (layer) => document.querySelector(`#layers [data-layer="${layer}"]`).getAttribute("aria-pressed") === "true";
  byId("key3d").dataset.stars = layerIsOn("stars") ? "on" : "off";
  let gasKey = "plain";
  if (!layerIsOn("gas")) gasKey = "off";
  else if (layerIsOn("bySf")) gasKey = "sf";
  byId("key3d").dataset.gas = gasKey;
}


// ==================================================================================================
// # 4h · PLAYING, DRAGGING AND GLIDING
// ==================================================================================================

// Time moves on (on = true) or stops. Runs on the Play button, and stops on its own at the end.
function setPlaying(on) {
  const startAgain = on && timeBar.position >= timeBar.steps[timeBar.steps.length - 1] - 1e-6;
  if (startAgain) timeBar.position = timeBar.steps[0];   // from the end, start again
  // * while time moves, the exposure is held from the start of playback: a galaxy that fades looks dimmer
  if (on) viewer?.holdExposure(startAgain);
  timeBar.playing = on;
  timeBar.settleTarget = null;
  byId("t3-play").setAttribute("aria-pressed", String(on));
  byId("t3-play").setAttribute("aria-label", on ? "Pause" : "Play the galaxy through time");
}

// I make the bar glide to a saved moment (after a drag, or with the arrow keys).
function glideTo(snapshot) {
  timeBar.settleTarget = snapshot;
}

// The saved moment nearest to a position of the bar.
function nearestStep(position) {
  let best = timeBar.steps[0];
  for (const snapshot of timeBar.steps) {
    if (Math.abs(snapshot - position) < Math.abs(best - position)) best = snapshot;
  }
  return best;
}

// The 3D screen's heartbeat: on every frame I move time (playing or gliding) and draw. Runs forever once the
// 3D view has opened; it does nothing when the 3D screen is not shown.
function tick3d(time) {
  if (document.body.dataset.screen === "3d" && viewer && state.galaxy && timeBar.galaxyId === state.galaxy.id) {
    // seconds since the last frame, at most 0.1 (after a hidden tab, time does not jump ahead)
    let seconds = 0;
    if (timeBar.lastFrameTime) seconds = Math.min(0.1, (time - timeBar.lastFrameTime) / 1000);
    timeBar.lastFrameTime = time;
    if (timeBar.playing) playStep(seconds);
    else if (timeBar.settleTarget !== null) glideStep(seconds);
    draw3dFrame();
  } else {
    timeBar.lastFrameTime = 0;
  }
  requestAnimationFrame(tick3d);
}

// Playing: time moves on (only once both clouds of the moment are loaded), and stops at the end.
// ! One saved moment every SECONDS_PER_SNAPSHOT_3D seconds (4 times faster with reduced motion).
function playStep(seconds) {
  const end = timeBar.steps[timeBar.steps.length - 1];
  const blend = blendAt(timeBar.position);
  const ready = cloudAt(blend.a).frame && (blend.b === null || cloudAt(blend.b).frame);
  const speed = REDUCED_MOTION ? 4 : 1;
  if (ready) timeBar.position = Math.min(end, timeBar.position + speed * seconds / SECONDS_PER_SNAPSHOT_3D);
  if (timeBar.position >= end) setPlaying(false);
}

// Gliding to a saved moment: a little closer each frame, then exactly there.
function glideStep(seconds) {
  const gap = timeBar.settleTarget - timeBar.position;
  if (Math.abs(gap) < 0.004 || REDUCED_MOTION) timeBar.position = timeBar.settleTarget;
  else timeBar.position = timeBar.position + gap * Math.min(1, seconds * 7);
  if (timeBar.position === timeBar.settleTarget) timeBar.settleTarget = null;
}


// ==================================================================================================
// # 4h · OPENING THE 3D SCREEN, AND ITS BUTTONS
// ==================================================================================================

// I open the 3D screen. The first time, I load viewer3d.js (a big file, with three.js) and start its heartbeat.
// Runs on "See it in 3D".
export async function open3dScreen() {
  showScreen("3d");
  if (!viewer) {
    const { GalaxyViewer } = await import("../viewer3d.js");
    viewer = new GalaxyViewer(byId("viewer"), byId("viewer").querySelector(".viewer-bar"));
    requestAnimationFrame(tick3d);
  }
  if (timeBar.galaxyId !== state.galaxy.id) {
    viewer.clear();                     // the camera frames the new galaxy and glides in once its first cloud is ready
    setupTimeBar(state.galaxy);
    numbersShown = "";
  } else {
    viewer.replay();                    // the same galaxy again: the same opening glide
  }
}

// What each key does on the time bar: which saved moment it goes to, from the current one (index).
function stepForKey(key, index) {
  const lastIndex = timeBar.steps.length - 1;
  const targets = { ArrowLeft: index - 1, ArrowDown: index - 1, ArrowRight: index + 1, ArrowUp: index + 1, Home: 0, End: lastIndex, PageDown: index - 1, PageUp: index + 1 };
  return targets[key];
}

// The time bar's controls: play, drag, the arrow keys, and the layer buttons (stars, gas, gas making stars).
// Runs once at startup.
export function wire3dControls() {
  const scrub = byId("t3-scrub");
  byId("t3-play").onclick = () => setPlaying(!timeBar.playing);
  scrub.addEventListener("input", () => {
    timeBar.dragging = true;
    setPlaying(false);
    viewer?.holdExposure();
    timeBar.position = +scrub.value;
  });
  scrub.addEventListener("change", () => {
    timeBar.dragging = false;
    glideTo(nearestStep(timeBar.position));
  });
  scrub.addEventListener("pointerup", () => {
    if (!timeBar.dragging) return;
    timeBar.dragging = false;
    glideTo(nearestStep(timeBar.position));
  });
  scrub.addEventListener("keydown", (event) => {
    const index = timeBar.steps.indexOf(nearestStep(timeBar.settleTarget ?? timeBar.position));
    const target = stepForKey(event.key, index);
    if (target === undefined) return;
    event.preventDefault();
    setPlaying(false);
    viewer?.holdExposure();
    glideTo(timeBar.steps[Math.max(0, Math.min(timeBar.steps.length - 1, target))]);
  });
  for (const button of document.querySelectorAll("#layers .toggle")) {
    button.onclick = () => {
      const on = button.getAttribute("aria-pressed") !== "true";
      button.setAttribute("aria-pressed", String(on));
      viewer?.set(button.dataset.layer, on);
      updateColourKey();
    };
  }
}
