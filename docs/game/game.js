// ==================================================================================================
// # FILE: game.js  ·  PARTS 0 SETTINGS, 1 DATA, 2 MATHS and 6 STARTUP
// #   WILL IT SWITCH OFF? The galaxy game. READ THIS FILE FIRST.
// #   The player picks a kind of galaxy in a sky of 12,710 real simulated galaxies, watches its real past,
// #   bets whether it will stop making stars ("switch off"), lets a machine-learning model bet too, then
// #   watches the real future and sees who was right.
// #   This file holds the settings, the data, the small maths, and the startup (at the very bottom).
// #   Every screen of the game has its own file in screens/ (part 4). CODE_GUIDE.md gives the reading order.
// ==================================================================================================
//
// The seven parts of the game, with the same numbers in every file and in CODE_GUIDE.md:
//   0 SETTINGS   this file: the options, timings and words of the game, and the `state` of a round
//   1 DATA       this file: where the media files are, and what the player has already met
//   2 MATHS      this file: from the player's answers to a box of galaxies and one galaxy; counts; dates
//   3 DRAWING    sky.js (the sky of points), viewer3d.js (the 3D galaxy), charts.js (the live charts)
//   4 SCREENS    screens/4a-... to 4i-..., one file per part of the game, in the order a player meets them
//   5 SOUND      sound.js (the music and the small sounds)
//   6 STARTUP    this file, at the bottom: I load the data, build the sky and connect every button
//
// ? The data files: data/game.json and data/map.json, built by src/game_assets.py in the capstone. The films and
// ? the 3D files are in media/<galaxy id>/ (or at MEDIA_BASE, when the heavy files are served from elsewhere).
//
// * Parts 0 to 2 only define things. Nothing happens until startGame(), in part 6 at the very bottom, runs.

import { drawDistance, drawFuel, drawSsfr, hasHostDistance } from "./charts.js";
import { Sky } from "./sky.js";
import { fitSkyToScreen, showScreen } from "./screens/4a-screens.js";
import { answerQuestion, clearAnswer, openChooseScreen, showQuestion, updateChoice } from "./screens/4b-choose.js";
import { bindFilmEvents, buildChartTabs, filmVideo, makeGuess, onClipEnded, playClip, setPhase, startRound, tick, zoomFilm } from "./screens/4c-film.js";
import { endSuspense, placeGauge, sealGauge, showNeedleLanding, startFuture } from "./screens/4d-suspense.js";
import { FINE_POINTER, buildHomeCards, buildPreviewList, homeMapMarks, leaveMeetScreen, lightCard, openShowcaseList, showcaseItems, startShowcaseFilm, watchAgain } from "./screens/4f-showcase.js";
import { fullScreenChanged, pageFullScreenAvailable, setPseudoFullScreen, toggleFullScreen, togglePageFullScreen } from "./screens/4g-fullscreen.js";
import { open3dScreen, wire3dControls } from "./screens/4h-view3d.js";
import { describeHeroGalaxy, describeMotionFilms, playOpening } from "./screens/4i-opening.js";


// ==================================================================================================
// # 0 · SETTINGS
// #   The page's options (read from the address bar), the timings of the animations, the words shown
// #   on screen, and the one `state` object that remembers where the player is in a round.
// #   Every setting of the game lives here, also the screens' own (a screen file imports the ones it uses).
// ==================================================================================================

// ---- 0a · options from the address bar ------------------------------------------------------------

// I read the options written after "?" in the address bar (for example ?media=... or ?preview=sharp).
const addressOptions = new URLSearchParams(location.search);

// Where the heavy media files (films, 3D clouds, stills) are. ?media=<address> overrides the local folder.
export const MEDIA_BASE = addressOptions.get("media") || "media/";

// ?preview=sharp: the same game with a few galaxies in a sharper rendering style (data/game_preview.json;
// those galaxies carry their own "media_dir"). The normal page is unchanged.
const PREVIEW_MODE = addressOptions.get("preview") === "sharp";

// ?films=motion: the same game with new films for some galaxies (data/game_motion.json; those galaxies carry
// their own "media_dir"), until they are approved. Without that file the page falls back to game.json.
const MOTION_FILMS_MODE = addressOptions.get("films") === "motion";

// * The player can ask their computer for less motion (an accessibility setting). Then I skip or shorten animations.
export const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---- 0b · the charts under the film --------------------------------------------------------------

