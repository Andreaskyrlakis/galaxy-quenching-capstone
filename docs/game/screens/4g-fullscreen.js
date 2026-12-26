// ==================================================================================================
// # FILE: screens/4g-fullscreen.js  ·  PART 4g · SCREENS: full screen
// #   Full screen for the film, the 3D view or the whole game. Where the browser cannot do it for an
// #   element (iPhones allow it only for videos), I make the element a fixed layer over the page instead
// #   (a "pseudo full screen").
// #   Read it after: 4f-showcase.js.   Then: 4h-view3d.js.
// ==================================================================================================

import { byId } from "../game.js";
import { viewer } from "./4h-view3d.js";

// ? Safari still uses the older "webkit" names for full screen, so I always try both names.


// ==================================================================================================
// # 4g · FULL SCREEN FOR THE FILM OR THE 3D VIEW
// ==================================================================================================

// The element shown full screen now (or null).
function elementInFullScreen() {
  return document.fullscreenElement || document.webkitFullscreenElement;
}

// I leave the browser's full screen.
function exitFullScreen() {
  const exit = document.exitFullscreen || document.webkitExitFullscreen;
  exit.call(document);
}

// Full screen on or off for the film box or the 3D view. Runs on their full-screen buttons (and a double click on 3D).
export function toggleFullScreen(element) {
  if (elementInFullScreen() === element) {
    exitFullScreen();
    return;
  }
  if (element.classList.contains("pseudo-full")) {
    setPseudoFullScreen(element, false);
    return;
  }
  const request = element.requestFullscreen || element.webkitRequestFullscreen;
  const allowed = document.fullscreenEnabled || document.webkitFullscreenEnabled;
  if (request && allowed) {
    const asked = request.call(element);
    // the browser said no: the fixed layer instead
    if (asked && asked.catch) asked.catch(() => setPseudoFullScreen(element, true));
  } else {
    setPseudoFullScreen(element, true);
  }
}

// The fixed layer over the page, on or off (the page behind it cannot scroll meanwhile).
export function setPseudoFullScreen(element, on) {
  element.classList.toggle("pseudo-full", on);
  document.body.classList.toggle("locked", on);
  fullScreenChanged();
}


// ==================================================================================================
// # 4g · THE WHOLE GAME FULL SCREEN (the top bar's button)
// #   The film's and the 3D view's own full screen can open over it; leaving them comes back to the
// #   game full screen.
// ==================================================================================================

// Whether the whole game is full screen.
const pageFullScreen = { on: false };

// Whether this browser can show the whole page full screen (the button is hidden if not). Runs once at startup.
export function pageFullScreenAvailable() {
  const page = document.documentElement;
  const canRequest = page.requestFullscreen || page.webkitRequestFullscreen;
  const allowed = document.fullscreenEnabled || document.webkitFullscreenEnabled;
  return Boolean(canRequest && allowed);
}

// The whole game full screen, on or off. Runs on the top bar's full-screen button.
export function togglePageFullScreen() {
  if (elementInFullScreen()) {
    exitFullScreen();
    return;
  }
  const page = document.documentElement;
  const request = page.requestFullscreen || page.webkitRequestFullscreen;
  const asked = request.call(page);
  if (asked && asked.catch) asked.catch(() => {});
}

// Something went in or out of full screen: I update the buttons' words, the 3D view, and the game full screen.
// Runs on the browser's "fullscreenchange" event and after every pseudo full screen change.
export function fullScreenChanged() {
  const fullElement = elementInFullScreen();
  updateFullScreenButton(fullElement, byId("film-box"), byId("fullscreen"), "the film");
  updateFullScreenButton(fullElement, byId("viewer"), byId("viewer-fs"), "the 3D view");
  const viewer3dIsFull = byId("viewer").classList.contains("is-full");
  // the 3D view in full screen asks for the dense clouds (see 4h-view3d.js)
  if (viewer && viewer.full !== viewer3dIsFull) viewer.setFull(viewer3dIsFull);
  // the game full screen: on with the page, off when nothing is full screen (a film over it keeps it on)
  if (fullElement === document.documentElement) pageFullScreen.on = true;
  else if (!fullElement) pageFullScreen.on = false;
  document.body.classList.toggle("page-full", pageFullScreen.on);
  if (pageFullScreen.on) {
    byId("page-fs").setAttribute("aria-label", "Leave full screen");
    byId("page-fs").title = "Leave full screen";
  } else {
    byId("page-fs").setAttribute("aria-label", "Show the game full screen");
    byId("page-fs").title = "Full screen";
  }
}

// One element (the film box or the 3D view) and its button: marked full or not, and the button's words.
function updateFullScreenButton(fullElement, element, button, what) {
  const isFull = fullElement === element || element.classList.contains("pseudo-full");
  element.classList.toggle("is-full", isFull);
  button.setAttribute("aria-label", isFull ? "Leave full screen" : `Show ${what} full screen`);
}
