// ==================================================================================================
// # FILE: screens/4c-film.js  ·  PART 4c · SCREENS: the film, the bet, the model thinking
// #   The film player: it plays the past (or the future) of the galaxy, loads the next film ahead,
// #   keeps the small stars film in step, and on every frame (tick) writes the labels over the film
// #   and draws the live chart under it. Then the player bets and the model "reads" its 17 numbers.
// #   For a remarkable galaxy the future takes over from the past without a cut (the "handoff").
// #   Read it after: 4b-choose.js.   Then: 4d-suspense.js (what happens when the future plays).
// ==================================================================================================

import { filmPosition, lookbackAt } from "../charts.js";
import {
  billionYearsAgo, byId, CHARTS, findChosenBox, gameData, MODEL_INPUTS, MODEL_THINKING_HOLD_MS, MODEL_THINKING_MS,
  mediaFile, PAUSE_BEFORE_FUTURE_MS, pickGalaxyToPlay, playsStraightThrough, REDUCED_MOTION, sky, state,
} from "../game.js";
import { showScreen } from "./4a-screens.js";
import { checkSlowEnd, endSuspense, keepInView, sealGauge, startFinale, startFuture } from "./4d-suspense.js";
import { backToSky } from "./4e-verdict.js";


// ==================================================================================================
// # 4c · THE FILM PLAYER
// ==================================================================================================

// The big film (<video id="film">). I look it up each time: when a future takes over, a new element gets this id.
export function filmVideo() {
  return byId("film");
}

// The small stars film in the corner of the big one (<video id="film-stars">).
export function starsVideo() {
  return byId("film-stars");
}

// Whether the current galaxy has a film of this name ("past", "future_clean", "past_stars"...).
// ? An older game.json has no list of films: then every galaxy has a plain "past" and "future".
function galaxyHasFilm(name) {
  if (!state.galaxy) return false;
  if (state.galaxy.films) return state.galaxy.films.includes(name);
  return name === "past" || name === "future";
}

// Whether a clip comes as a "clean" film (no words printed on it: the page writes the labels over it).
export function isCleanFilm(clip = state.clip) {
  return galaxyHasFilm(`${clip}_clean`);
}

// I show one panel of the film screen ("past", "bet", "thinking", "ready", "future", "show", "show-end").
// Runs at each step of a round.
export function setPhase(name) {
  for (const phase of document.querySelectorAll(".console .phase")) phase.hidden = phase.dataset.phase !== name;
  // * The bet covers the middle of the screen: the film and its chart behind it wait, also for the keyboard.
  byId("stage").inert = name === "bet";
}

// I play one clip ("past" or "future") of the current galaxy, from its start. With autoplay = false it waits on its
// first frame. Runs at the start of a round, for "Watch the past again", and when the future starts.
export function playClip(clip, autoplay = true) {
  state.clip = clip;
  state.clipDone = false;
  dropPreloadedFilms();                             // let go of the early copy first: the film then reads what it loaded
  const video = filmVideo();
  const insetVideo = starsVideo();
  const clean = isCleanFilm(clip);
  insetVideo.playbackRate = 1;                      // ! the small film first, then the big one (kept as it always was)
  video.playbackRate = 1;
  const { inset, files } = clipFiles(clip);
  const withInset = Boolean(inset);
  shapeFilmBox(clean, withInset);
  setFilmState("loading");
  video.src = mediaFile(state.galaxy, files[0]);
  video.currentTime = 0;
  insetVideo.hidden = !withInset;
  byId("l-stars").hidden = !withInset;
  byId("l-stars").textContent = inset || "";
  if (withInset) {
    insetVideo.src = mediaFile(state.galaxy, files[1]);
    insetVideo.currentTime = 0;
  } else {
    insetVideo.removeAttribute("src");
  }
  if (autoplay) video.play().catch(() => {});      // else it waits on its first frame (the moment of the bet)
  preloadFutureOnceLoaded(clip);
}