// The live chart under the film has tabs: star formation, fuel left, and (satellites only) the distance to the
// big galaxy. Each tab says which drawing function of charts.js draws it.
// ? "ssfr" = specific star formation rate: new stars per year divided by the stars already there.
export const CHARTS = [
  { id: "ssfr", label: "star formation", draw: drawSsfr },
  { id: "fuel", label: "fuel left", draw: drawFuel },
  { id: "distance", label: "distance to the big galaxy", draw: drawDistance, only: hasHostDistance },   // satellites only
];

// ---- 0c · the model "thinking" -------------------------------------------------------------------

// What the model reads, shown one after the other while it "thinks": its 17 inputs, in plain words.
export const MODEL_INPUTS = ["its mass of stars", "how fast it makes stars", "its gas compared with its stars", "its size",
  "the mass of its dark-matter halo", "its black hole's mass", "how fast its black hole grows", "whether it has a black hole",
  "whether it is alone or a satellite", "the black hole's wind energy", "the black hole's heating energy",
  "whether the wind mode is on", "the share of wind energy", "its distance to the centre of its group",
  "its neighbours within 3.7 million light years", "its neighbours within 7.4 million light years",
  "the distance to the nearest big galaxy"];

// ! Tuned by eye: the model reads its 17 inputs for 5.6 s, then holds 0.8 s before its bet is ready (6.4 s in all).
export const MODEL_THINKING_MS = 5600;
export const MODEL_THINKING_HOLD_MS = 800;

// A galaxy met again or previewed (no bet): a short pause between its past and its future.
export const PAUSE_BEFORE_FUTURE_MS = 1200;

// ---- 0d · the suspense at the end of the future film ---------------------------------------------

// The suspense of the future (in seconds): the end of the film is slowed down, then a short black, then the verdict
// in large type. From the third film on, I use the shorter version.
//   slowSpan: how many seconds of film are slowed   slowRate: the playing speed while slowed
//   black:    how long the black lasts              word:     how long the verdict word stays
export const SUSPENSE = {
  long: { slowSpan: 0.6, slowRate: 0.3, black: 0.4, word: 1.1 },
  short: { slowSpan: 0.4, slowRate: 0.4, black: 0.3, word: 0.8 },
};

// ---- 0e · the four questions ---------------------------------------------------------------------

// The four questions, in the order they are asked.
export const QUESTION_KEYS = ["size", "gas", "wind", "place"];

// The answers as short words, for the row of answers given so far.
export const SHORT_ANSWERS = {
  size: { small: "Small", medium: "Medium", large: "Large" },
  gas: { "lots of gas": "Lots of gas", "some gas": "Some gas", "little gas": "Little gas" },
  wind: { quiet: "Quiet black hole", "blowing wind": "Black-hole wind" },
  place: { alone: "Alone", "orbiting a bigger galaxy": "Around a bigger galaxy" },
};

// The topic of each question, as written on the row of answers.
export const QUESTION_TOPICS = { size: "Size", gas: "Gas", wind: "Black hole", place: "Where it lives" };

// ---- 0f · the screens' own settings (part 4, in screens/) -----------------------------------------

// 4a: the order of the screens, so I can tell going forward from coming back (the slide goes the other way).
export const SCREEN_ORDER = { home: 0, showcase: 1, choose: 1, meet: 2, film: 3, verdict: 4, "3d": 5 };

// 4b: the rolling counter of galaxies.
export const COUNTER_ROLL_MS = 600;           // a roll of the counter; the last two digits roll a little longer
export const NEXT_QUESTION_DELAY_MS = 860;    // after a choice: the count rolls down, then the next question comes
// * A reel holds five turns of the digits 0 to 9; at rest it shows the fourth turn, so it can roll either way.
export const REEL_REST_POSITION = 30;

// 4d: the model's gauge, a half dial drawn in index.html: 0 % on the left, 100 % on the right; blue below the
// model's line ("keeps going"), red past it. cx, cy: its centre; r: its radius (in the SVG's own units).
export const GAUGE_DIAL = { cx: 100, cy: 100, r: 78 };

// 4e: the tick and the cross shown beside the two bets on the verdict screen.
export const ICON_RIGHT = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10.5l4 4 8-9"/></svg>';
export const ICON_WRONG = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 5l10 10M15 5L5 15"/></svg>';

