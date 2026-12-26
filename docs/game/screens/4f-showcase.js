// ==================================================================================================
// # FILE: screens/4f-showcase.js  ·  PART 4f · SCREENS: the remarkable galaxies and the home page
// #   Three remarkable galaxies to watch without a bet: their cards on the home page, their list, their
// #   intro screen ("meet"), and their film played straight through. Also the marks on the home map,
// #   "Watch it again" for a galaxy already met, and the ?preview=sharp list.
// #   Read it after: 4e-verdict.js.   Then: 4g-fullscreen.js.
// ==================================================================================================

import { percent } from "../charts.js";
import { boxKeyOf, byId, findChosenBox, foundGalaxies, gameData, MEDIA_BASE, mediaFile, playedBoxes, REDUCED_MOTION, SHOWCASE_INTRO, sky, state } from "../game.js";
import { showScreen } from "./4a-screens.js";
import { buildChartTabs, filmVideo, playClip, setPhase, setScaleBar, zoomFilm } from "./4c-film.js";
import { endSuspense } from "./4d-suspense.js";


// ==================================================================================================
// # 4f · THE REMARKABLE GALAXIES: the list and the marks in the sky
// ==================================================================================================

// The remarkable galaxies that can be watched: marked ready in game.json, and with their data there.
export function showcaseItems() {
  const items = [];
  for (const item of gameData.showcase || []) {
    if (item.ready === true && gameData.galaxies[String(item.id)]) items.push(item);
  }
  return items;
}

// A galaxy's point in the sky (its place on the map, or its mass and gas for an older game.json).
function skyPointOf(galaxy) {
  return { x: galaxy.map_x ?? galaxy.log_mass, y: galaxy.map_y ?? galaxy.log_gas_fraction };
}

// The marks of some remarkable galaxies in the sky: their point, with their name.
function marksFor(items) {
  const marks = [];
  for (const item of items) marks.push({ ...skyPointOf(gameData.galaxies[String(item.id)]), label: item.title });
  return marks;
}

// The list of remarkable galaxies. Runs on "Curious? Meet three remarkable galaxies" and when coming back to it.
export function openShowcaseList() {
  filmVideo().pause();
  endSuspense();
  state.mode = "showcase";
  const items = showcaseItems();
  const list = byId("showcase-list");
  list.innerHTML = "";
  for (let index = 0; index < items.length; index++) list.appendChild(showcaseListEntry(items, items[index], index));
  sky.setPlayer(null);
  sky.set({ kind: "plain", dim: true });           // a quieter sky, so the three stand out
  sky.setMarks(marksFor(items));
  showScreen("showcase");
}

// One remarkable galaxy in the list: its name and story; under the mouse (or the keyboard) its point in the sky lights.
function showcaseListEntry(items, item, index) {
  const entry = document.createElement("li");
  const button = document.createElement("button");
  button.innerHTML = '<span class="title"></span><span class="story"></span>';
  button.querySelector(".title").textContent = item.title;
  button.querySelector(".story").textContent = item.story;
  button.onclick = () => openMeetScreen(index, "list");
  const lightItsPoint = () => sky.setMarks(marksFor(items), index);
  const putItsPointOut = () => sky.setMarks(marksFor(items));
  button.onmouseenter = lightItsPoint;
  button.onfocus = lightItsPoint;
  button.onmouseleave = putItsPointOut;
  button.onblur = putItsPointOut;
  entry.appendChild(button);
  return entry;
}


// ==================================================================================================
// # 4f · THE HOME PAGE: its cards and its map
// ==================================================================================================

// Whether the player has a mouse (or a trackpad): then hovering a card lights its galaxy on the map.
export const FINE_POINTER = window.matchMedia("(hover: hover) and (pointer: fine)");

