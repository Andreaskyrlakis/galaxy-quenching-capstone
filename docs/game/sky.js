// ==================================================================================================
// # FILE: sky.js  ·  PART 3 · DRAWING
// #   The sky of the game: the 12,710 training galaxies of data/map.json, each drawn as a point of light
// #   at its real place (stellar mass to the right, gas per star upwards). Every point is a real galaxy.
// #   Three looks: a plain sky, a sky narrowed to the galaxies that fit the player's answers, and a sky
// #   coloured by the model's chance (with rings on the galaxies that really switched off).
// #   Read it after: game.js (which loads map.json and builds the Sky).   It is used by: game.js, screens/*.js
// ==================================================================================================
//
// What the sky looks like: each point glows softly (a halo whose light adds up where galaxies crowd), bigger
// galaxies a little brighter; the points twinkle slowly in three groups out of step, and the whole sky drifts
// a few pixels. This file only draws; the data itself is loaded by game.js.
//
// Map of this file
//   0 · SETTINGS        the sky's data window, its colours, the fade and twinkle timings
//   3 · DRAWING         the sky of points
//     3a · halos and colours             makeHalo (cached pictures), chanceColour, fixedRandom
//     3b · data values to screen pixels  screenXOf, screenYOf, nearlySameRectangle
//     3c · the Sky: reading the data     constructor (map.json columns in, the draw loop started)
//     3d · where things go on screen     field, setField, place, resize
//     3e · what the page asks for        set, setPlayer, setMarks, markAt, toScreen, playerScreen
//     3f · painting a look               paint and its helpers (every galaxy into off-screen layers)
//     3g · where the names go            placeNames and its helpers
//     3h · the draw loop                 frame and its helpers (twinkle, drift, fade, marks, the player's galaxy)


// ==================================================================================================
// # 0 · SETTINGS
// #   The window of the data the sky shows, the colours of the points, and the timings of the fade
// #   between looks and of the twinkle.
// ==================================================================================================

// ! The data window: x = log10 stellar mass (left to right), y = log10 gas per star (bottom to top).
// ! Changing it moves every point on the screen.
const DOMAIN = { x0: 8.9, x1: 12.25, y0: -1.6, y1: 1.7 };

// Colours as [red, green, blue].
const STAR = [238, 241, 255];   // the white-blue of an ordinary point
const BLUE = [91, 143, 214];    // a galaxy the model thinks will keep forming stars
const RED = [224, 69, 90];      // a galaxy the model thinks will switch off
const GREY = [70, 76, 104];     // a chance close to zero

const FADE_MS = 900;            // how long one look takes to fade into the next
const GROUPS = 3;               // twinkle groups (one off-screen layer each)
// ! Period (ms) and phase of each twinkle group, tuned by eye so the three groups never pulse together.
const TWINKLE = [[5200, 0.0], [6900, 2.1], [8300, 4.2]];
const MAX_LAYER_PIXELS = 4e6;   // keep the off-screen layers light on big screens


// ==================================================================================================
// # 3 · DRAWING: the sky of points
// #   Every galaxy of the training set becomes a soft point of light. I paint each look once into
// #   off-screen layers, then on every frame I only copy those layers to the screen with a gentle
// #   twinkle, so the sky stays smooth.
// ==================================================================================================

// ---- 3a · halos and colours ----------------------------------------------------------------------

const haloCache = new Map();    // the halos already drawn, by colour

// I give back a soft round halo of one colour, drawn once on a small canvas and reused.
// Runs for every galaxy that has a halo, each time a look is painted.
function makeHalo(colour) {
  // * I round each colour channel down to steps of 8 (>> 3), so close colours share one halo
  const key = colour.map((channel) => channel >> 3).join(",");
  if (haloCache.has(key)) {
    return haloCache.get(key);
  }
  const haloCanvas = document.createElement("canvas");
  haloCanvas.height = 64;
  haloCanvas.width = 64;
  const haloContext = haloCanvas.getContext("2d");
  // a radial gradient: full colour in the centre, fading out to nothing at the edge
  const gradient = haloContext.createRadialGradient(32, 32, 0, 32, 32, 32);
  const rgb = `${colour[0]},${colour[1]},${colour[2]}`;
  gradient.addColorStop(0, `rgba(${rgb},1)`);
  gradient.addColorStop(0.25, `rgba(${rgb},0.35)`);
  gradient.addColorStop(0.6, `rgba(${rgb},0.08)`);
  gradient.addColorStop(1, `rgba(${rgb},0)`);
  haloContext.fillStyle = gradient;
  haloContext.fillRect(0, 0, 64, 64);
  haloCache.set(key, haloCanvas);
  return haloCanvas;
}