// 4f: why each remarkable galaxy is remarkable, by id: the line or two of its intro screen.
// ? Every fact was checked against the simulation (TNG100-1, around snapshot 78, 3.5 billion years ago; the Milky Way:
// ? 1.65 Suns of new stars a year, a halo of 1.3e12 Suns, a central black hole of 4.1e6 Suns). Names and stories
// ? come from game.json.
export const SHOWCASE_INTRO = {
  395850: "One of the fastest star makers in the whole simulation, and the fastest of its size. Every year it turns 49 Suns' "
    + "worth of gas into new stars, 30 times the Milky Way. In just 120 million years, its pace tripled.",
  269639: "One of the 7 fastest star makers in the whole simulation: 39 Suns a year. Then, in under a billion years, its star "
    + "making crashed more than a thousandfold. The likely culprit: a black hole 45 times heavier than the Milky Way's.",
  224668: "A small galaxy that dived deep into a group ten times heavier than the Milky Way's, at 2.5 million km/h. "
    + "The plunge swept away 95 % of its gas, which now trails behind it like jellyfish tentacles.",
};

// 4h: the 3D view's playing speed: one saved moment (about 160 million years) every 1.1 s.
export const SECONDS_PER_SNAPSHOT_3D = 1.1;

// 4i: the opening plays once per visit (remembered in sessionStorage under this name), and lasts this long.
export const OPENING_SEEN_KEY = "will-it-switch-off:intro-seen";
export const OPENING_MS = 6400;

// ---- 0g · the state of a round -------------------------------------------------------------------

// A short name for document.getElementById: byId("film") is the element whose id is "film" in index.html.
export function byId(id) {
  return document.getElementById(id);
}

// The one object that remembers where the player is. Every screen reads and writes it.
//   mode:          "game" (a normal round), "showcase" (a remarkable galaxy), "replay" (a galaxy met again)
//                  or "preview" (?preview=sharp)
//   choice:        the answers given so far, for example { size: "medium", gas: "some gas" }
//   questionIndex: the question open now (0 to 3)
//   galaxy:        the galaxy being played (its entry in game.json)
//   box:           the box of galaxies that fit the four answers
//   clip:          the film playing: "past" or "future";   clipDone: whether that film has ended
//   guess:         the player's bet: "off", "on", or null before the bet
//   verdict:       whether the verdict of this film has been shown
//   rewatch:       whether the player is watching the future again (no suspense then)
//   rounds, playerScore, modelScore: the score
//   chart:         the tab of the chart under the film
//   suspense:      the suspense of the future film playing now (see 4d)
// Some fields are added later by the screens: showcaseIndex and meetFrom (4f), pauseToken (4c), finaleToken (4d).
export const state = { mode: "game", choice: {}, questionIndex: 0, galaxy: null, box: null, clip: "past", clipDone: false,
  guess: null, verdict: false, rewatch: false, rounds: 0, playerScore: 0, modelScore: 0, chart: CHARTS[0].id, suspense: null };

// The remarkable galaxies of the home page play straight through: no pause between past and future, no slowed end.
export function playsStraightThrough() {
  return state.mode === "showcase";
}

// The data and the sky, filled in by startGame() (part 6) once the page has loaded them.
//   gameData: data/game.json (the galaxies, their boxes, the films' timeline)
//   skyData:  data/map.json (the 12,710 points of the sky)
//   sky:      the drawing of the sky (class Sky, from sky.js)
//   skyEdges: where the sky's two axes are cut into small / medium / large and little / some / lots of gas
export let gameData, sky, skyEdges, skyData;


// ==================================================================================================
// # 1 · DATA: the media files, and what the player has already met
// #   game.json and map.json themselves are loaded in startGame() (part 6). Here: where each galaxy's
// #   films and 3D files are, and the browser's memory (localStorage), so a player who comes back finds
// #   the galaxies they already met. If the browser blocks storage, I remember for this visit only.
// ==================================================================================================

// I build the address of one of a galaxy's files: its own folder if it has one, else media/<id>/.
// Runs whenever a film, a still or a 3D file is needed.
export function mediaFile(galaxy, fileName) {
  let folder = MEDIA_BASE;
  if (galaxy.media_dir) folder = galaxy.media_dir;
  return `${folder}${galaxy.id}/${fileName}`;
}