// A remarkable galaxy's card and its point on the home page's map, lit together (on = true) or put out.
// `index` is its place among the ready galaxies.
export function lightCard(index, on) {
  if (document.body.dataset.screen !== "home" || !sky) return;
  const cards = byId("home-cards-list").querySelectorAll("button.card");
  const card = cards[index];
  for (let j = 0; j < cards.length; j++) cards[j].classList.toggle("lit", on && j === index);
  const allMarks = homeMapMarks();
  const markIndex = allMarks.length - showcaseItems().length + index;   // the three come last
  const rect = card && card.getBoundingClientRect();
  let litMark = -1;
  if (on) litMark = markIndex;
  // with the card's top middle, so the sky can draw a line from the card to the point
  let lineFrom = null;
  if (on && rect) lineFrom = { x: rect.left + rect.width / 2, y: rect.top };
  sky.setMarks(allMarks, litMark, lineFrom);
}

// The marks of the home page's map: the galaxies you have met (blue if they kept making stars, red if they switched
// off), then the remarkable galaxies with their names. I also write how many galaxies you have discovered.
// Runs on every visit to the home page.
export function homeMapMarks() {
  const remarkableIds = new Set();
  for (const item of showcaseItems()) remarkableIds.add(String(item.id));
  const metMarks = [];
  for (const galaxyId of foundGalaxies) {
    if (!gameData.galaxies[galaxyId] || remarkableIds.has(galaxyId)) continue;
    const galaxy = gameData.galaxies[galaxyId];
    let kind = "on";
    if (galaxy.quenched === 1) kind = "off";
    metMarks.push({ ...skyPointOf(galaxy), label: `Galaxy ${galaxyId}`, kind });
  }
  // the galaxies that can be met in a game (every galaxy of every box)
  const playableIds = new Set();
  for (const box of gameData.boxes) {
    for (const galaxyId of box.galaxies || []) playableIds.add(String(galaxyId));
  }
  let metCount = 0;
  for (const galaxyId of foundGalaxies) {
    if (playableIds.has(galaxyId)) metCount += 1;
  }
  byId("found-count").innerHTML = `<b>${metCount}</b> / ${playableIds.size} galaxies discovered`;
  return [...metMarks, ...marksFor(showcaseItems())];
}

// The remarkable galaxies as small cards on the home page: the ready ones open their intro screen, the others say
// "coming soon". Runs once at startup.
export function buildHomeCards() {
  const allItems = gameData.showcase || [];
  const readyItems = showcaseItems();
  if (!allItems.length) return;
  const list = byId("home-cards-list");
  list.innerHTML = "";
  // the ones you can watch come first (on a phone the row scrolls sideways)
  const ordered = [];
  for (const item of allItems) {
    if (readyItems.includes(item)) ordered.push(item);
  }
  for (const item of allItems) {
    if (!readyItems.includes(item)) ordered.push(item);
  }
  for (const item of ordered) list.appendChild(homeCard(item, readyItems.indexOf(item)));
  byId("home-cards").hidden = false;
}

// One home card: a button for a galaxy you can watch (index: its place among the ready ones), else "coming soon"
// (index = -1).
function homeCard(item, index) {
  const entry = document.createElement("li");
  const galaxy = gameData.galaxies[String(item.id)];
  const canWatch = index >= 0;
  const card = document.createElement(canWatch ? "button" : "div");
  card.className = canWatch ? "card" : "card soon";
  card.innerHTML = '<span class="thumb"></span><span><span class="name"></span><span class="cap"></span></span>';
  card.querySelector(".name").textContent = item.title;
  // "no bet needed" is already said above the cards; only the ones not ready yet say something
  let caption = "coming soon";
  if (canWatch) caption = item.caption || "";
  card.querySelector(".cap").textContent = caption;
  card.querySelector(".cap").hidden = !caption;
  if (canWatch) {
    card.onclick = () => morphCardAndIntro(() => openMeetScreen(index, "home"), card);
    // on a computer, the card under the mouse (or the keyboard) lights its galaxy on the map, with a line to it
    card.addEventListener("mouseenter", () => {
      if (FINE_POINTER.matches) lightCard(index, true);
    });
    card.addEventListener("mouseleave", () => lightCard(index, false));
    card.addEventListener("focus", () => {
      if (card.matches(":focus-visible")) lightCard(index, true);
    });
    card.addEventListener("blur", () => lightCard(index, false));
    // the same still as its intro screen (meet.jpg), so the card opens into the very picture it shows
    let pictureItem = item;
    if (item.meet) pictureItem = { ...item, thumb: item.meet };
    card.querySelector(".thumb").appendChild(galaxyThumbnail(pictureItem, galaxy));
  } else {
    card.setAttribute("aria-disabled", "true");
  }
  entry.appendChild(card);
  return entry;
}