// I turn the model's chance into a colour: grey, then steel blue, then crimson (square-root scale up to 60 %).
// Runs for every galaxy when the sky shows the model's look.
export function chanceColour(chance) {
  // * I square-root the chance so small chances still show colour
  const scale = Math.min(1, Math.sqrt(chance / 0.6));
  // the first 15 % of the scale goes grey -> blue, the rest blue -> red
  let fromColour;
  let toColour;
  let share;
  if (scale < 0.15) {
    fromColour = GREY;
    toColour = BLUE;
    share = scale / 0.15;
  } else {
    fromColour = BLUE;
    toColour = RED;
    share = (scale - 0.15) / 0.85;
  }
  return fromColour.map((channel, i) => Math.round(channel + share * (toColour[i] - channel)));
}

// I give a fixed pseudo-random number between 0 and 1 for a galaxy id, so each point keeps its own
// brightness and twinkle group every time. Runs once per galaxy when the Sky is built.
function fixedRandom(id, salt) {
  // ? a classic shader trick: the sine of a big number, keeping only the part after the decimal point
  const bigNumber = Math.sin(id * 12.9898 + salt * 78.233) * 43758.5453;
  return bigNumber - Math.floor(bigNumber);
}

// ---- 3b · data values to screen pixels -----------------------------------------------------------

// I turn a stellar mass (log10) into a screen x inside the sky's rectangle. Runs whenever a point is placed.
function screenXOf(massValue, rectangle) {
  return rectangle.l + ((massValue - DOMAIN.x0) / (DOMAIN.x1 - DOMAIN.x0)) * (rectangle.r - rectangle.l);
}

// I turn a gas per star (log10) into a screen y. The y is flipped because the screen's y grows downwards.
function screenYOf(gasValue, rectangle) {
  return rectangle.b - ((gasValue - DOMAIN.y0) / (DOMAIN.y1 - DOMAIN.y0)) * (rectangle.b - rectangle.t);
}

// I say whether two sky rectangles are the same for my purpose: every side moved by less than 6 px
// (two "no rectangle" also count as the same). Runs when the page gives the sky a new rectangle.
function nearlySameRectangle(oldRectangle, newRectangle) {
  if (!oldRectangle && !newRectangle) {
    return true;
  }
  if (!oldRectangle || !newRectangle) {
    return false;
  }
  for (const side of ["l", "r", "t", "b"]) {
    if (Math.abs(oldRectangle[side] - newRectangle[side]) >= 6) {
      return false;
    }
  }
  return true;
}


export class Sky {
  // ---- 3c · the Sky: reading the data in ---------------------------------------------------------

  // I read map.json (in its {fields, points} form) into one array per field and start the draw loop.
  // Runs once, when game.js builds the sky.
  constructor(canvas, data) {
    this.canvas = canvas;

    // map.json stores a list of field names and one row per galaxy: I find each field's column number
    const columnOf = {};
    data.fields.forEach((name, column) => {
      columnOf[name] = column;
    });
    // one whole column as an array (null when the file does not have that field)
    const readColumn = (name) => {
      if (columnOf[name] === undefined) {
        return null;
      }
      return data.points.map((row) => row[columnOf[name]]);
    };
    this.x = readColumn("x");
    this.y = readColumn("y");
    this.chance = readColumn("chance");
    this.quenched = readColumn("quenched");
    this.central = readColumn("is_central");
    this.wind = readColumn("wind");
    this.id = readColumn("id");
    this.box = readColumn("box");
    this.n = this.x.length;

    // each galaxy's own fixed brightness (0 to 1)
    this.brightness = this.id.map((id) => fixedRandom(id, 1));
    // and its twinkle group (0, 1 or 2)
    this.twinkleGroup = this.id.map((id) => Math.floor(fixedRandom(id, 2) * GROUPS));
    // its size on a 0 (small) ... 1 (the biggest) scale
    this.massScale = this.x.map((mass) => Math.min(1, Math.max(0, (mass - 9.0) / 3.1)));

    this.mode = { kind: "plain" };
    this.player = null;
    this.fieldOverride = null;   // the rectangle the page asked for (setField), or null for the default
    // visitors who ask their system for less motion get a still sky
    this.reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // the look fading out, the look shown, and when the fade began
    this.layers = { fadingOut: null, shown: null, fadeStart: 0 };
    this.resize();
    window.addEventListener("resize", () => this.resize());

    // ! The next frame is asked for first, so one failed frame can never stop the sky for good.
    const drawNextFrame = (time) => {
      requestAnimationFrame(drawNextFrame);
      this.frame(time);
    };
    requestAnimationFrame(drawNextFrame);
  }