// The names under which the browser remembers the player's galaxies.
const PLAYED_STORAGE_KEY = "will-it-switch-off:played";
const FOUND_STORAGE_KEY = "will-it-switch-off:found";

// The boxes already played: "size|gas|wind|place" -> the id of the galaxy that played in that box.
export const playedBoxes = new Map();
// Every galaxy the player has met, for the map of the home page (a box can hold two, so they are kept apart).
export const foundGalaxies = new Set();

// I read the player's memory once, when this file loads.
loadPlayerMemory();

// I fill playedBoxes and foundGalaxies from the browser's memory. Runs once, when the page opens.
function loadPlayerMemory() {
  try {
    const savedBoxes = JSON.parse(localStorage.getItem(PLAYED_STORAGE_KEY) || "{}");
    for (const [boxKey, galaxyId] of Object.entries(savedBoxes)) playedBoxes.set(boxKey, galaxyId);
  } catch (error) {
    // ? a private window, or storage blocked: I remember for this visit only
  }
  try {
    const savedIds = JSON.parse(localStorage.getItem(FOUND_STORAGE_KEY) || "[]");
    for (const galaxyId of savedIds) foundGalaxies.add(String(galaxyId));
  } catch (error) {
    // ? this visit only
  }
  // a galaxy played in a box was met too
  for (const galaxyId of playedBoxes.values()) foundGalaxies.add(String(galaxyId));
}

// I write a box's four answers as one text, for example "medium|some gas|quiet|alone".
// Runs whenever I look up or save a played box.
export function boxKeyOf(box) {
  const answers = [];
  for (const key of QUESTION_KEYS) answers.push(box[key]);
  return answers.join("|");
}

// I remember that the player met this galaxy in this box (in memory, and in the browser for next time).
// Runs when the verdict of a normal round is shown.
export function rememberGalaxyMet(box, galaxy) {
  playedBoxes.set(boxKeyOf(box), galaxy.id);
  foundGalaxies.add(String(galaxy.id));
  try {
    localStorage.setItem(PLAYED_STORAGE_KEY, JSON.stringify(Object.fromEntries(playedBoxes)));
    localStorage.setItem(FOUND_STORAGE_KEY, JSON.stringify([...foundGalaxies]));
  } catch (error) {
    // ? storage blocked: this visit only
  }
}


// ==================================================================================================
// # 2 · MATHS: from the player's answers to a galaxy
// #   The four answers (size, gas, black hole, where it lives) make a "box" of galaxies (cut beforehand
// #   by src/game_assets.py). Here I find the box, pick the galaxy whose film plays, find which points of
// #   the sky fit the answers so far, count them, and turn a snapshot number into "billion years ago".
// ==================================================================================================

// I find the box that matches the four answers (or null). Runs when a round starts and when the answers change.
export function findChosenBox() {
  const choice = state.choice;
  for (const box of gameData.boxes) {
    const sameAnswers = box.size === choice.size && box.gas === choice.gas && box.wind === choice.wind && box.place === choice.place;
    if (sameAnswers) return box;
  }
  return null;
}

// I pick the galaxy whose film plays for this box. Runs when the player clicks "Watch its past".
// * Usually the box's most typical galaxy (the "keeper"). Where more than 5 % of the box switched off, the box's most
// * typical switched-off galaxy (the "quencher") plays instead, as often as such galaxies really occur: the chance
// * is the box's real share of switch-offs.
export function pickGalaxyToPlay(box) {
  let useQuencher = false;
  if (box.quencher) {
    if (!box.keeper) useQuencher = true;
    else useQuencher = Math.random() < box.quenched_share;
  }
  const galaxyId = useQuencher ? box.quencher : box.keeper;
  return gameData.galaxies[String(galaxyId)];
}

// I cut a list of values into three equal groups and return the two cut points (at one third and two thirds).
// Runs once at startup, and only for an older map.json that does not carry its own cut points.
function tertileEdges(values) {
  const sorted = Float64Array.from(values).sort();
  const oneThird = sorted[Math.floor(sorted.length / 3)];
  const twoThirds = sorted[Math.floor((2 * sorted.length) / 3)];
  return [oneThird, twoThirds];
}