// The film's box: clean (labels drawn by the page) or not, a big or small stars box, and that box's size.
function shapeFilmBox(clean, withInset) {
  const filmBox = byId("film-box");
  filmBox.classList.toggle("clean", clean);
  filmBox.classList.toggle("inset-big", withInset && state.galaxy.style === "motion");
  // the size of the stars box in the film's 1920 x 1080 frame, if the galaxy gives it (else 540, see game.css)
  if (state.galaxy.stars_inset_px > 0) filmBox.style.setProperty("--inset", String(state.galaxy.stars_inset_px));
  else filmBox.style.removeProperty("--inset");
}

// A clip's files: its film (clean or with printed labels) and, in the clean style, its small stars (or gas) film.
// inset is "stars", "gas" or null (no small film).
function clipFiles(clip) {
  const clean = isCleanFilm(clip);
  let inset = null;
  if (clean && galaxyHasFilm(`${clip}_stars`)) inset = "stars";
  else if (clean && galaxyHasFilm(`${clip}_gas`)) inset = "gas";
  const files = [];
  if (clean) files.push(`${clip}_clean.mp4`);
  else files.push(`${clip}.mp4`);
  if (inset) files.push(`${clip}_${inset}.mp4`);
  return { inset, files };
}

// The film's own events (also for a film element that took over from another one).
// Runs once at startup, and again after each handoff.
export function bindFilmEvents(video) {
  // I only listen to the element that is "the film" right now (an old one may still fire an event as it goes)
  const onlyCurrentFilm = (handler) => (event) => {
    if (event.target === filmVideo()) handler(event);
  };
  video.addEventListener("ended", onlyCurrentFilm(onClipEnded));
  video.addEventListener("loadstart", onlyCurrentFilm(() => setFilmState("loading")));
  video.addEventListener("waiting", onlyCurrentFilm(() => {
    if (byId("film-box").dataset.state !== "missing") setFilmState("loading");
  }));
  video.addEventListener("playing", onlyCurrentFilm(() => setFilmState("ready")));
  video.addEventListener("canplay", onlyCurrentFilm(() => {
    if (byId("film-box").dataset.state === "loading") setFilmState("ready");
  }));
  video.addEventListener("error", onlyCurrentFilm(() => {
    if (filmVideo().getAttribute("src")) setFilmState("missing");
  }));
}

// The film's state: "loading", "ready" or "missing" (films are still being rendered for some galaxies).
function setFilmState(name) {
  byId("film-box").dataset.state = name;
  byId("film-skip").hidden = name !== "missing";
  if (name === "loading") byId("film-status-text").textContent = "Loading the film…";
  if (name === "missing") {
    byId("film-status-text").textContent = "This film is not ready yet: it is still being rendered from the simulation. "
      + "The chart below shows the galaxy's real numbers, so you can still play.";
  }
}

// Whether the clip on screen is over (or has no film at all).
export function hasFilmEnded() {
  return state.clipDone || byId("film-box").dataset.state === "missing";
}


// ==================================================================================================
// # 4c · LOADING THE NEXT FILM AHEAD
// #   Once the past is fully downloaded (the connection then has room to spare), the future starts
// #   loading while the past plays: no wait at the cut. On a slow connection the past keeps all of the
// #   connection (no stalls added).
// ==================================================================================================

// The films loaded ahead:
//   videos:  hidden <video> copies of the next clip
//   timer:   the check, every half second, of whether the past is fully downloaded
//   inPlace: whether the copies wait inside the film box, ready to take over without a cut (remarkable galaxies)
export const filmPreload = { videos: [], timer: 0, inPlace: false };

// I check every half second whether the past is downloaded to its end, then start loading the future.
function preloadFutureOnceLoaded(clip) {
  clearInterval(filmPreload.timer);
  if (clip !== "past") return;
  const galaxy = state.galaxy;
  filmPreload.timer = setInterval(() => {
    // the player moved on: nothing to load any more
    if (state.clip !== "past" || state.galaxy !== galaxy) {
      clearInterval(filmPreload.timer);
      return;
    }
    const starsReady = starsVideo().hidden || isFullyDownloaded(starsVideo());
    if (isFullyDownloaded(filmVideo()) && starsReady) {
      clearInterval(filmPreload.timer);
      preloadClip("future");
    }
  }, 500);
}