  // ---- 3d · where things go on screen ------------------------------------------------------------

  // I give the part of the screen the sky fills: the right side on a wide screen; on a narrow screen
  // the page tells the sky how much room there is above the text (setField). Runs on every frame.
  field(width, height) {
    if (this.fieldOverride) {
      return this.fieldOverride;
    }
    // by default: from 40 % to 96.5 % of the width, from 12 % to 90 % of the height
    return { l: width * 0.40, r: width * 0.965, t: height * 0.12, b: height * 0.90 };
  }

  // I take a new rectangle for the sky (CSS px), or null for the default, and redraw only when it really
  // moved. Runs when the page lays out a narrow screen (screens/4a-screens.js).
  setField(rectangle) {
    if (nearlySameRectangle(this.fieldOverride, rectangle)) {
      return;
    }
    this.fieldOverride = rectangle;
    this.place();
    // the old picture fades into the new one
    this.layers = { fadingOut: this.layers.shown, shown: this.paint(this.mode), fadeStart: performance.now() };
  }

  // I work out the screen position of every galaxy, and hand the sky's edges to the CSS so the axis
  // labels follow it. Runs after a resize and after setField.
  place() {
    const rectangle = this.field(this.width, this.height);
    this.screenX = this.x.map((mass) => screenXOf(mass, rectangle));
    this.screenY = this.y.map((gas) => screenYOf(gas, rectangle));
    // the CSS variables --fl, --fr, --ft, --fb
    const pageStyle = document.documentElement.style;
    for (const side of ["l", "r", "t", "b"]) {
      pageStyle.setProperty(`--f${side}`, `${Math.round(rectangle[side])}px`);
    }
  }

  // I size the canvas to the window and repaint the current look at once. Runs once at the start and
  // every time the window changes size.
  resize() {
    // sharp on high-density screens, but at most 2x
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
    const width = window.innerWidth;
    const height = window.innerHeight;
    this.width = width;
    this.height = height;
    this.pixelRatio = pixelRatio;
    this.canvas.width = Math.round(width * pixelRatio);
    this.canvas.height = Math.round(height * pixelRatio);
    this.place();
    // the off-screen layers use a lower resolution on very big screens
    this.layerRatio = Math.min(pixelRatio, Math.sqrt(MAX_LAYER_PIXELS / (width * height)));
    // no fade after a resize
    this.layers = { fadingOut: null, shown: this.paint(this.mode), fadeStart: 0 };
  }

  // ---- 3e · what the page asks for ---------------------------------------------------------------

  // I change the look ({kind: "plain" | "narrow" | "chance", ...}); the old look fades into the new one.
  // Runs when a screen changes what the sky shows.
  set(mode) {
    this.mode = mode;
    this.layers = { fadingOut: this.layers.shown, shown: this.paint(mode), fadeStart: performance.now() };
  }

  // I remember where the player's galaxy is ({x, y} in data values, or null). Runs when a galaxy is chosen.
  setPlayer(xy) {
    this.player = xy;
  }

  // I remember the galaxies to point at: [{x, y, label, kind?}], which one is active, and the card it is
  // linked from. Runs when the home map or the remarkable galaxies change.
  setMarks(marks, active = -1, from = null) {
    this.marks = marks || [];
    this.activeMark = active;
    this.markFrom = from;
  }

  // I give the index of the named galaxy (a remarkable one, not a dot you met) under a screen point,
  // or -1. Runs when the pointer moves over the sky.
  markAt(x, y) {
    let closestIndex = -1;
    let closestDistance = 18;                 // only within 18 px of the pointer
    const marks = this.marks || [];
    for (let index = 0; index < marks.length; index++) {
      const mark = marks[index];
      if (mark.kind) {
        continue;                             // a dot you met has a kind ("on"/"off"): I skip it
      }
      const point = this.toScreen(mark);
      const distance = Math.hypot(point.x - x, point.y - y);
      if (distance < closestDistance) {
        closestIndex = index;
        closestDistance = distance;
      }
    }
    return closestIndex;
  }

