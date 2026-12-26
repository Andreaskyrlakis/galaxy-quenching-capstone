// ==================================================================================================
// # FILE: screens/4i-opening.js  ·  PART 4i · SCREENS: the opening
// #   Once per visit, when the page opens: one real galaxy's picture, large, pulls back until it lands
// #   on its own point of light in the sky. Any click or key skips it.
// #   Also the lines of "How this was made" about that picture and about the "motion" films.
// #   Read it after: 4h-view3d.js.   Then: sound.js (part 5).
// ==================================================================================================

import { billionYearsAgoAnyGalaxy, byId, gameData, MEDIA_BASE, mediaFile, OPENING_MS, OPENING_SEEN_KEY, REDUCED_MOTION, sky } from "../game.js";
import { fitSkyToScreen } from "./4a-screens.js";


// ==================================================================================================
// # 4i · "HOW THIS WAS MADE": the motion films and the opening picture
// ==================================================================================================

// The place of a galaxy among the home page's cards (galaxies without a card go last).
function cardOrderOf(galaxyId) {
  const cardIds = [];
  for (const item of gameData.showcase || []) cardIds.push(String(item.id));
  return cardIds.indexOf(galaxyId) + 1 || 1e9;
}

// A galaxy's name: its title if it is a remarkable galaxy, else "galaxy <id>".
function titleOfGalaxy(galaxyId) {
  for (const item of gameData.showcase || []) {
    if (String(item.id) === galaxyId) return item.title || `galaxy ${galaxyId}`;
  }
  return `galaxy ${galaxyId}`;
}

// "How this was made" for the films of the "motion" style (data/game_motion.json): they are not blends, and their gas
// changes colour. Hidden when no galaxy has such a film. Runs once at startup.
export function describeMotionFilms() {
  const ids = [];
  for (const galaxyId of gameData.motion_ids || []) {
    if (gameData.galaxies[String(galaxyId)]?.style === "motion") ids.push(String(galaxyId));
  }
  if (!ids.length) return;
  // in the order of the cards on the home page, then any other
  ids.sort((a, b) => cardOrderOf(a) - cardOrderOf(b));
  const titles = [];
  for (const galaxyId of ids) titles.push(titleOfGalaxy(galaxyId));
  // "A, B and C"
  let names = titles[0];
  if (titles.length > 1) names = `${titles.slice(0, -1).join(", ")} and ${titles.at(-1)}`;
  byId("made-motion").querySelector("span").textContent = `The films of ${names} are made differently. Between two saved `
    + "moments the images are not blended: each gas cell and star goes from one moment to the next by turning steadily "
    + "about the galaxy's centre, while its distance from the centre and its height change evenly; new stars and gas "
    + "cells that merge or split fade in or out in place. So the positions in between are estimates (the label says "
    + "\"estimated paths\"). Their gas is drawn icy blue while the galaxy makes stars and turns amber as it switches "
    + "off, following its real star formation per year: blue above 2 × 10⁻¹¹ (10⁻¹⁰·⁷), amber below the "
    + "switched-off line at 10⁻¹¹, mixed in between.";
  byId("made-motion").hidden = false;
  byId("made-except").textContent = ", except in the new films below,";
}

// The opening's galaxy (the "hero"): game.json "hero" ({id, image} in media/<id>/), or, until it exists, the first
// galaxy with a stars film, shown at the moment of the bet. Returns its picture (url or video), its point in the
// sky (pos) and its caption, or null.
function heroGalaxy() {
  const hero = gameData.hero;
  if (hero && hero.image && Number.isFinite(hero.map_x ?? gameData.galaxies[String(hero.id)]?.map_x)) {
    const galaxy = gameData.galaxies[String(hero.id)];
    // on screen, plain words; the technical caption (bands, dust) stays in "How this was made"
    const then = billionYearsAgoAnyGalaxy(hero.snapshot);
    let when = "";
    if (then !== null) when = `, ${then.toFixed(1)} billion years ago`;
    const caption = `Galaxy ${hero.id} in the light of its own stars${when}.`
      + " Rendered from IllustrisTNG TNG100-1 data.";
    return { url: `${MEDIA_BASE}${hero.id}/${hero.image}`, pos: { x: hero.map_x ?? galaxy.map_x, y: hero.map_y ?? galaxy.map_y }, caption };
  }
  for (const galaxy of Object.values(gameData.galaxies)) {
    if (galaxy.films && galaxy.films.includes("past_stars")) {
      return { video: mediaFile(galaxy, "past_stars.mp4"), pos: { x: galaxy.map_x ?? galaxy.log_mass, y: galaxy.map_y ?? galaxy.log_gas_fraction } };
    }
  }
  return null;
}