// Whether a film is downloaded to its end.
function isFullyDownloaded(video) {
  const buffered = video.buffered;
  const duration = video.duration;
  // * the last downloaded piece reaches the end (I allow 0.3 s, as the last frame is often not counted)
  return Number.isFinite(duration) && buffered.length > 0 && buffered.end(buffered.length - 1) >= duration - 0.3;
}

// I load a clip early in hidden copies, so the browser holds its start when the film asks for it.
// * For a remarkable galaxy the copies of its future wait in the film box itself, under the past, to take its place.
function preloadClip(clip) {
  dropPreloadedFilms();
  const inPlace = clip === "future" && playsStraightThrough() && pastAndFutureLookAlike();
  const files = clipFiles(clip).files;
  for (let index = 0; index < files.length; index++) {
    const copy = document.createElement("video");
    Object.assign(copy, { muted: true, defaultMuted: true, playsInline: true, preload: "auto" });
    copy.src = mediaFile(state.galaxy, files[index]);
    if (inPlace) {
      // the first file is the big film, the second the small stars film
      if (index === 0) {
        copy.className = "film-next";
        copy.setAttribute("aria-hidden", "true");
        filmVideo().after(copy);
      } else {
        copy.className = "stars-inset film-next";
        copy.setAttribute("aria-hidden", "true");
        starsVideo().after(copy);
      }
    }
    filmPreload.videos.push(copy);
  }
  filmPreload.inPlace = inPlace;
}

// I let go of the films loaded ahead (and of a handoff under way). Runs before a new clip and when leaving the film.
export function dropPreloadedFilms() {
  clearTimeout(handoff.timer);
  handoff.on = false;
  filmPreload.inPlace = false;
  const copies = filmPreload.videos.splice(0);     // empties the list
  for (const copy of copies) {
    copy.remove();
    copy.removeAttribute("src");
    copy.load();                                    // ! this really stops the download
  }
}


// ==================================================================================================
// # 4c · THE HANDOFF: a remarkable galaxy's past runs into its future without a stop
// #   Its past ends on the decision's moment with the camera still turning, and its future goes on from
// #   the past's very last frame. The future, loaded and paused under the past, starts as the past
// #   shows its last frame and takes the past's place as the past ends. No reload, no black.
// ==================================================================================================

// on: the future's copies are playing under the past;   timer: gives up if they never get going
const handoff = { on: false, timer: 0 };

// Whether past and future look alike (both clean or both not, the same small film), so one can take the other's place.
function pastAndFutureLookAlike() {
  return isCleanFilm("past") === isCleanFilm("future") && clipFiles("past").inset === clipFiles("future").inset;
}

// Where the past film ends, in seconds: its length, else the timeline it was rendered with.
function pastFilmEnd(video) {
  if (Number.isFinite(video.duration) && video.duration > 0) return video.duration;
  const timeline = gameData.timeline;
  // ? frames held at the start + frames per snapshot × snapshots before the bet + frames held on the bet, in seconds
  return (timeline.hold_start + timeline.past_frames * (gameData.decision_snapshot - gameData.snapshots[0]) + (timeline.hold_78 || 0)) / gameData.fps;
}

// I watch the end of the past, frame by frame, to start and then finish the handoff. Runs on every frame (tick).
function followHandoff() {
  if (!filmPreload.inPlace || state.mode !== "showcase" || state.clip !== "past" || state.clipDone) return;
  const video = filmVideo();
  const nextCopies = filmPreload.videos;
  const end = pastFilmEnd(video);
  if (!handoff.on) {
    // ! half-way through the past's last frame, the future gets going (so its own first frame is on at the swap)
    if (!video.paused && video.currentTime >= end - 0.5 / gameData.fps) startHandoff();
    return;
  }
  const pastIsOver = video.ended || video.currentTime >= end - 0.005;
  if (pastIsOver && !nextCopies[0].paused && nextCopies[0].currentTime > 0) finishHandoff();
}