// ==================================================================================================
// # 4f · THE INTRO SCREEN OF A REMARKABLE GALAXY ("meet")
// ==================================================================================================

// A remarkable galaxy before its film: its picture, large, its name, why it is remarkable, and "Watch its life".
// Its point in the sky carries its name. `openedFrom` is "home" (a card) or "list".
function openMeetScreen(index, openedFrom = "home") {
  const item = showcaseItems()[index];
  if (!item) return;
  const galaxy = gameData.galaxies[String(item.id)];
  filmVideo().pause();
  endSuspense();
  state.mode = "showcase";
  state.showcaseIndex = index;
  state.galaxy = galaxy;
  state.meetFrom = openedFrom;
  showMeetPicture(item, galaxy);
  byId("meet-title").textContent = item.title;
  byId("meet-intro").textContent = SHOWCASE_INTRO[item.id] || item.story;
  sky.setPlayer(null);
  sky.set({ kind: "plain" });
  sky.setMarks(marksFor([item]), 0);
  showScreen("meet");
  byId("meet-go").focus({ preventScroll: true });
}

// The intro screen's picture: a large clean still if there is one (meet.jpg), else the card's picture.
function showMeetPicture(item, galaxy) {
  const pictureBox = byId("meet-figure");
  let image = pictureBox.querySelector("img");
  if (!image) image = pictureBox.appendChild(new Image());
  const still = mediaFile(galaxy, item.meet || "meet.jpg");
  const cardPicture = galaxyThumbnail(item, galaxy);
  // if the large still is missing, I fall back once to the card's picture
  image.onerror = () => {
    image.onerror = null;
    if (cardPicture.src) image.src = cardPicture.src;
  };
  image.src = still;
  image.alt = `${item.title}, rendered from the simulation`;
}

// Back from an intro screen to where it was opened, with the keyboard focus on the card or list entry that opened it.
export function leaveMeetScreen() {
  const index = state.showcaseIndex;
  if (state.meetFrom === "list") {
    openShowcaseList();
    byId("showcase-list").querySelectorAll("button")[index]?.focus({ preventScroll: true });
    return;
  }
  const card = byId("home-cards-list").querySelectorAll("button.card")[index];   // the ready cards come first
  morphCardAndIntro(() => {
    state.mode = "game";
    sky.setMarks([]);
    sky.set({ kind: "plain" });
    showScreen("home");
    card?.focus({ preventScroll: true });
  }, card);
}

// A card opening into its intro screen, or closing back into it: its picture and its name travel between the card
// and the intro (where the title of the home page stands), while the rest crossfades (a "view transition").
// Where the browser has none, or with reduced motion, the screens simply change.
function morphCardAndIntro(update, card) {
  if (!document.startViewTransition || REDUCED_MOTION || !card) {
    update();
    return;
  }
  const picture = card.querySelector(".thumb");
  const name = card.querySelector(".name");
  // I tag the card's picture and name, so the browser knows which parts travel
  const tagTravellers = (on) => {
    picture.style.viewTransitionName = on ? "galaxy-pic" : "";
    name.style.viewTransitionName = on ? "galaxy-name" : "";
  };
  document.body.classList.add("morphing");
  const leavingHome = document.body.dataset.screen === "home";
  if (leavingHome) tagTravellers(true);            // leaving the home page: the card is the old picture and name
  const transition = document.startViewTransition(() => {
    if (leavingHome) tagTravellers(false);
    update();
    if (!leavingHome) tagTravellers(true);         // back on the home page: the card is the new picture and name
    byId(`screen-${document.body.dataset.screen}`)?.setAttribute("data-morphed", "");   // no second entrance on top
  });
  // ? a second click during the morph starts a new one and skips this one: its promises then reject, quietly
  transition.ready.catch(() => {});
  transition.updateCallbackDone.catch(() => {});
  transition.finished.catch(() => {}).finally(() => {
    tagTravellers(false);
    document.body.classList.remove("morphing");
  });
}