// "How this was made": what the opening picture shows, and that its point in the sky is an earlier moment.
// Runs once at startup.
export function describeHeroGalaxy() {
  const hero = gameData.hero;
  if (!hero || !hero.image) return;
  // the picture's moment, and the bet's moment (the moment of every point of the sky)
  const then = billionYearsAgoAnyGalaxy(hero.snapshot);
  const bet = billionYearsAgoAnyGalaxy(78);
  let when = `at snapshot ${hero.snapshot}`;
  if (then !== null) when = `as it looked ${then.toFixed(1)} billion years ago`;
  let point = "";
  if (bet !== null && then !== null && Math.abs(bet - then) > 0.05) {
    point = ` Its point in the sky is where it was ${bet.toFixed(1)} billion years ago, at the moment of the bet, like every point.`;
  }
  byId("made-hero").querySelector("span").textContent = `The first image is galaxy ${hero.id} ${when}.${point} ${hero.caption || ""}`.trim();
  byId("made-hero").hidden = false;
}


// ==================================================================================================
// # 4i · THE OPENING ITSELF
// ==================================================================================================

// I wait for the opening picture (or the placeholder film frame) to be ready, at most 3.5 s. Resolves with the
// element, or null if it cannot load in time.
function loadOpeningPicture(hero) {
  return new Promise((resolve) => {
    const done = (element) => {
      clearTimeout(timer);
      resolve(element);
    };
    const timer = setTimeout(() => resolve(null), 3500);
    if (hero.url) {
      const image = new Image();
      image.alt = "";
      image.onload = () => done(image);
      image.onerror = () => done(null);
      image.src = hero.url;
    } else {
      // no picture yet: the last frame of a stars film
      const video = document.createElement("video");
      Object.assign(video, { muted: true, playsInline: true, preload: "auto" });
      video.onloadedmetadata = () => {
        video.currentTime = Math.max(0, video.duration - 0.05);
      };
      video.onseeked = () => done(video);
      video.onerror = () => done(null);
      video.src = hero.video;
    }
  });
}

// The keyframes of the pull-back: fade in, hold, then a pull-back whose size shrinks evenly on a log scale (so it
// reads as a steady camera move) with a soft landing, then the picture hands over to the dot.
function pullBackKeyframes(start, end, endScale) {
  const keyframe = (x, y, scale, opacity, offset) => ({ transform: `translate(${x}px, ${y}px) scale(${scale})`, opacity, offset });
  const frames = [keyframe(start.x, start.y, 1.06, 0, 0), keyframe(start.x, start.y, 1, 1, 0.18)];
  // ! 28 steps of the pull-back, from 26 % to 90 % of the opening's time
  const steps = 28;
  const first = 0.26;
  const last = 0.9;
  for (let k = 0; k <= steps; k++) {
    // a gentle start and a long, soft landing (ease in-out, weighted towards the end)
    const t = k / steps;
    const eased = (1 - Math.cos(Math.PI * t ** 0.8)) / 2;
    const scale = Math.exp(eased * Math.log(endScale));          // from 1 to endScale, evenly on a log scale
    frames.push(keyframe(start.x + eased * (end.x - start.x), start.y + eased * (end.y - start.y), scale, 1, first + t * (last - first)));
  }
  frames.push(keyframe(end.x, end.y, endScale, 0, 1));
  return frames;
}

// Whether the opening was already seen in this visit (and I note that now it has been).
function openingSeenBefore() {
  let seen = false;
  try {
    seen = sessionStorage.getItem(OPENING_SEEN_KEY) === "1";
    sessionStorage.setItem(OPENING_SEEN_KEY, "1");
  } catch (error) {
    // ? no storage: the opening plays
  }
  return seen;
}

