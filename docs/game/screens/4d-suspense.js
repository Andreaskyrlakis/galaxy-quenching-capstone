// ==================================================================================================
// # FILE: screens/4d-suspense.js  ·  PART 4d · SCREENS: the future film, the model's gauge, the finale
// #   The future film plays while the model's needle swings left and right (staging, not data). Near
// #   the end the film slows down, the needle lands on the model's real chance, a short black, then the
// #   verdict in large type (the "finale"), then the verdict screen.
// #   Read it after: 4c-film.js.   Then: 4e-verdict.js.
// ==================================================================================================

import { percent } from "../charts.js";
import { byId, gameData, GAUGE_DIAL, playsStraightThrough, REDUCED_MOTION, state, SUSPENSE } from "../game.js";
import { NARROW_LAYOUT } from "./4a-screens.js";
import { filmVideo, hasFilmEnded, playClip, starsVideo } from "./4c-film.js";
import { revealTruth } from "./4e-verdict.js";
import { showShowcaseEnd } from "./4f-showcase.js";


// ==================================================================================================
// # 4d · STARTING THE FUTURE
// ==================================================================================================

// How many films slowed down so far (from the third, the shorter suspense).
let slowedFilmCount = 0;

// A bet in words.
function betInWords(bet) {
  if (bet === "off") return "it switches off";
  return "it keeps going";
}

// How many seconds of the future film are in motion (after them, the last moment is held on screen).
function futureMotionEnd() {
  return (gameData.timeline.future_frames * (gameData.snapshots[gameData.snapshots.length - 1] - gameData.decision_snapshot)) / gameData.fps;
}

// The future film starts. In a game, the needle of the model's gauge swings all along it. Its last moments are
// slowed down (the needle then stops on the model's real chance), then a short black and the verdict.
// Runs on "Show the future", at the end of a past without a bet, and (handedOver = true) when a remarkable galaxy's
// future has just taken the past's place (it already plays).
export function startFuture(handedOver = false) {
  // the suspense of this film:
  //   settings: the long or short version (SUSPENSE in game.js)
  //   slowing: whether the slowed end has begun;   finaleStarted: whether the finale has begun
  let settings = SUSPENSE.long;
  if (slowedFilmCount >= 2) settings = SUSPENSE.short;
  const suspense = { settings, slowing: false, finaleStarted: false };
  if (!playsStraightThrough()) slowedFilmCount += 1;   // only the films that slow down count
  state.suspense = suspense;
  state.rewatch = false;
  byId("model-say").textContent = "";
  if (!handedOver) playClip("future");
  if (state.mode === "game") swingNeedle(suspense);
  showFilmAndGauge();
}


// ==================================================================================================
// # 4d · THE MODEL'S GAUGE
// #   A half dial (drawn in index.html as SVG): 0 % on the left, 100 % on the right, blue below the
// #   model's line ("keeps going"), red past it. The needle shows the model's chance it switches off.
// ==================================================================================================

// The needle:
//   frameRequest: its animation frame (to cancel it)   value: where it points (0 to 1)
//   mode: "off", "swing", "land" or "landed"           suspense: the film it belongs to
const needle = { frameRequest: 0, value: 0.05, mode: "off", suspense: null };

// A point of the dial for a chance (0 to 1), at a distance `radius` from the centre.
// * The angle goes from π (on the left, 0 %) to 0 (on the right, 100 %).
function gaugePoint(chance, radius = GAUGE_DIAL.r) {
  const angle = Math.PI * (1 - chance);
  return [GAUGE_DIAL.cx + radius * Math.cos(angle), GAUGE_DIAL.cy - radius * Math.sin(angle)];
}

// A number with one decimal, for the SVG drawing.
function oneDecimal(number) {
  return number.toFixed(1);
}