// The future's copies start playing under the past. Returns false when they cannot (then the past ends the usual
// way). Also called from the past's end itself, for a slow computer whose frames missed the past's last one.
function startHandoff() {
  if (handoff.on || !filmPreload.inPlace || state.mode !== "showcase" || state.clip !== "past" || state.clipDone) return false;
  const nextCopies = filmPreload.videos;
  if (!nextCopies.length) return false;
  for (const copy of nextCopies) {
    if (copy.readyState < 3) return false;          // ? 3 = the browser has enough to play the next frames
  }
  handoff.on = true;
  for (const copy of nextCopies) copy.play().catch(cancelHandoff);
  handoff.timer = setTimeout(cancelHandoff, 600);   // it never got going: the past ends as before, the future loads then
  return true;
}

// The future's copies take the place (and the ids) of the past's films, which are let go.
function finishHandoff() {
  clearTimeout(handoff.timer);
  handoff.on = false;
  filmPreload.inPlace = false;
  const oldFilm = filmVideo();
  const oldStars = starsVideo();
  const [nextFilm, nextStars] = filmPreload.videos.splice(0);
  oldFilm.removeAttribute("id");
  nextFilm.id = "film";
  nextFilm.classList.remove("film-next");
  nextFilm.removeAttribute("aria-hidden");
  const leaving = [oldFilm];
  if (nextStars) {
    oldStars.removeAttribute("id");
    nextStars.id = "film-stars";
    nextStars.classList.remove("film-next");
    leaving.push(oldStars);
  }
  for (const video of leaving) {
    video.pause();
    video.remove();
    video.removeAttribute("src");
    video.load();
  }
  bindFilmEvents(nextFilm);
  state.clip = "future";
  state.clipDone = false;
  setFilmState("ready");
  startFuture(true);
}

// The handoff did not work out: the future's copies stop, and this film ends the usual way.
function cancelHandoff() {
  if (!handoff.on) return;
  clearTimeout(handoff.timer);
  handoff.on = false;
  filmPreload.inPlace = false;                      // once is enough: this film ends the usual way
  for (const copy of filmPreload.videos) copy.pause();
  if (filmVideo().ended && state.clip === "past" && !state.clipDone) onClipEnded();
}


// ==================================================================================================
// # 4c · ON EVERY FRAME: the labels over the film, the time line, the live chart
// ==================================================================================================

// Where the film is in the simulation's time: between snapshots a and b, fraction u of the way.
function filmTimePosition() {
  if (hasFilmEnded()) {
    let snapshot = gameData.snapshots[gameData.snapshots.length - 1];
    if (state.clip === "past") snapshot = gameData.decision_snapshot;
    return { a: snapshot, b: snapshot, u: 0 };
  }
  return filmPosition(gameData, state.clip, filmVideo().currentTime || 0);
}

// A mass of stars in words: "12 billion suns", "3.4 billion suns" or "450 million suns".
function massInWords(mass) {
  if (mass >= 1e9) return `${(mass / 1e9).toFixed(mass >= 1e10 ? 0 : 1)} billion suns`;
  return `${Math.round(mass / 1e6)} million suns`;
}

// A star formation rate in words: "almost no new stars", "0.35 new suns a year" or "4.2 new suns a year".
function starFormationInWords(rate) {
  if (rate < 0.01) return "almost no new stars";
  let number = rate.toFixed(1);
  if (rate < 1) number = rate.toFixed(2);
  return `${number} new suns a year`;
}

// I write the labels over a clean film: how long ago, the mass of stars, the star formation, and whether the image
// blends two saved moments. All are real values, mixed with the same weight as the images.
function updateFilmLabels(position) {
  if (!isCleanFilm()) return;
  const labels = state.galaxy.labels && state.galaxy.labels[state.clip];
  let values;
  if (labels && labels.lookback_gyr.length) values = labelsOfThisFrame(labels);
  else values = labelsBetweenSnapshots(position);
  byId("l-when").textContent = values.lookback.toFixed(2);
  // * Films of the "motion" style move each particle along an estimated path instead of blending two images.
  let blendWords = "";
  if (values.blend > 0) {
    if (state.galaxy.style === "motion") blendWords = "estimated paths between two saved moments";
    else blendWords = "blend of two saved moments";
  }
  byId("l-blend").textContent = blendWords;
  byId("l-mass").textContent = `${massInWords(10 ** values.logMass)} of stars`;
  byId("l-sfr").textContent = starFormationInWords(values.starFormationRate);
}