  // I give the screen position (CSS pixels) of a point {x, y} given in data values.
  // Runs for every mark on every frame, and when a screen needs a galaxy's place.
  toScreen(xy) {
    const rectangle = this.field(this.width, this.height);
    return { x: screenXOf(xy.x, rectangle), y: screenYOf(xy.y, rectangle) };
  }

  // I give the screen position (CSS pixels) of the player's galaxy, or the middle of the screen when
  // there is none yet. Runs on every frame and when the film opens out of the player's point.
  playerScreen() {
    if (!this.player) {
      return { x: this.width / 2, y: this.height / 2 };
    }
    return this.toScreen(this.player);
  }

  // ---- 3f · painting a look ----------------------------------------------------------------------

  // I make one blank off-screen canvas per twinkle group, ready to add light. Runs at the start of paint.
  makeBlankLayers(layerWidth, layerHeight) {
    const layers = [];
    for (let group = 0; group < GROUPS; group++) {
      const layerCanvas = document.createElement("canvas");
      layerCanvas.width = layerWidth;
      layerCanvas.height = layerHeight;
      const context = layerCanvas.getContext("2d");
      context.setTransform(this.layerRatio, 0, 0, this.layerRatio, 0, 0);
      context.globalCompositeOperation = "lighter";   // light adds up where galaxies crowd
      layers.push({ canvas: layerCanvas, context });
    }
    return layers;
  }

  // I decide how one galaxy looks in a given look: its colour, opacity, radius and how much halo it gets.
  // Runs for every galaxy inside paint.
  // ! The numbers below were tuned by eye; the order of the sums is kept so the pixels stay the same.
  galaxyLook(mode, index, small) {
    const brightness = this.brightness[index];
    let colour = STAR;
    let opacity;
    let radius;
    let glow;
    if (mode.kind === "chance") {
      // the model's look: coloured by the model's chance
      colour = chanceColour(this.chance[index]);
      opacity = 0.88;
      radius = small ? 1.1 : 1.45;
      glow = 0.55;
    } else if (mode.kind === "narrow" && !mode.lit[index]) {
      // the narrowed look, a galaxy that does not fit the answers: almost invisible, no halo
      opacity = 0.07;
      radius = small ? 0.7 : 0.9;
      glow = 0;
    } else if (mode.kind === "narrow") {
      // the narrowed look, a galaxy that fits: bright
      opacity = 0.62 + 0.38 * brightness;
      radius = (small ? 0.9 : 1.15) + 0.5 * brightness;
      glow = 0.7;
    } else {
      // the plain look (dimmed when the page asks for it)
      let dimming = 1;
      glow = 0.6;
      if (mode.dim) {
        dimming = 0.38;
        glow = 0.25;
      }
      opacity = (0.28 + 0.5 * brightness * brightness) * dimming;
      radius = (small ? 0.7 : 0.85) + 0.55 * brightness;
    }
    // bigger galaxies: a bigger, brighter point
    radius *= 0.8 + 0.7 * this.massScale[index];
    return { colour, opacity, radius, glow };
  }

  // I draw one galaxy into its twinkle group's layer: first its soft halo, then the sharp point on top.
  // Runs for every galaxy inside paint.
  drawGalaxy(context, index, look, haloAlpha, haloSize) {
    const mass = this.massScale[index];
    const x = this.screenX[index];
    const y = this.screenY[index];
    if (look.glow > 0) {
      const halfWidth = look.radius * (7 + 6 * mass) * haloSize;   // half the halo's width
      context.globalAlpha = Math.min(1, look.opacity * look.glow * (0.35 + 0.75 * mass) * 0.5 * haloAlpha);
      context.drawImage(makeHalo(look.colour), x - halfWidth, y - halfWidth, 2 * halfWidth, 2 * halfWidth);
    }
    const colour = look.colour;
    context.globalAlpha = 1;
    context.fillStyle = `rgba(${colour[0]},${colour[1]},${colour[2]},${look.opacity})`;
    context.beginPath();
    context.arc(x, y, look.radius, 0, 2 * Math.PI);
    context.fill();
  }

