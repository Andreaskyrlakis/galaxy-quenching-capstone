// ==================================================================================================
// # FILE: screens/4e-verdict.js  ·  PART 4e · SCREENS: the verdict and the score
// #   What really happened, who was right (the player and the model), how often galaxies like this one
// #   switch off, the score, and the sky coloured by the model's chance.
// #   Read it after: 4d-suspense.js.   Then: 4f-showcase.js.
// ==================================================================================================

import { percent } from "../charts.js";
import { byId, gameData, ICON_RIGHT, ICON_WRONG, REDUCED_MOTION, rememberGalaxyMet, sky, state } from "../game.js";
import { showScreen } from "./4a-screens.js";
import { filmVideo, isCleanFilm, zoomFilm } from "./4c-film.js";
import { galaxyThumbnail } from "./4f-showcase.js";


// ==================================================================================================
// # 4e · THE VERDICT
// ==================================================================================================

// I make a score jump (a short CSS animation). Runs a moment after the verdict, for whoever was right.
function bumpScore(id) {
  const element = byId(id);
  element.classList.remove("bump");
  void element.offsetWidth;                         // ! restarts the animation
  element.classList.add("bump");
}

// The picture on the "See it in 3D" button: the galaxy as its future film left it (the film's last frame),
// else a still of its past film or its poster.
function fillSee3dPicture() {
  const pictureBox = byId("see3d-galaxy");
  const video = filmVideo();
  const size = 420;
  pictureBox.innerHTML = "";
  if (state.clip === "future" && isCleanFilm("future") && video.readyState >= 2 && video.videoWidth) {
    const canvas = document.createElement("canvas");
    // the middle of the frame, so the galaxy fills the circle
    const side = Math.min(video.videoWidth, video.videoHeight) * 0.62;
    canvas.height = size;
    canvas.width = size;
    canvas.getContext("2d").drawImage(video, (video.videoWidth - side) / 2, (video.videoHeight - side) / 2, side, side, 0, 0, size, size);
    pictureBox.appendChild(canvas);
  } else {
    pictureBox.appendChild(galaxyThumbnail({}, state.galaxy, size));
  }
}

// The film closes back into its point, and the verdict screen comes, with the sky coloured by the model's chance.
// Runs after the finale, and at the end of "Watch the future again".
export function backToSky() {
  zoomFilm("zoom-out");
  setTimeout(() => {
    filmVideo().pause();
    fillSee3dPicture();
    showScreen("verdict");
    sky.set({ kind: "chance", rings: byId("map-truth").getAttribute("aria-pressed") === "true" });
  }, REDUCED_MOTION ? 0 : 420);
}

// The truth of a normal round: who was right, the score, the memory of the galaxy met, the words, the sky.
// Runs at the end of the finale (4d-suspense.js).
export function revealTruth() {
  const galaxy = state.galaxy;
  const box = state.box;
  const switchedOff = galaxy.quenched === 1;
  // * The model bets "switches off" when its chance reaches its line (the threshold chosen in the capstone).
  const modelSaidOff = galaxy.model_probability >= gameData.threshold;
  const playerRight = (state.guess === "off") === switchedOff;
  const modelRight = modelSaidOff === switchedOff;
  countScore(playerRight, modelRight);
  rememberGalaxyMet(box, galaxy);
  writeVerdict(galaxy, switchedOff, modelSaidOff, playerRight, modelRight);
  writeBoxShare(box);
  backToSky();
  setTimeout(() => {
    if (playerRight) bumpScore("score-you");
    if (modelRight) bumpScore("score-model");
  }, REDUCED_MOTION ? 0 : 900);
}

// One more round, and a point to whoever was right.
function countScore(playerRight, modelRight) {
  state.rounds += 1;
  if (playerRight) state.playerScore += 1;
  if (modelRight) state.modelScore += 1;
}

// A bet in words, coloured (red for "switches off", blue for "keeps going").
function betInColour(switchesOff) {
  if (switchesOff) return '<span class="what off">it switches off</span>';
  return '<span class="what on">it keeps going</span>';
}

// I write what happened, the score, and the two bets with a tick or a cross.
function writeVerdict(galaxy, switchedOff, modelSaidOff, playerRight, modelRight) {
  for (const element of document.querySelectorAll(".rounds")) element.textContent = state.rounds;
  document.body.dataset.rounds = String(state.rounds);
  byId("score-you").textContent = state.playerScore;
  byId("score-model").textContent = state.modelScore;

  const truth = byId("truth");
  if (switchedOff) {
    truth.textContent = "It switched off.";
    truth.className = "truth off";
  } else {
    truth.textContent = "It kept making stars.";
    truth.className = "truth on";
  }

  const playerLine = byId("r-you");
  const modelLine = byId("r-model");
  playerLine.className = playerRight ? "right" : "wrong";
  playerLine.innerHTML = `${playerRight ? ICON_RIGHT : ICON_WRONG}<span>You bet ${betInColour(state.guess === "off")}</span>`;
  modelLine.className = modelRight ? "right" : "wrong";
  modelLine.innerHTML = `${modelRight ? ICON_RIGHT : ICON_WRONG}<span>The model gave it <b>${percent(galaxy.model_probability)}</b>, so it bet ${betInColour(modelSaidOff)}</span>`;
}

// How often galaxies like this one really switched off (or that there are too few to say).
function writeBoxShare(box) {
  // * a share of 1 or 2 galaxies would only ever read 0 % or 100 %
  if (box.n < 5) {
    let galaxiesHave = "galaxies of our sample have";
    if (box.n === 1) galaxiesHave = "galaxy of our sample has";
    byId("r-box").textContent = `Only ${box.n} ${galaxiesHave} the same size, gas, black hole and neighbourhood: `
      + "far too few to say how often such galaxies switch off.";
    return;
  }
  let text = `Of the ${box.n.toLocaleString("en")} galaxies like this one, ${box.n_quenched.toLocaleString("en")} switched off `
    + `within a billion years (${percent(box.quenched_share)}).`;
  if (box.n < 20) text += " A small group, so this share is uncertain.";
  byId("r-box").textContent = text;
}