// ==================================================================================================
// # 4f · A FILM WITHOUT A BET: remarkable galaxies, galaxies met again, previews
// ==================================================================================================

// Watch a galaxy already met, with no bet and no change to the score. Runs on "Watch it again".
export function watchAgain() {
  const box = findChosenBox();
  const galaxy = box && gameData.galaxies[String(playedBoxes.get(boxKeyOf(box)))];
  if (!galaxy) return;                             // nothing met in this box (the button is hidden then)
  state.mode = "replay";
  state.box = box;
  state.galaxy = galaxy;
  startFilmWithoutBet("Watching it again", "No bet this time: your score stays as it is.");
}

// A remarkable galaxy's film. Runs on "Watch its life" of its intro screen.
export function startShowcaseFilm(index) {
  const item = showcaseItems()[index];
  if (!item) return;                               // no galaxy picked yet (its intro not open): nothing to play
  state.mode = "showcase";
  state.showcaseIndex = index;
  state.galaxy = gameData.galaxies[String(item.id)];
  startFilmWithoutBet(item.title, item.story);
}

// The words of the way out of a film without a bet.
function wayOutWords() {
  if (state.mode === "replay") return "Pick another galaxy";
  if (state.mode === "preview") return "Back";
  if (showcaseItems().length > 1) return "Back to the list";
  return "Back";
}

// Past then future, no bet. The title and story are shown beside the film.
function startFilmWithoutBet(title, story) {
  state.box = null;
  state.guess = null;
  state.verdict = false;
  sky.setMarks([]);
  sky.setPlayer(skyPointOf(state.galaxy));
  byId("show-title").textContent = title;
  byId("show-story").textContent = story;
  const words = wayOutWords();
  byId("show-back").textContent = words;
  byId("show-leave").textContent = words;
  buildChartTabs();
  endSuspense();
  byId("thinking").hidden = true;
  setScaleBar();
  setPhase("show");
  showScreen("film");
  zoomFilm("zoom-in");
  playClip("past");
}

// The end panel of a film without a bet: what happened, and the model's chance. Runs at the end of the future.
export function showShowcaseEnd() {
  const galaxy = state.galaxy;
  const truth = byId("show-truth");
  if (galaxy.quenched === 1) {
    truth.textContent = "It switched off.";
    truth.className = "show-truth off";
  } else {
    truth.textContent = "It kept making stars.";
    truth.className = "show-truth on";
  }
  byId("show-model").textContent = `The model gave it a ${percent(galaxy.model_probability)} chance of switching off.`;
  setPhase("show-end");
}

// ?preview=sharp: the preview galaxies listed on the home page, each opening its film without a bet.
export function buildPreviewList() {
  const ids = [];
  for (const galaxyId of gameData.preview_ids || []) {
    if (gameData.galaxies[String(galaxyId)]) ids.push(galaxyId);
  }
  if (!ids.length) return;
  const previewBox = document.createElement("div");
  previewBox.className = "preview-list";
  previewBox.innerHTML = '<p class="home-cards-say">Sharp-style preview: watch these galaxies without a bet.</p><ol class="cards"></ol>';
  for (const galaxyId of ids) previewBox.querySelector("ol").appendChild(previewCard(galaxyId));
  byId("screen-home").appendChild(previewBox);
  document.body.classList.add("is-preview");
}

// The box a galaxy plays in (as its keeper or its quencher), or undefined.
function boxOfGalaxy(galaxyId) {
  for (const box of gameData.boxes) {
    if (box.keeper === galaxyId || box.quencher === galaxyId) return box;
  }
  return undefined;
}