  // I draw a ring around every galaxy that really switched off, all in the first layer.
  // Runs at the end of paint, only for the model's look with rings.
  drawTruthRings(context, small) {
    context.globalCompositeOperation = "source-over";   // normal drawing: the rings should not add up
    context.strokeStyle = "rgba(238,241,255,0.8)";
    context.lineWidth = 1;
    for (let index = 0; index < this.n; index++) {
      if (!this.quenched[index]) {
        continue;
      }
      context.beginPath();
      context.arc(this.screenX[index], this.screenY[index], small ? 2.6 : 3.4, 0, 2 * Math.PI);
      context.stroke();
    }
  }

  // I draw one look into off-screen canvases, one per twinkle group, and give back those canvases
  // (or null when the window has no size yet). Runs when the look changes, after a resize, after setField.
  paint(mode) {
    const layerWidth = Math.round(this.width * this.layerRatio);
    const layerHeight = Math.round(this.height * this.layerRatio);
    if (!layerWidth || !layerHeight) {
      return null;                            // a window with no size yet (a hidden tab or frame): nothing to draw
    }
    const layers = this.makeBlankLayers(layerWidth, layerHeight);
    const small = this.width < 600;           // a phone: smaller points

    // * The same 12,710 galaxies on a smaller sky crowd more, so their halos are made fainter and smaller.
    // * "crowd" is 1 on a sky of 460,000 square pixels or more, less on a smaller one.
    const rectangle = this.field(this.width, this.height);
    const crowd = Math.min(1, ((rectangle.r - rectangle.l) * (rectangle.b - rectangle.t)) / 460000);
    const haloAlpha = crowd ** 0.75;
    const haloSize = 0.6 + 0.4 * crowd;

    for (let index = 0; index < this.n; index++) {
      const look = this.galaxyLook(mode, index, small);
      const context = layers[this.twinkleGroup[index]].context;   // I draw it into its twinkle group's layer
      this.drawGalaxy(context, index, look, haloAlpha, haloSize);
    }
    if (mode.kind === "chance" && mode.rings) {
      this.drawTruthRings(layers[0].context, small);
    }
    // I keep only the canvases
    return layers.map((layer) => layer.canvas);
  }

  // ---- 3g · where the names go -------------------------------------------------------------------

  // I list the four places one remarkable galaxy's name can go, the usual one first, each with its
  // edges and its price: the usual place is free, the other side costs 1, above or below the ring 2.
  // Runs inside placeNames, once per named galaxy.
  namePlaces(context, mark) {
    const point = this.toScreen(mark);
    const textWidth = context.measureText(mark.label).width;
    // near the screen's right edge the usual place is on the left
    const usualLeft = point.x > this.width * 0.8;

    const onRight = {
      x: point.x + 18, y: point.y, align: "left",
      l: point.x + 18, r: point.x + 18 + textWidth,
      price: usualLeft ? 1 : 0,
    };
    const onLeft = {
      x: point.x - 18, y: point.y, align: "right",
      l: point.x - 18 - textWidth, r: point.x - 18,
      price: usualLeft ? 0 : 1,
    };
    const above = {
      x: point.x, y: point.y - 20, align: "center",
      l: point.x - textWidth / 2, r: point.x + textWidth / 2, price: 2,
    };
    const below = {
      x: point.x, y: point.y + 20, align: "center",
      l: point.x - textWidth / 2, r: point.x + textWidth / 2, price: 2,
    };

    let places;
    if (usualLeft) {
      places = [onLeft, onRight, above, below];
    } else {
      places = [onRight, onLeft, above, below];
    }
    return { point, places };
  }

  // I count the clashes of one layout: a name off the map, two names that cross, a name over another
  // galaxy's ring. Runs inside placeNames, once per layout tried.
  countClashes(layout, choices, rectangle) {
    const HALF_NAME = 9;   // half a name's height (13 px letters and their dark edge)
    const RING = 12;       // how far a ring reaches
    const EDGE = 10;       // the margin to the screen's edge
    let clashes = 0;
    for (let i = 0; i < layout.length; i++) {
      const name = layout[i];
      const offTheMap = name.l < EDGE || name.r > this.width - EDGE
        || name.y - HALF_NAME < rectangle.t - 16 || name.y + HALF_NAME > rectangle.b + 8;
      if (offTheMap) {
        clashes++;
      }
      for (let j = 0; j < layout.length; j++) {
        const other = layout[j];
        const namesCross = j > i && name.l < other.r + 2 && other.l < name.r + 2
          && Math.abs(name.y - other.y) < 2 * HALF_NAME + 2;
        if (namesCross) {
          clashes++;
        }
        const ring = choices[j].point;
        const coversRing = j !== i && name.l < ring.x + RING && ring.x - RING < name.r
          && Math.abs(name.y - ring.y) < HALF_NAME + RING;
        if (coversRing) {
          clashes++;
        }
      }
    }
    return clashes;
  }