// I say whether a box agrees with every answer given so far (an unanswered question accepts all).
function boxFitsAnswers(box, choice) {
  for (const key of QUESTION_KEYS) {
    if (choice[key] && box[key] !== choice[key]) return false;
  }
  return true;
}

// I mark which points of the sky fit the answers so far: one number per point, 1 (fits) or 0 (does not).
// Runs after every answer, to narrow the sky.
export function whichPointsFit() {
  const choice = state.choice;
  const pointCount = sky.n;
  const fits = new Uint8Array(pointCount);
  if (sky.box) {
    // the exact way: map.json says which box each point belongs to
    const boxFits = [];
    for (const box of gameData.boxes) boxFits.push(boxFitsAnswers(box, choice));
    for (let i = 0; i < pointCount; i++) fits[i] = boxFits[sky.box[i]] ? 1 : 0;
    return fits;
  }
  // ? the older way (an older map.json): I cut the sky's axes myself
  for (let i = 0; i < pointCount; i++) fits[i] = pointFitsOldWay(i, choice) ? 1 : 0;
  return fits;
}

// Which third of the range a value falls in: 0 below the first edge, 1 between the edges, 2 above the second.
function tierOf(value, edges) {
  if (value < edges[0]) return 0;
  if (value < edges[1]) return 1;
  return 2;
}

// For an older map.json: whether point number `i` of the sky fits the answers, from its place on the two axes.
function pointFitsOldWay(i, choice) {
  const SIZE_TIER = { small: 0, medium: 1, large: 2 };
  const GAS_TIER = { "little gas": 0, "some gas": 1, "lots of gas": 2 };
  if (choice.size && tierOf(sky.x[i], skyEdges.size) !== SIZE_TIER[choice.size]) return false;
  if (choice.gas && tierOf(sky.y[i], skyEdges.gas) !== GAS_TIER[choice.gas]) return false;
  if (choice.place && (choice.place === "alone") !== (sky.central[i] === 1)) return false;
  // the wind answer only counts once map.json carries each point's wind
  if (choice.wind && sky.wind && (choice.wind === "blowing wind") !== (sky.wind[i] === 1)) return false;
  return true;
}

// I count the galaxies that fit the answers so far: the sizes of the boxes that agree with every answer.
// Runs after every answer, for the rolling counter.
export function countGalaxiesThatFit() {
  let total = 0;
  for (const box of gameData.boxes) {
    if (boxFitsAnswers(box, state.choice)) total += box.n;
  }
  return total;
}

// How long ago a snapshot was, in billion years, read from the current galaxy's own time series.
export function billionYearsAgo(snapshot) {
  const series = state.galaxy.series;
  return series.lookback[series.snap.indexOf(snapshot)];
}

// How long ago a snapshot was, in billion years, read from the first galaxy whose series has it (null if none).
// Runs at startup, for the words about the opening picture.
export function billionYearsAgoAnyGalaxy(snapshot) {
  for (const galaxy of Object.values(gameData.galaxies)) {
    const series = galaxy.series;
    if (series && series.snap && series.snap.includes(snapshot)) return series.lookback[series.snap.indexOf(snapshot)];
  }
  return null;
}


// ==================================================================================================
// # 3 · DRAWING (not in this file)
// #   The sky of points is drawn by sky.js (class Sky), the 3D galaxy by viewer3d.js (class
// #   GalaxyViewer, loaded only when the player opens the 3D view), the live charts by charts.js.
// #   The galaxy films are MP4 files rendered beforehand in Python (src/tng_game_render.py and
// #   src/game_showcase_motion.py in the capstone).
// ==================================================================================================


// ==================================================================================================
// # 4 · SCREENS (in screens/, one file per part of the game, in the order a player meets them)
// #   The screens are <section>s of index.html. showScreen(name) shows one by writing
// #   <body data-screen="name">, and game.css does the rest.
// #     4a-screens.js     changing screens, the sky's height on a phone
// #     4b-choose.js      the four questions, the rolling counter, the narrowing sky
// #     4c-film.js        the film player, the past, the bet, the model "thinking"
// #     4d-suspense.js    the future film, the model's gauge, the slowed end, the black, the big verdict
// #     4e-verdict.js     the truth, the score, back to the sky
// #     4f-showcase.js    the three remarkable galaxies, the home cards and the home map
// #     4g-fullscreen.js  full screen for the film, the 3D view or the whole game
// #     4h-view3d.js      the 3D view and its time bar
// #     4i-opening.js     the opening: one real galaxy shrinks into its point of light
// ==================================================================================================