// The film's own values, frame by frame (written by the render run in Python).
function labelsOfThisFrame(labels) {
  const lastFrame = labels.lookback_gyr.length - 1;
  // the number of the frame on screen now (time × frames per second), kept inside the list
  let frame = lastFrame;
  if (!hasFilmEnded()) frame = Math.min(lastFrame, Math.max(0, Math.floor((filmVideo().currentTime || 0) * gameData.fps)));
  return {
    lookback: labels.lookback_gyr[frame],
    logMass: labels.log_stellar_mass[frame],
    starFormationRate: labels.sfr[frame],
    blend: labels.blend[frame],
  };
}

// A number's log10 (never below 1e-4, so a zero does not break the maths).
function safeLog10(value) {
  return Math.log10(Math.max(value, 1e-4));
}

// The same values from the galaxy's time series: straight lines in time between two snapshots, masses and star
// formation straight in log10, and the blend weight after the first quarter (the films' own rule).
function labelsBetweenSnapshots(position) {
  const series = state.galaxy.series;
  const i = series.snap.indexOf(position.a);
  const j = series.snap.indexOf(position.b);
  const u = position.u;
  let blend = 0;
  if (position.a !== position.b) blend = Math.max(0, (u - 0.25) / 0.75);
  return {
    lookback: series.lookback[i] + u * (series.lookback[j] - series.lookback[i]),
    logMass: safeLog10(series.mstar[i]) + u * (safeLog10(series.mstar[j]) - safeLog10(series.mstar[i])),
    starFormationRate: 10 ** (safeLog10(series.sfr[i]) + u * (safeLog10(series.sfr[j]) - safeLog10(series.sfr[i]))),
    blend,
  };
}

// A round length for the scale bar: the first that takes at least 12 % of the film's width (else 20).
function roundScaleLength(filmWidthKpc) {
  for (const length of [5, 10, 20, 25, 50, 100]) {
    if (length / filmWidthKpc >= 0.12) return length;
  }
  return 20;
}

// I set the scale bar under the film (unless game.json gives its length). Runs when a film starts.
// ? kpc = kiloparsec, about 3,262 light years.
export function setScaleBar() {
  const filmWidthKpc = state.galaxy.gas_view_kpc[0];
  let kpc = state.galaxy.scale_bar_kpc;
  if (!kpc) kpc = roundScaleLength(filmWidthKpc);
  byId("l-scalebar").style.width = `${(kpc / filmWidthKpc) * 100}%`;
  const lightYears = Math.round((kpc * 3262) / 1000) * 1000;   // rounded to the thousand
  byId("l-scale").textContent = `${lightYears.toLocaleString("en")} light years`;
  byId("l-scale").parentElement.style.width = "40%";
}

// I fill the time line above the film: the past's part, then the future's part.
function updateTimeLine() {
  const video = filmVideo();
  let share = 0;                                    // how much of this clip has played (0 to 1)
  if (hasFilmEnded()) share = 1;
  else if (video.duration) share = video.currentTime / video.duration;
  let pastShare = 1;
  if (state.clip === "past") pastShare = share;
  let futureShare = 0;
  if (state.clip === "future") futureShare = share;
  byId("tl-past").style.width = `${pastShare * 100}%`;
  byId("tl-future").style.width = `${futureShare * 100}%`;
}

// I keep the small stars film in step with the big film.
function keepStarsFilmInStep() {
  const video = filmVideo();
  const insetVideo = starsVideo();
  if (!isCleanFilm() || !insetVideo.src) return;
  // if they drift more than 0.15 s apart, I put the small one back in step
  if (Math.abs(insetVideo.currentTime - video.currentTime) > 0.15) insetVideo.currentTime = video.currentTime;
  if (video.paused !== insetVideo.paused) {
    if (video.paused) insetVideo.pause();
    else insetVideo.play().catch(() => {});
  }
}