  // I work out where each remarkable galaxy's name is written, as a Map: mark -> {x, y, align}.
  // Runs on every frame that has marks. The context must already have the names' font.
  // * Its usual place is on the right of its ring (on the left near the screen's right edge). On a small
  // * map (a phone) two names can cross, cover the other ring or run off the screen: then I try the other
  // * places and keep the layout that moves the names the least. On a computer nothing moves.
  placeNames(context) {
    const named = (this.marks || []).filter((mark) => !mark.kind);   // the dots you met have no name here
    const rectangle = this.field(this.width, this.height);
    const choices = named.map((mark) => this.namePlaces(context, mark));

    // * I try every layout (four places for each of the three names: 64 layouts) and keep the cheapest;
    // * a clash costs far more than any move, so a layout without a clash always wins.
    let bestLayout = choices.map((choice) => choice.places[0]);
    let bestCost = Infinity;
    let layoutCount = 1;
    if (choices.length <= 5) {
      layoutCount = 4 ** choices.length;
    }
    for (let code = 0; code < layoutCount; code++) {
      // the code is written in base 4: one digit per name says which of its four places it takes
      const layout = choices.map((choice, i) => choice.places[Math.floor(code / 4 ** i) % 4]);
      let cost = 0;
      for (const place of layout) {
        cost += place.price;
      }
      cost += 100 * this.countClashes(layout, choices, rectangle);
      if (cost < bestCost) {
        bestLayout = layout;
        bestCost = cost;
      }
      if (cost === 0) {
        break;                                // the usual places are all free: nothing moves
      }
    }

    const placeOfName = new Map();
    named.forEach((mark, i) => placeOfName.set(mark, bestLayout[i]));
    return placeOfName;
  }

  // ---- 3h · the draw loop ------------------------------------------------------------------------

  // I draw a look's layers, each twinkle group with its own slowly changing light.
  // Runs on every frame, once for the look fading out and once for the look shown.
  drawLayers(context, layers, alpha, time, driftX, driftY) {
    for (let group = 0; group < layers.length; group++) {
      const layer = layers[group];
      if (!layer.width || !layer.height) {
        continue;                             // an empty canvas cannot be drawn
      }
      const [period, phase] = TWINKLE[group % TWINKLE.length];
      // the light of the group goes slowly between 68 % and 100 %, as a sine wave
      let twinkle = 1;
      if (!this.reduced) {
        twinkle = 0.84 + 0.16 * Math.sin((2 * Math.PI * time) / period + phase);
      }
      context.globalAlpha = alpha * twinkle;
      // the layer is stretched to the full canvas (it may have a lower resolution)
      context.drawImage(layer, driftX, driftY, this.canvas.width, this.canvas.height);
    }
  }

  // I draw two faint axis lines along the left and bottom edges of the sky. Runs on every frame.
  drawAxisLines(context) {
    const rectangle = this.field(this.width, this.height);
    context.setTransform(this.pixelRatio, 0, 0, this.pixelRatio, 0, 0);
    context.strokeStyle = "rgba(238,241,255,0.13)";
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(rectangle.l - 10, rectangle.t - 4);
    context.lineTo(rectangle.l - 10, rectangle.b + 10);
    context.lineTo(rectangle.r, rectangle.b + 10);
    context.stroke();
  }

  // I draw the looks: the old one fading out (if a fade is running) and the current one fading in.
  // Runs on every frame. "progress" goes from 0 to 1 over FADE_MS.
  drawLooks(context, time, driftX, driftY) {
    const { fadingOut, shown, fadeStart } = this.layers;
    let progress = 1;
    if (fadingOut && !this.reduced) {
      progress = Math.min(1, (time - fadeStart) / FADE_MS);
    }
    if (fadingOut && progress < 1) {
      this.drawLayers(context, fadingOut, 1 - progress, time, driftX, driftY);   // the old look, fading out
    }
    if (shown) {
      this.drawLayers(context, shown, progress, time, driftX, driftY);           // the new look, fading in
    }
  }