// ==================================================================================================
// # 5 · SOUND (not in this file)
// #   sound.js plays the music and the small sounds. It never calls this file: it watches
// #   <body data-screen>, data-mode and data-galaxy (written by showScreen() in screens/4a-screens.js)
// #   and window.gameScore (written in loadData() below).
// ==================================================================================================


// ==================================================================================================
// # 6 · STARTUP: loading the data and connecting every button
// #   startGame() runs once when the page opens: I load game.json and map.json, build the sky, start the
// #   opening, and connect each button of index.html to the function that handles it. If the data cannot
// #   load, I show a plain message instead of a blank page.
// ==================================================================================================

// I start the whole game, one part after the other. Runs once, at the very bottom of this file.
async function startGame() {
  await loadData();
  showSkyAndOpening();
  wireStartAndHome();
  wireQuestions();
  wireFilm();
  wireFullScreen();
  wireVerdict();
  wireRemarkableGalaxies();
  wireGalaxyMetBefore();
  wireShowcaseEnd();
  wire3dScreen();
  byId("made-link").onclick = () => byId("made").showModal();   // "How this was made"
  startFrameLoopAndLayout();
}

// Which game file to load: a trial version when the address asks for one, else data/game.json.
function chooseGameFile() {
  if (PREVIEW_MODE) return "data/game_preview.json";
  if (MOTION_FILMS_MODE) return "data/game_motion.json";
  return "data/game.json";
}

// I load the game file. With ?films=motion and no such file, I fall back to the usual game.json.
function loadGameFile(gameFile) {
  return fetch(gameFile)
    .then((response) => {
      if (!response.ok) throw new Error(`no ${gameFile}`);
      return response.json();
    })
    .catch((error) => {
      if (!MOTION_FILMS_MODE) throw error;
      return fetch("data/game.json").then((response) => response.json());
    });
}

// I load the two data files at the same time, then share some numbers with sound.js. Runs first in startGame().
async function loadData() {
  const gameFile = chooseGameFile();
  const [loadedGame, loadedSky] = await Promise.all([loadGameFile(gameFile), fetch("data/map.json").then((response) => response.json())]);
  gameData = loadedGame;
  skyData = loadedSky;
  // * For the music of the remarkable galaxies (sound.js): each galaxy's real numbers and the films' clock.
  // ! sound.js reads these exact names: series, timeline, fps, offLine, first, decision.
  window.gameScore = {
    series: (galaxyId) => gameData.galaxies[String(galaxyId)]?.series || null,
    timeline: gameData.timeline,
    fps: gameData.fps,
    offLine: gameData.quenched_ssfr || 1e-11,
    first: gameData.snapshots[0],
    decision: gameData.decision_snapshot,
  };
}

// I build the sky of points and the texts that depend on the data, then start the opening.
function showSkyAndOpening() {
  sky = new Sky(byId("sky"), skyData);
  skyEdges = skyData.edges || { size: tertileEdges(sky.x), gas: tertileEdges(sky.y) };
  // the model's line, for example "52 %" (the non-breaking space keeps the % with its number)
  byId("made-threshold").textContent = `${Math.round(gameData.threshold * 100)} %`;
  describeMotionFilms();
  describeHeroGalaxy();
  byId("go-choose").disabled = false;
  playOpening();
}

// The home page's Start button, and the title in the top bar (it takes the player back to the home page).
function wireStartAndHome() {
  byId("go-choose").onclick = openChooseScreen;
  byId("home-link").onclick = goHome;
}

// Back to the home page from anywhere. Runs when the player clicks the title in the top bar.
function goHome() {
  filmVideo().pause();
  endSuspense();
  state.mode = "game";
  sky.setPlayer(null);
  sky.setMarks([]);
  sky.set({ kind: "plain" });
  showScreen("home");
}

// Each answer button of the four questions.
function wireQuestions() {
  for (const question of document.querySelectorAll(".question")) {
    for (const option of question.querySelectorAll(".option")) {
      option.setAttribute("aria-pressed", "false");
      option.onclick = () => answerQuestion(question.dataset.key, option.dataset.value, option);
    }
  }
}