// The picture, large in the middle, pulls back to land on the hero's point, while the sky fades in around it.
// Returns the two animations (to cancel them on a skip).
function startPullBack(pictureBox, hero) {
  const size = Math.min(window.innerWidth, window.innerHeight) * 0.82;
  pictureBox.style.setProperty("--size", `${size}px`);
  const start = { x: window.innerWidth / 2 - size / 2, y: window.innerHeight / 2 - size / 2 };
  const landing = sky.toScreen(hero.pos);
  const endScale = 16 / size;                       // a soft point of light, the size of a glowing galaxy dot
  const end = { x: landing.x - size / 2, y: landing.y - size / 2 };
  return [
    pictureBox.animate(pullBackKeyframes(start, end, endScale), { duration: OPENING_MS, fill: "forwards" }),
    byId("sky").animate([{ opacity: 0 }, { opacity: 0, offset: 0.34 }, { opacity: 1, offset: 0.85 }, { opacity: 1 }], { duration: OPENING_MS, fill: "forwards" }),
  ];
}

// The opening: one real galaxy in starlight shrinks into its own point of light, while the sky appears around it.
// Once per visit; any click, tap or key skips it; with reduced motion the sky just fades in. Runs once at startup.
// ? index.html hides the page before its first paint when the opening will play (the class "intro-on").
export async function playOpening() {
  const seen = openingSeenBefore();
  const hero = heroGalaxy();
  const body = document.body;
  if (seen || REDUCED_MOTION || !hero) {
    body.classList.remove("intro-on");
    return;
  }
  const intro = byId("intro");
  const pictureBox = byId("intro-galaxy");
  let animations = [];
  let ended = false;
  const startWidth = window.innerWidth;

  // a phone turned (or a window resized) during the opening: the landing point has moved, so I skip to the end
  function skipIfTurned() {
    if (window.innerWidth !== startWidth) finishOpening();
  }

  // the end of the opening (or a skip): the page shows, and the hero's point pulses for a moment
  function finishOpening() {
    if (ended) return;
    ended = true;
    for (const animation of animations) animation.cancel();
    intro.hidden = true;
    pictureBox.innerHTML = "";
    byId("intro-caption").hidden = true;
    body.classList.remove("intro-on");
    body.classList.add("intro-done");
    window.removeEventListener("keydown", finishOpening);
    window.removeEventListener("resize", skipIfTurned);
    fitSkyToScreen();
    // the hero's point keeps a short pulse, so the eye knows where it landed (only if you are still on the home page)
    if (body.dataset.screen !== "home") return;
    sky.setPlayer(hero.pos);
    setTimeout(() => {
      if (sky.player === hero.pos) sky.setPlayer(null);
    }, 3200);
  }

  // a click, tap or key skips the opening at any moment, also while the picture is still on its way
  body.classList.add("intro-on");
  intro.hidden = false;
  intro.onclick = finishOpening;
  window.addEventListener("keydown", finishOpening);
  window.addEventListener("resize", skipIfTurned);
  // * The landing point depends on the sky's place, which on a phone depends on the height of the text below it:
  // * I wait for the fonts too (at most 2.5 s), so the galaxy lands where its point really is.
  let fontsLoaded = null;
  if (document.fonts) fontsLoaded = Promise.race([document.fonts.ready, new Promise((resolve) => setTimeout(resolve, 2500))]);
  const [picture] = await Promise.all([loadOpeningPicture(hero), fontsLoaded]);
  if (ended) return;
  if (!picture) {
    finishOpening();
    return;
  }
  fitSkyToScreen();
  pictureBox.appendChild(picture);
  // what the picture is, in small type while it is large (the same words are in "How this was made")
  if (hero.caption) {
    byId("intro-caption").textContent = hero.caption;
    byId("intro-caption").hidden = false;
  }
  animations = startPullBack(pictureBox, hero);
  setTimeout(finishOpening, OPENING_MS * 0.82);     // ! the page arrives as the galaxy lands on its point
}