// One preview galaxy: a card with its answers (size, gas, black hole, place) that opens its film.
function previewCard(galaxyId) {
  const galaxy = gameData.galaxies[String(galaxyId)];
  const entry = document.createElement("li");
  const card = document.createElement("button");
  card.className = "card";
  card.innerHTML = '<span class="thumb"></span><span><span class="name"></span><span class="cap"></span></span>';
  const box = boxOfGalaxy(galaxyId);
  if (box) {
    card.querySelector(".name").textContent = `${box.size}, ${box.gas}`;
    card.querySelector(".cap").textContent = `${box.wind}, ${box.place === "alone" ? "alone" : "satellite"}`;
  } else {
    card.querySelector(".name").textContent = `galaxy ${galaxyId}`;
    card.querySelector(".cap").textContent = galaxy.style || "";
  }
  card.querySelector(".thumb").appendChild(galaxyThumbnail({ id: galaxyId }, galaxy));
  card.onclick = () => {
    state.mode = "preview";
    state.galaxy = galaxy;
    let story = "";
    if (box) story = `A ${box.size} galaxy with ${box.gas}, black hole ${box.wind}, ${box.place}.`;
    startFilmWithoutBet("Sharp-style preview", story);
  };
  entry.appendChild(card);
  return entry;
}


// ==================================================================================================
// # 4f · SMALL PICTURES OF A GALAXY
// ==================================================================================================

// A still of the galaxy: its thumbnail if there is one, else the bet moment of its clean film, else the centre of
// its poster (cropped to hide the printed labels). `size` is the side of the square, in pixels.
export function galaxyThumbnail(item, galaxy, size = 120) {
  if (item.thumb) return thumbnailImage(item, galaxy);
  if (galaxy.films && galaxy.films.includes("past_clean")) return stillFromFilm(galaxy, size);
  const image = new Image();
  image.alt = "";
  image.className = "crop";
  image.loading = "lazy";
  image.src = mediaFile(galaxy, (galaxy.posters && galaxy.posters[1]) || "poster_0274.jpg");
  return image;
}

// The galaxy's thumbnail picture. A galaxy with its own media folder (?films=motion, ?preview=sharp) shows its own
// still, or the usual one if its own is missing.
function thumbnailImage(item, galaxy) {
  const image = new Image();
  image.alt = "";
  image.loading = "lazy";
  const usualAddress = `${MEDIA_BASE}${item.id}/${item.thumb}`;
  if (galaxy?.media_dir) {
    image.addEventListener("error", () => {
      if (image.src !== new URL(usualAddress, location.href).href) image.src = usualAddress;
    }, { once: true });
    image.src = mediaFile(galaxy, item.thumb);
  } else {
    image.src = usualAddress;
  }
  return image;
}

// The last frame of the past film (the bet moment), copied into a small square.
// ! The film is let go at once: the card never keeps the film's download open (the browser would make the same film
// ! wait when the player then plays it).
function stillFromFilm(galaxy, size) {
  const canvas = document.createElement("canvas");
  const video = document.createElement("video");
  canvas.height = size;
  canvas.width = size;
  canvas.setAttribute("aria-hidden", "true");
  Object.assign(video, { muted: true, playsInline: true, preload: "metadata" });
  const letGoOfFilm = () => {
    video.onerror = null;
    video.onseeked = null;
    video.removeAttribute("src");
    video.load();
  };
  // once its length is known, I jump to its last frame, then copy the middle square
  video.onloadedmetadata = () => {
    video.currentTime = Math.max(0, video.duration - 0.05);
  };
  video.onseeked = () => {
    const side = Math.min(video.videoWidth, video.videoHeight);
    canvas.getContext("2d").drawImage(video, (video.videoWidth - side) / 2, (video.videoHeight - side) / 2, side, side, 0, 0, canvas.width, canvas.height);
    letGoOfFilm();
  };
  video.onerror = letGoOfFilm;
  video.src = mediaFile(galaxy, "past_clean.mp4");
  return canvas;
}