// The film screen: watch the past (again), the two bets, show the future, skip a missing film.
function wireFilm() {
  byId("go-past").onclick = startRound;
  byId("replay-past").onclick = () => playClip("past");
  // from the bet (which covers the film): the bet steps aside while the past plays again, and comes back at its end
  byId("replay-past-2").onclick = () => {
    setPhase("past");
    playClip("past");
  };
  for (const betButton of document.querySelectorAll("[data-guess]")) {
    betButton.onclick = () => makeGuess(betButton.dataset.guess);
  }
  const betPanel = document.querySelector('.phase[data-phase="bet"]');
  betPanel.addEventListener("keydown", moveBetFocusWithArrows);
  byId("play-future").onclick = () => {
    setPhase("future");
    startFuture();
  };
  bindFilmEvents(filmVideo());
  byId("film-skip").onclick = () => {
    if (!state.clipDone) onClipEnded();
  };
}

// The bet with the keyboard: Tab, Enter and Space work as on any button, and the arrow keys jump from one answer
// to the other. Runs on every key pressed inside the bet panel.
function moveBetFocusWithArrows(event) {
  const betButtons = [...document.querySelectorAll("[data-guess]")];
  const focusedIndex = betButtons.indexOf(document.activeElement);
  const isArrow = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key);
  if (focusedIndex < 0 || !isArrow) return;
  event.preventDefault();                          // no page scroll with the arrows
  betButtons[1 - focusedIndex].focus();            // there are two answers: 0 -> 1 and 1 -> 0
}

// The full-screen buttons (film, 3D view, whole game), and Escape to leave the pseudo full screen.
function wireFullScreen() {
  byId("fullscreen").onclick = () => toggleFullScreen(byId("film-box"));
  byId("viewer-fs").onclick = () => toggleFullScreen(byId("viewer"));
  byId("page-fs").hidden = !pageFullScreenAvailable();
  byId("page-fs").onclick = togglePageFullScreen;
  document.addEventListener("fullscreenchange", fullScreenChanged);
  document.addEventListener("webkitfullscreenchange", fullScreenChanged);
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    for (const element of document.querySelectorAll(".pseudo-full")) setPseudoFullScreen(element, false);
  });
}

// The verdict screen: play again, watch the future again, the truth rings in the sky, the 3D view, and back.
function wireVerdict() {
  const playAgain = () => {
    filmVideo().pause();
    sky.setPlayer(null);
    openChooseScreen();
  };
  byId("again").onclick = playAgain;
  byId("again-3d").onclick = playAgain;
  byId("rewatch").onclick = watchFutureAgain;
  byId("map-truth").onclick = toggleTruthRings;
  byId("go-3d").onclick = open3dScreen;
  byId("back-film").onclick = () => {
    if (state.mode === "game") showScreen("verdict");
    else showScreen("film");
  };
}

// "Watch the future again": both bets are known, so no slowed end; the model's needle already where it stopped.
function watchFutureAgain() {
  endSuspense();
  state.rewatch = true;
  setPhase("future");
  showScreen("film");
  zoomFilm("zoom-in");
  sealGauge();
  showNeedleLanding(state.galaxy.model_probability);
  playClip("future");
}

// The "truth" button of the verdict: rings in the sky around the galaxies that really switched off, on or off.
function toggleTruthRings() {
  const button = byId("map-truth");
  const ringsOn = button.getAttribute("aria-pressed") !== "true";
  button.setAttribute("aria-pressed", String(ringsOn));
  sky.set({ kind: "chance", rings: ringsOn });
}

// The remarkable galaxies: their number on the buttons, the home cards, the home map, the list, their intro screen.
function wireRemarkableGalaxies() {
  const count = showcaseItems().length;
  if (count) {
    const words = countOfRemarkableGalaxiesInWords(count);
    byId("go-showcase-2").textContent = `Curious? Meet ${words}`;
    byId("showcase-title").textContent = words[0].toUpperCase() + words.slice(1);
    byId("go-showcase-2").hidden = false;
  }
  buildHomeCards();
  sky.setMarks(homeMapMarks());                    // the first home page: the three remarkable galaxies, and any met before
  wireHomeMap();
  if (PREVIEW_MODE) buildPreviewList();
  byId("go-showcase-2").onclick = openShowcaseList;
  byId("meet-go").onclick = () => startShowcaseFilm(state.showcaseIndex);
  byId("meet-back").onclick = leaveMeetScreen;
  byId("showcase-back").onclick = () => {
    sky.setMarks([]);
    sky.set({ kind: "plain" });
    showScreen("home");
  };
  byId("show-leave").onclick = leaveFilmWithoutBet;
  byId("show-back").onclick = leaveFilmWithoutBet;
}