  // I draw something (a name's dark outline) with a soft dark shadow, then switch the shadow off.
  // * The light bands pass behind the names, so the names get a soft dark halo to stay readable.
  drawWithDarkHalo(context, draw) {
    context.shadowColor = "rgba(3,4,11,0.95)";
    context.shadowBlur = 7 * this.pixelRatio;
    draw();
    context.shadowColor = "transparent";
    context.shadowBlur = 0;
  }

  // I make the active remarkable galaxy glow and pulse, with a dashed line from its card when there is one.
  // Runs on every frame while a card is under the pointer.
  drawActiveGlow(context, point, time, driftX, driftY) {
    // 0 -> 1 every 1.4 s: the ring grows and fades
    let phase = 0.35;
    if (!this.reduced) {
      phase = (time / 1400) % 1;
    }
    const glow = context.createRadialGradient(point.x, point.y, 0, point.x, point.y, 26);
    glow.addColorStop(0, "rgba(238,241,255,0.35)");
    glow.addColorStop(1, "rgba(238,241,255,0)");
    context.fillStyle = glow;
    context.beginPath();
    context.arc(point.x, point.y, 26, 0, 2 * Math.PI);
    context.fill();
    context.strokeStyle = `rgba(255,255,255,${0.75 * (1 - phase)})`;
    context.lineWidth = 1.5;
    context.beginPath();
    context.arc(point.x, point.y, 11 + phase * 18, 0, 2 * Math.PI);
    context.stroke();
    if (!this.markFrom) {
      return;
    }
    // a faint line from the card to its galaxy
    const card = this.markFrom;
    const direction = Math.atan2(point.y - card.y, point.x - card.x);
    context.save();
    context.setLineDash([4, 5]);
    // the card does not drift, so I take the drift back off its end of the line
    context.beginPath();
    context.moveTo(card.x - driftX / this.pixelRatio, card.y - driftY / this.pixelRatio);
    // I stop 13 px short of the galaxy
    context.lineTo(point.x - Math.cos(direction) * 13, point.y - Math.sin(direction) * 13);
    // a dark edge first, so it reads over the bright cloud, then the light line
    context.strokeStyle = "rgba(3,4,11,0.8)";
    context.lineWidth = 3.5;
    context.stroke();
    context.strokeStyle = "rgba(238,241,255,0.8)";
    context.lineWidth = 1.3;
    context.stroke();
    context.restore();
  }

  // I draw a galaxy you have met: a small dot in the colour of its fate, and its name on a computer.
  // Runs on every frame, for each met galaxy on the home map.
  drawMetDot(context, mark, point) {
    let rgb = "91,143,214";                   // kept forming stars: blue
    if (mark.kind === "off") {
      rgb = "224,69,90";                      // switched off: red
    }
    context.fillStyle = `rgb(${rgb})`;
    context.beginPath();
    context.arc(point.x, point.y, 3.5, 0, 2 * Math.PI);
    context.fill();
    context.strokeStyle = `rgba(${rgb},0.55)`;
    context.lineWidth = 1;
    context.beginPath();
    context.arc(point.x, point.y, 6.5, 0, 2 * Math.PI);
    context.stroke();
    if (this.width < 700) {
      return;                                 // a phone: the dot alone (names would crowd the small map)
    }
    const nearRightEdge = point.x > this.width * 0.8;   // near the right edge the name goes on the left
    context.textAlign = nearRightEdge ? "right" : "left";
    context.font = "500 11px Figtree, 'Segoe UI', sans-serif";
    const offset = nearRightEdge ? -11 : 11;
    const labelX = point.x + offset;
    context.lineJoin = "round";
    context.lineWidth = 3;
    context.strokeStyle = "rgba(3,4,11,0.9)";
    this.drawWithDarkHalo(context, () => context.strokeText(mark.label, labelX, point.y));
    context.fillStyle = "rgba(238,241,255,0.62)";
    context.fillText(mark.label, labelX, point.y);
    context.font = "600 13px Figtree, 'Segoe UI', sans-serif";   // back to the font of the named galaxies
  }