// I draw the dial: its two arcs (blue below the model's line, red past it), the white tick on the line and its %.
function drawGaugeDial() {
  const line = gameData.threshold;
  const [startX, startY] = gaugePoint(0);
  const [lineX, lineY] = gaugePoint(line);
  const [endX, endY] = gaugePoint(1);
  const r = GAUGE_DIAL.r;
  byId("g-on").setAttribute("d", `M ${oneDecimal(startX)} ${oneDecimal(startY)} A ${r} ${r} 0 0 1 ${oneDecimal(lineX)} ${oneDecimal(lineY)}`);
  byId("g-off").setAttribute("d", `M ${oneDecimal(lineX)} ${oneDecimal(lineY)} A ${r} ${r} 0 0 1 ${oneDecimal(endX)} ${oneDecimal(endY)}`);
  const [tickInX, tickInY] = gaugePoint(line, 66);
  const [tickOutX, tickOutY] = gaugePoint(line, 92);
  const [labelX, labelY] = gaugePoint(line, 104);
  const tick = byId("g-tick");
  tick.setAttribute("x1", oneDecimal(tickInX));
  tick.setAttribute("y1", oneDecimal(tickInY));
  tick.setAttribute("x2", oneDecimal(tickOutX));
  tick.setAttribute("y2", oneDecimal(tickOutY));
  byId("g-th").setAttribute("x", oneDecimal(labelX));
  byId("g-th").setAttribute("y", oneDecimal(labelY));
  byId("g-th").textContent = `${Math.round(line * 100)} %`;
}

// I turn the needle to a value. It is drawn pointing straight up (50 %), so I turn it by (value - 0.5) × 180 degrees.
function setNeedle(value) {
  byId("g-needle").setAttribute("transform", `rotate(${((value - 0.5) * 180).toFixed(2)} 100 100)`);
}

// The value written in the dial: "?" in the middle, or the model's chance on the side away from the needle.
function setGaugeValue(text, chance = null) {
  const valueText = byId("g-value");
  let x = "64";
  if (chance === null) x = "100";
  else if (chance < 0.5) x = "136";
  valueText.setAttribute("x", x);
  valueText.setAttribute("y", "82");
  valueText.textContent = text;
}

// On a short window the film screen is taller than the window: I bring a part of it into view (smoothly), never
// pushing its top out.
export function keepInView(top, bottom = top, margin = 12) {
  const windowHeight = window.innerHeight;
  const topEdge = top.getBoundingClientRect().top;
  const bottomEdge = bottom.getBoundingClientRect().bottom;
  let scroll = 0;
  if (bottomEdge > windowHeight - margin) scroll = bottomEdge - (windowHeight - margin);
  if (topEdge - scroll < margin) scroll = topEdge - margin;
  if (Math.abs(scroll) > 1) window.scrollBy({ top: scroll, behavior: REDUCED_MOTION ? "auto" : "smooth" });
}

// During the future: the film and the gauge in view; when both cannot fit, the film (the gauge comes into view
// when its needle lands, see startSlowEnd).
function showFilmAndGauge() {
  const filmBox = byId("film-box");
  const gaugeBox = byId("gauge");
  if (gaugeBox.hidden || byId("stage").classList.contains("gauge-side")) {
    keepInView(filmBox);
    return;
  }
  const bothFit = gaugeBox.getBoundingClientRect().bottom - filmBox.getBoundingClientRect().top <= window.innerHeight - 24;
  if (bothFit) keepInView(filmBox, gaugeBox);
  else keepInView(filmBox, filmBox);
}

// I put the gauge beside the film when the window leaves room for it, else under it.
// Runs when the gauge appears and when the window changes size.
export function placeGauge() {
  const stage = byId("stage");
  const gaugeBox = byId("gauge");
  if (gaugeBox.hidden) return;
  const freeWidth = (window.innerWidth - stage.offsetWidth) / 2;
  const besideFilm = !NARROW_LAYOUT.matches && freeWidth >= 260;
  stage.classList.toggle("gauge-side", besideFilm);
  if (besideFilm) {
    stage.style.setProperty("--gauge-w", `${Math.min(260, freeWidth - 60)}px`);
    stage.style.setProperty("--gauge-top", `${Math.max(0, (byId("film-box").offsetHeight - gaugeBox.offsetHeight) / 2)}px`);
  }
}

// I stop the needle where it is.
function stopNeedle() {
  cancelAnimationFrame(needle.frameRequest);
  needle.mode = "off";
  needle.suspense = null;
}

// From the player's bet on: the gauge with its line and what it means; the model's needle is not shown yet.
export function sealGauge() {
  stopNeedle();
  drawGaugeDial();
  const gaugeBox = byId("gauge");
  gaugeBox.hidden = false;
  gaugeBox.classList.remove("live");
  byId("g-on").classList.remove("lit");
  byId("g-off").classList.remove("lit");
  setGaugeValue("?");
  byId("g-say").innerHTML = `The model's chance it switches off. <b>Past the white line (${Math.round(gameData.threshold * 100)} %), it bets it switches off.</b>`;
  placeGauge();
}