// "three remarkable galaxies", "two remarkable galaxies"... for the buttons.
function countOfRemarkableGalaxiesInWords(count) {
  if (count === 1) return "a remarkable galaxy";
  if (count === 2) return "two remarkable galaxies";
  if (count === 3) return "three remarkable galaxies";
  return `${count} remarkable galaxies`;
}

// The way out of a film without a bet: back to the questions (a galaxy met again), back home (a preview),
// or back to the list of remarkable galaxies.
function leaveFilmWithoutBet() {
  if (state.mode === "replay") {
    openChooseScreen();
  } else if (state.mode === "preview") {
    filmVideo().pause();
    endSuspense();
    sky.setPlayer(null);
    sky.set({ kind: "plain" });
    state.mode = "game";
    showScreen("home");
  } else {
    openShowcaseList();
  }
}

// The other way round from the cards: a remarkable galaxy under the mouse on the home map lights its card; a click
// opens it.
function wireHomeMap() {
  const skyCanvas = byId("sky");
  let litCard = -1;                                 // the card lit from the map (-1: none)

  skyCanvas.addEventListener("mousemove", (event) => {
    if (document.body.dataset.screen !== "home" || !FINE_POINTER.matches) return;
    const markIndex = sky.markAt(event.clientX, event.clientY);
    // the three remarkable galaxies are the last marks of the map
    let card = -1;
    if (markIndex >= 0) card = markIndex - (sky.marks.length - showcaseItems().length);
    if (card === litCard) return;
    if (litCard >= 0) lightCard(litCard, false);
    litCard = card;
    if (card >= 0) lightCard(card, true);
    skyCanvas.style.cursor = card >= 0 ? "pointer" : "";
  });

  skyCanvas.addEventListener("mouseleave", () => {
    if (litCard >= 0) lightCard(litCard, false);
    litCard = -1;
    skyCanvas.style.cursor = "";
  });

  skyCanvas.addEventListener("click", () => {
    if (document.body.dataset.screen !== "home" || litCard < 0) return;
    const cardButton = byId("home-cards-list").querySelectorAll("button.card")[litCard];
    if (cardButton) cardButton.click();
  });
}

// All four answers lead to a galaxy already met: pick another, or watch it again.
function wireGalaxyMetBefore() {
  byId("met-other").onclick = () => {
    const lastQuestion = QUESTION_KEYS.length - 1;
    clearAnswer(QUESTION_KEYS[lastQuestion]);
    updateChoice();
    showQuestion(lastQuestion);
  };
  byId("met-again").onclick = watchAgain;
}

// The end panel of a film without a bet: watch again, or the 3D view.
function wireShowcaseEnd() {
  byId("show-again").onclick = () => {
    endSuspense();
    state.verdict = false;
    setPhase("show");
    playClip("past");
  };
  byId("show-3d").onclick = open3dScreen;
}

// The 3D screen: a double click on the drawing for full screen, and its time bar and buttons.
function wire3dScreen() {
  byId("viewer").addEventListener("dblclick", (event) => {
    if (event.target.tagName === "CANVAS") toggleFullScreen(byId("viewer"));
  });
  wire3dControls();
}

// I start the film's frame loop (tick, 60 times a second) and keep the layout right when the window changes size.
function startFrameLoopAndLayout() {
  buildChartTabs();
  requestAnimationFrame(tick);
  window.addEventListener("resize", fitSkyToScreen);
  window.addEventListener("resize", placeGauge);
  document.fonts?.ready.then(fitSkyToScreen);
  fitSkyToScreen();
}

// The game data could not be loaded: I show the page with a plain message instead of a blank screen.
function showLoadingError(error) {
  document.body.classList.remove("intro-on");
  byId("intro").hidden = true;
  const message = document.createElement("p");
  message.className = "note";
  message.setAttribute("role", "alert");
  message.textContent = "The game could not load its data. Please check your connection and reload the page.";
  byId("screen-home").appendChild(message);
  console.error(error);
}

// * Everything starts here.
startGame().catch(showLoadingError);
