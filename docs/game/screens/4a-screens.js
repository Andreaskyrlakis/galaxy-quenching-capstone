// ==================================================================================================
// # FILE: screens/4a-screens.js  ·  PART 4a · SCREENS: changing screens
// #   The game is one page with seven screens; only one shows at a time. showScreen(name) changes the
// #   screen: it writes <body data-screen="name"> and game.css shows the matching <section>.
// #   The screen you leave slides out as a copy, and on a phone the sky takes the room above the text.
// #   Read it after: game.js.   Used by: every other screen file.
// ==================================================================================================

import { byId, gameData, REDUCED_MOTION, SCREEN_ORDER, sky, state } from "../game.js";
import { dropPreloadedFilms, filmPreload } from "./4c-film.js";
import { homeMapMarks } from "./4f-showcase.js";


// ==================================================================================================
// # 4a · CHANGING SCREENS
// ==================================================================================================

// I show one screen and hide the others. Runs every time the player moves on (Start, Watch its past, the verdict...).
export function showScreen(screen) {
  // a screen without the film needs no film loading in the background
  if (screen !== "film") {
    clearInterval(filmPreload.timer);
    dropPreloadedFilms();
  }
  const previousScreen = document.body.dataset.screen;
  if (previousScreen && previousScreen !== screen) {
    const direction = directionBetween(previousScreen, screen);
    document.body.dataset.dir = direction;
    slideOldScreenOut(previousScreen, direction);
    document.body.classList.remove("intro-done");    // the slower first entrance after the opening is over
  }
  // * For the music (sound.js): the kind of play (a game, a remarkable galaxy = "showcase", ...) and, for a
  // * remarkable galaxy, its id. sound.js watches these three attributes of <body>.
  document.body.dataset.mode = state.mode;
  if (state.mode === "showcase" && state.galaxy) document.body.dataset.galaxy = String(state.galaxy.id);
  else document.body.dataset.galaxy = "";
  document.body.dataset.screen = screen;
  // the home page's map: the galaxies you have met, and the three remarkable ones
  if (screen === "home" && gameData && sky) sky.setMarks(homeMapMarks());
  window.scrollTo(0, 0);
  fitSkyToScreen();
}

// "forward" when the new screen comes later in the game, "back" when it comes earlier (the slide goes the other way).
function directionBetween(previousScreen, nextScreen) {
  const nextRank = SCREEN_ORDER[nextScreen] ?? 0;
  const previousRank = SCREEN_ORDER[previousScreen] ?? 0;
  if (nextRank < previousRank) return "back";
  return "forward";
}

// The screen you leave slides out and fades, as a copy laid over the page. Runs inside showScreen().
// * The real screen is already hidden, so nothing waits for the animation. The film and the 3D view hold a film
// * or a 3D scene, so they leave without a copy.
function slideOldScreenOut(previousScreen, direction) {
  for (const element of document.querySelectorAll("[data-morphed]")) element.removeAttribute("data-morphed");
  if (REDUCED_MOTION) return;
  if (document.body.classList.contains("intro-on") || document.body.classList.contains("morphing")) return;
  const oldScreen = byId(`screen-${previousScreen}`);
  if (!oldScreen || oldScreen.querySelector("video, canvas")) return;
  const rect = oldScreen.getBoundingClientRect();
  if (!rect.width || !rect.height) return;

  const ghost = oldScreen.cloneNode(true);
  ghost.setAttribute("aria-hidden", "true");
  ghost.inert = true;                               // nobody can click or tab into the copy
  ghost.classList.add("ghost");
  if (direction === "back") ghost.classList.add("back");
  // * I copy its layout as it was: some of it depends on the screen shown, which has already changed.
  const layout = getComputedStyle(oldScreen);
  Object.assign(ghost.style, {
    position: "fixed", left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px`,
    right: "auto", bottom: "auto", margin: "0", display: layout.display, flexDirection: layout.flexDirection,
    justifyContent: layout.justifyContent, alignItems: layout.alignItems, gap: layout.gap,
  });
  oldScreen.after(ghost);                          // after the real one, which every lookup still finds first
  setTimeout(() => ghost.remove(), 220);           // ! the length of the slide in game.css
}


// ==================================================================================================
// # 4a · THE SKY'S HEIGHT ON A PHONE
// ==================================================================================================

// ! The same query as the narrow (phone) layout in game.css: change both together.
export const NARROW_LAYOUT = window.matchMedia("(max-width: 899px) and (max-aspect-ratio: 6/5), (max-height: 479px), (max-width: 1099px) and (max-height: 699px)");

// On a narrow screen the sky fills the room above the text: as tall as the free space allows (at least 200 px,
// at most 62 % of the screen), and the text starts right below it. On a wide screen I undo that.
// Runs after every screen change, when the window changes size, and when the text changes height.
export function fitSkyToScreen() {
  if (!sky) return;
  const rootStyle = document.documentElement.style;
  const textColumn = document.querySelector(`#screen-${document.body.dataset.screen}.rail`);
  if (!NARROW_LAYOUT.matches || !textColumn) {
    rootStyle.removeProperty("--sky-h");
    sky.setField(null);
    return;
  }
  const windowHeight = window.innerHeight;
  const windowWidth = window.innerWidth;
  const roomAboveText = windowHeight - textColumn.offsetHeight;
  const skyHeight = Math.round(Math.min(windowHeight * 0.62, Math.max(200, windowHeight * 0.34, roomAboveText)));
  rootStyle.setProperty("--sky-h", `${skyHeight}px`);
  // * I keep the sky's shape: no wider than 2.4 times its height (a short landscape screen).
  const top = 92;
  const bottom = Math.max(150, skyHeight - 44);
  const halfWidth = Math.min(windowWidth * 0.43, ((bottom - top) * 2.4) / 2);
  sky.setField({ l: windowWidth / 2 - halfWidth, r: windowWidth / 2 + halfWidth, t: top, b: bottom });
}