// A random number between low and high.
function randomBetween(low, high) {
  return low + Math.random() * (high - low);
}

// Where the swinging needle goes next: mostly to the other side of the model's line, so it keeps crossing it.
// ! Uses Math.random in this exact order (the automatic test seeds it).
function nextSwingTarget(value) {
  const line = gameData.threshold;
  if (Math.random() < 0.7) {
    if (value < line) return randomBetween(line + 0.08, 0.95);
    return randomBetween(0.03, line - 0.06);
  }
  return randomBetween(0.03, 0.95);
}

// During the future film the needle swings left and right, more or less fast, all along (staging, not data).
function swingNeedle(suspense) {
  const gaugeBox = byId("gauge");
  if (gaugeBox.hidden) sealGauge();
  stopNeedle();
  needle.suspense = suspense;
  byId("g-say").textContent = "The model's needle swings until the end of the film…";
  if (REDUCED_MOTION) return;                       // reduced motion: no swinging, the needle shows at the end
  gaugeBox.classList.add("live");
  setGaugeValue("");
  let from = needle.value;
  let to = nextSwingTarget(from);
  let swingStart = performance.now();
  let swingMs = randomBetween(900, 2000);
  needle.mode = "swing";
  const swingFrame = (time) => {
    if (needle.suspense !== suspense || needle.mode !== "swing") return;
    const progress = Math.min(1, (time - swingStart) / swingMs);
    needle.value = from + (to - from) * (0.5 - 0.5 * Math.cos(Math.PI * progress));   // a cosine ease: slow at both ends
    setNeedle(needle.value);
    if (progress >= 1) {
      // this swing is over: the next one
      from = to;
      to = nextSwingTarget(from);
      swingStart = time;
      swingMs = randomBetween(900, 2000);
    }
    needle.frameRequest = requestAnimationFrame(swingFrame);
  };
  needle.frameRequest = requestAnimationFrame(swingFrame);
}

// In the slowed end: the needle brakes and stops on the model's real chance, in `milliseconds`.
function landNeedle(suspense, chance, milliseconds) {
  cancelAnimationFrame(needle.frameRequest);
  needle.mode = "land";
  byId("gauge").classList.add("live");
  const from = needle.value;
  const landingStart = performance.now();
  const landingFrame = (time) => {
    if (needle.suspense !== suspense) return;
    let progress = 1;
    if (milliseconds > 0) progress = Math.min(1, (time - landingStart) / milliseconds);
    needle.value = from + (chance - from) * (1 - (1 - progress) ** 3);   // a cubic ease-out: fast, then it brakes
    setNeedle(needle.value);
    if (progress < 1) needle.frameRequest = requestAnimationFrame(landingFrame);
    else showNeedleLanding(chance);
  };
  needle.frameRequest = requestAnimationFrame(landingFrame);
}

// Where the needle stopped: its zone lights up, and the model's bet is said.
// Runs at the end of the landing, and at once for "Watch the future again".
export function showNeedleLanding(chance) {
  cancelAnimationFrame(needle.frameRequest);
  needle.mode = "landed";
  needle.value = chance;
  byId("gauge").classList.add("live");
  setNeedle(chance);
  let modelBet = "on";
  if (chance >= gameData.threshold) modelBet = "off";
  if (modelBet === "off") byId("g-off").classList.add("lit");
  else byId("g-on").classList.add("lit");
  setGaugeValue(percent(chance), chance);
  byId("g-say").innerHTML = `The model bets <b class="bet-word ${modelBet}">${betInWords(modelBet)}</b>.`;
  byId("model-say").innerHTML = ` The model bets <b class="bet-word ${modelBet}">${betInWords(modelBet)}</b> (${percent(chance)}).`;
}


// ==================================================================================================
// # 4d · THE SLOWED END, THE BLACK AND THE VERDICT IN LARGE TYPE
// ==================================================================================================

// I watch the end of the future film: its last moments slowed down, closer, the rest of the page in the dark;
// at the end, the finale. Runs on every frame (from tick in 4c-film.js).
export function checkSlowEnd() {
  const suspense = state.suspense;
  if (!suspense || suspense.finaleStarted || state.clip !== "future" || hasFilmEnded()) return;
  const video = filmVideo();
  const end = futureMotionEnd();
  const slowEndReached = video.currentTime >= end - suspense.settings.slowSpan;
  if (!suspense.slowing && !playsStraightThrough() && slowEndReached && !video.paused) startSlowEnd(suspense, video);
  if (video.currentTime >= end - 0.02) startFinale();
}