  // I draw a named (remarkable) galaxy: a ring and its name, brighter when it is the active one.
  // Runs on every frame, for each remarkable galaxy.
  drawNamedMark(context, mark, point, isActive, placeOfName) {
    context.strokeStyle = isActive ? "#fff" : "rgba(238,241,255,0.7)";
    context.lineWidth = isActive ? 2 : 1.2;
    context.beginPath();
    context.arc(point.x, point.y, isActive ? 11 : 8, 0, 2 * Math.PI);
    context.stroke();
    const place = placeOfName.get(mark);      // where its name goes (worked out by placeNames)
    context.textAlign = place.align;
    context.lineJoin = "round";
    context.lineWidth = 4;
    context.strokeStyle = "rgba(3,4,11,0.92)";
    this.drawWithDarkHalo(context, () => context.strokeText(mark.label, place.x, place.y));
    context.fillStyle = isActive ? "#fff" : "rgba(238,241,255,0.8)";
    context.fillText(mark.label, place.x, place.y);
  }

  // I draw every mark: the galaxies you met and the remarkable ones. Runs on every frame that has marks.
  // * The marks move with the drift, so they stay on their galaxies.
  drawMarks(context, time, driftX, driftY) {
    context.setTransform(this.pixelRatio, 0, 0, this.pixelRatio, driftX, driftY);
    context.font = "600 13px Figtree, 'Segoe UI', sans-serif";
    context.textBaseline = "middle";
    const placeOfName = this.placeNames(context);   // the place of each remarkable galaxy's name
    for (let index = 0; index < this.marks.length; index++) {
      const mark = this.marks[index];
      const point = this.toScreen(mark);
      const isActive = index === this.activeMark;
      if (isActive && !mark.kind) {
        this.drawActiveGlow(context, point, time, driftX, driftY);   // the card under the pointer
      }
      if (mark.kind === "on" || mark.kind === "off") {
        this.drawMetDot(context, mark, point);
        continue;
      }
      this.drawNamedMark(context, mark, point, isActive, placeOfName);
    }
  }

  // I draw the player's galaxy: a white point with a slow pulse, and "your galaxy" in the model's look.
  // Runs on every frame once a galaxy is chosen.
  drawPlayer(context, time, driftX, driftY) {
    context.setTransform(this.pixelRatio, 0, 0, this.pixelRatio, driftX, driftY);
    const point = this.playerScreen();
    // 0 -> 1 every 1.8 s
    let phase = 0.4;
    if (!this.reduced) {
      phase = (time / 1800) % 1;
    }
    context.strokeStyle = `rgba(255,255,255,${0.9 * (1 - phase)})`;
    context.lineWidth = 1.5;
    context.beginPath();
    context.arc(point.x, point.y, 6 + phase * 22, 0, 2 * Math.PI);
    context.stroke();
    context.fillStyle = "#fff";
    context.beginPath();
    context.arc(point.x, point.y, 4, 0, 2 * Math.PI);
    context.fill();
    if (this.mode.kind !== "chance") {
      return;
    }
    context.font = "600 14px Figtree, 'Segoe UI', sans-serif";
    context.textBaseline = "middle";
    const nearRightEdge = point.x > this.width * 0.82;
    context.textAlign = nearRightEdge ? "right" : "left";
    context.lineJoin = "round";
    context.lineWidth = 4;
    context.strokeStyle = "rgba(3,4,11,0.92)";
    const offset = nearRightEdge ? -16 : 16;
    const labelX = point.x + offset;
    // a dark outline first, then the white text over it, so it reads over bright points
    context.strokeText("your galaxy", labelX, point.y);
    context.fillText("your galaxy", labelX, point.y);
  }

  // I draw one frame of the sky; time is in ms, given by requestAnimationFrame. Runs about 60 times a second.
  // ! The order below (clear, axis lines, looks, marks, player) is the drawing order on screen: keep it.
  frame(time) {
    const context = this.canvas.getContext("2d");
    context.setTransform(1, 0, 0, 1, 0, 0);   // I work in real canvas pixels to clear it
    context.clearRect(0, 0, this.canvas.width, this.canvas.height);

    // a very slow drift, so the sky feels alive without anything moving on its own
    let driftX = 0;
    let driftY = 0;
    if (!this.reduced) {
      driftX = Math.sin(time / 9000) * 3 * this.pixelRatio;
      driftY = Math.cos(time / 12000) * 2 * this.pixelRatio;
    }

    this.drawAxisLines(context);
    context.setTransform(1, 0, 0, 1, 0, 0);
    this.drawLooks(context, time, driftX, driftY);
    context.globalAlpha = 1;

    if (this.marks && this.marks.length) {
      this.drawMarks(context, time, driftX, driftY);
    }
    if (!this.player) {
      return;                                 // no galaxy chosen yet: the frame is done
    }
    this.drawPlayer(context, time, driftX, driftY);
  }
}