// The film screen's heartbeat: on every frame of the browser (about 60 a second) I draw the chart, write the
// labels and the time line, check the slowed end, keep the two films in step, and follow a handoff.
// Runs from startup to the end, forever; it does nothing when the film screen is not shown.
export function tick() {
  if (state.galaxy && document.body.dataset.screen === "film") {
    const position = filmTimePosition();
    const chart = currentChart();
    chart.draw(byId("chart"), gameData, state.galaxy, lookbackAt(state.galaxy.series, position));
    updateFilmLabels(position);
    updateTimeLine();
    checkSlowEnd();
    keepStarsFilmInStep();
    followHandoff();
  }
  requestAnimationFrame(tick);
}

// The chart chosen in the tabs (or the first one).
function currentChart() {
  for (const chart of chartsForGalaxy(state.galaxy)) {
    if (chart.id === state.chart) return chart;
  }
  return CHARTS[0];
}

// The charts this galaxy can show (the distance chart only for satellites).
function chartsForGalaxy(galaxy) {
  const charts = [];
  for (const chart of CHARTS) {
    if (!chart.only || (galaxy && chart.only(galaxy))) charts.push(chart);
  }
  return charts;
}

// I build the tabs above the chart. Runs at startup, when a film starts, and when a tab is clicked.
export function buildChartTabs() {
  const tabs = byId("chart-tabs");
  const charts = chartsForGalaxy(state.galaxy);
  let chosenIsShown = false;
  for (const chart of charts) {
    if (chart.id === state.chart) chosenIsShown = true;
  }
  if (!chosenIsShown) state.chart = charts[0].id;
  tabs.innerHTML = "";
  for (const chart of charts) {
    const tab = document.createElement("button");
    tab.className = "tab";
    tab.setAttribute("role", "tab");
    tab.textContent = chart.label;
    tab.setAttribute("aria-selected", String(chart.id === state.chart));
    tab.onclick = () => {
      state.chart = chart.id;
      buildChartTabs();
    };
    tabs.appendChild(tab);
  }
}

// The film opens out of the player's point in the sky ("zoom-in"), and closes back into it ("zoom-out").
export function zoomFilm(kind) {
  const stage = byId("stage");
  const rect = stage.getBoundingClientRect();
  const point = sky.playerScreen();
  stage.style.setProperty("--from-x", `${point.x - (rect.left + rect.width / 2)}px`);
  stage.style.setProperty("--from-y", `${point.y - (rect.top + rect.height / 2)}px`);
  stage.classList.remove("zoom-in", "zoom-out");
  void stage.offsetWidth;                         // ! restarts the CSS animation (it would not play twice otherwise)
  stage.classList.add(kind);
}


// ==================================================================================================
// # 4c · A ROUND: the past, the bet, the model thinking
// ==================================================================================================

// A normal round starts: I pick the galaxy, then play its past. Runs when the player clicks "Watch its past".
export function startRound() {
  state.mode = "game";
  state.box = findChosenBox();
  state.galaxy = pickGalaxyToPlay(state.box);
  buildChartTabs();                               // the distance chart only for satellites
  state.guess = null;
  state.verdict = false;
  state.rewatch = false;
  // the galaxy's point in the sky (its place on the map, or its mass and gas for an older game.json)
  sky.setPlayer({ x: state.galaxy.map_x ?? state.galaxy.log_mass, y: state.galaxy.map_y ?? state.galaxy.log_gas_fraction });
  const series = state.galaxy.series;
  let whereItLives = "a satellite of a bigger galaxy";
  if (state.galaxy.is_central) whereItLives = "the main galaxy of its group";
  byId("past-text").textContent = `Its past, from ${billionYearsAgo(series.snap[0]).toFixed(1)} to ${billionYearsAgo(gameData.decision_snapshot).toFixed(1)} billion years ago: `
    + `${whereItLives}.`;
  endSuspense();
  byId("thinking").hidden = true;
  setScaleBar();
  setPhase("past");
  showScreen("film");
  zoomFilm("zoom-in");
  playClip("past");
}