// The slowed end begins: the film slows down, the page goes dark, and (in a game) the needle brakes to its landing.
function startSlowEnd(suspense, video) {
  suspense.slowing = true;
  if (!REDUCED_MOTION) {
    starsVideo().playbackRate = suspense.settings.slowRate;   // ! the small film first, then the big one
    video.playbackRate = suspense.settings.slowRate;
    byId("stage").classList.add("slowing");
  }
  document.body.classList.add("hush");
  if (state.mode === "game") {
    // the slowed end lasts slowSpan / slowRate real seconds; the needle lands in 85 % of that time (× 1000 ms)
    let landingMs = (suspense.settings.slowSpan / suspense.settings.slowRate) * 850;
    if (REDUCED_MOTION) landingMs = 0;
    landNeedle(suspense, state.galaxy.model_probability, landingMs);
    keepInView(byId("gauge"));                      // a very short window: now the gauge, to see where it lands
  }
}

// Back to normal speed and light.
function undoSlowEnd() {
  starsVideo().playbackRate = 1;                    // ! the small film first, then the big one
  filmVideo().playbackRate = 1;
  byId("stage").classList.remove("slowing");
  document.body.classList.remove("hush");
}

// The finale: a short black, the verdict in large type, then the verdict screen (or the end panel of a film without
// a bet), the black lifting with a wash of the verdict's colour. Runs once per film, at the end of its motion.
export function startFinale() {
  const suspense = state.suspense;
  if (state.verdict || (suspense && suspense.finaleStarted)) return;
  state.verdict = true;
  if (suspense) suspense.finaleStarted = true;
  filmVideo().pause();
  // the remarkable galaxies end straight on their end panel, with no black and no verdict in large type
  if (playsStraightThrough()) {
    undoSlowEnd();
    showShowcaseEnd();
    return;
  }
  // a film cut short: the needle goes straight to its landing
  if (state.mode === "game" && needle.mode !== "landed") showNeedleLanding(state.galaxy.model_probability);
  let timing = SUSPENSE.long;
  if (suspense) timing = suspense.settings;
  const layer = showBlackLayer(state.galaxy.quenched === 1);
  let blackMs = timing.black * 1000;
  let wordMs = timing.word * 1000;
  if (REDUCED_MOTION) {
    blackMs = 100;
    wordMs = 1000;
  }
  // * A token: leaving the film during the finale (endSuspense) clears it, and what is left of the finale stops.
  const finaleToken = {};
  state.finaleToken = finaleToken;
  setTimeout(() => {
    if (state.finaleToken === finaleToken) layer.classList.add("word");   // the verdict word appears
  }, blackMs);
  setTimeout(() => {
    if (state.finaleToken !== finaleToken) return;
    undoSlowEnd();
    if (state.mode === "game") revealTruth();
    else showShowcaseEnd();
    layer.classList.add("out");                    // the black lifts
    setTimeout(() => {
      if (state.finaleToken !== finaleToken) return;
      hideBlackLayer();
      state.finaleToken = null;
    }, 950);
  }, blackMs + wordMs);
}

// The black layer comes over the page, its verdict word ready (shown a moment later) and its wash of colour.
function showBlackLayer(switchedOff) {
  const layer = byId("finale");
  const word = byId("finale-word");
  if (switchedOff) {
    word.textContent = "It switched off.";
    word.className = "finale-word off";
    layer.style.setProperty("--wash", "224, 69, 90");    // red
  } else {
    word.textContent = "It kept making stars.";
    word.className = "finale-word on";
    layer.style.setProperty("--wash", "91, 143, 214");   // blue
  }
  layer.classList.remove("on", "out", "word");
  layer.hidden = false;
  void layer.offsetWidth;                           // ! restarts the CSS animation
  layer.classList.add("on");
  return layer;
}

// I hide the black layer.
function hideBlackLayer() {
  const layer = byId("finale");
  layer.hidden = true;
  layer.classList.remove("on", "out", "word");
}

// Leaving the film, or a new round: no suspense left running (no timer, no needle, no black, no slowed film).
export function endSuspense() {
  state.suspense = null;
  state.finaleToken = null;
  hideBlackLayer();
  undoSlowEnd();
  stopNeedle();
  state.pauseToken = null;
  byId("gauge").hidden = true;
  byId("stage").classList.remove("gauge-side");
  byId("veil").classList.remove("on");
}