// A clip has ended: what comes next depends on the clip and the kind of play. Runs on the film's "ended" event.
export function onClipEnded() {
  if (handoff.on && state.clip === "past") return;   // the future is taking over (or gives up: cancelHandoff ends it)
  if (state.clip === "past" && startHandoff()) return;   // a slow computer missed the last frame: it takes over now
  state.clipDone = true;

  // a film without a bet (a remarkable galaxy, a galaxy met again, a preview)
  if (state.mode === "showcase" || state.mode === "replay" || state.mode === "preview") {
    if (state.clip === "past" && playsStraightThrough()) startFuture();
    else if (state.clip === "past") pauseThenPlayFuture();
    else startFinale();
    return;
  }

  // a normal round
  if (state.clip === "past" && !state.guess && state.galaxy) {
    setPhase("bet");                                 // in the middle of the screen (fixed): no scrolling needed
    sealGauge();                                     // the model's gauge, beside the film behind your choice
    document.querySelector('[data-guess="off"]').focus({ preventScroll: true });
  }
  if (state.clip === "future" && state.rewatch) {
    setTimeout(backToSky, REDUCED_MOTION ? 200 : 900);
  } else if (state.clip === "future") {
    startFinale();                                   // (usually started already, at the end of the film's motion)
  }
}

// No bet: a short pause at the moment of the bet, then the future.
function pauseThenPlayFuture() {
  // * A token: if the player leaves during the pause, endSuspense() clears it and the future never starts.
  const pauseToken = {};
  state.pauseToken = pauseToken;
  setTimeout(() => {
    if (state.pauseToken !== pauseToken) return;
    state.pauseToken = null;
    startFuture();
  }, REDUCED_MOTION ? 300 : PAUSE_BEFORE_FUTURE_MS);
}

// The player bets. Runs when they click "It switches off" or "It keeps going".
export function makeGuess(guess) {
  if (!state.galaxy || state.guess) return;
  state.guess = guess;
  for (const element of document.querySelectorAll(".your-bet")) {
    if (guess === "off") element.textContent = "it switches off";
    else element.textContent = "it keeps going";
    element.className = `your-bet ${guess}`;
  }
  setPhase("thinking");
  showModelReading();
}

// Suspense: the model "reads" its 17 inputs one after the other before its bet is ready (its answer stays sealed).
// ! 5.6 s of reading, then 0.8 s held (MODEL_THINKING_MS and MODEL_THINKING_HOLD_MS in game.js).
function showModelReading() {
  byId("veil").classList.add("on");
  byId("thinking").hidden = false;
  const dots = byId("thinking-dots");
  dots.innerHTML = "<li></li>".repeat(MODEL_INPUTS.length);   // one dot per input
  const dotItems = [...dots.children];
  const totalMs = REDUCED_MOTION ? 1200 : MODEL_THINKING_MS;
  const startTime = performance.now();
  let shownInput = -1;
  // one frame of the reading: which input is read now, and the dots read so far
  const readingFrame = (time) => {
    const progress = Math.min(1, (time - startTime) / totalMs);
    const readingNow = Math.min(MODEL_INPUTS.length - 1, Math.floor(progress * MODEL_INPUTS.length));
    if (readingNow !== shownInput) {
      shownInput = readingNow;
      byId("thinking-item").innerHTML = `<span>${MODEL_INPUTS[readingNow]}</span>`;
      for (let j = 0; j < dotItems.length; j++) dotItems[j].classList.toggle("read", j <= readingNow);
    }
    if (progress < 1) requestAnimationFrame(readingFrame);
    else setTimeout(showModelReady, MODEL_THINKING_HOLD_MS);
  };
  requestAnimationFrame(readingFrame);
}

// The model has read everything: its bet is ready, and "Show the future" comes.
function showModelReady() {
  byId("veil").classList.remove("on");
  byId("thinking").hidden = true;
  setPhase("ready");
  byId("play-future").focus({ preventScroll: true });
  keepInView(document.querySelector('.phase[data-phase="ready"]'));
}
