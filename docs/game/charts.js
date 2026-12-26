// ==================================================================================================
// # FILE: charts.js  ·  PART 0 · SETTINGS, PART 2 · MATHS, PART 3 · DRAWING
// #   The live charts drawn on small canvases under the galaxy film: star formation, fuel left,
// #   distance to the big galaxy, the model's gauge, and the small curve under the 3D time bar.
// #   Every value is the galaxy's real value at each snapshot of the simulation (TNG100 catalogue and
// #   black-hole particles), joined by straight lines. I only draw: the data comes in from game.js.
// #   Read it after: game.js.   It is used by: game.js and the screens/ files (4c, 4d, 4e, 4f, 4h).
// ==================================================================================================

// What is in this file
//   0. SETTINGS   the energy unit, the colours, the font and the small numbers every chart shares
//   2. MATHS
//      2a. film time -> cosmic time          filmPosition, lookbackAt
//      2b. axis ranges and ticks             logRange, logTicks
//      2c. small number and colour helpers   percent, superscript, mixColours, hasHostDistance,
//                                            findSwitchOffIndex
//   3. DRAWING
//      3a. the drawing kit       canvas setup, chart box, time axis, log axes, lines, dots, legend
//      3b. charts on a log scale drawSsfr, drawMasses, drawEnergy
//      3c. the model's gauge     drawGauge
//      3d. the 3D time bar curve drawTimeCurve
//      3e. fuel left             drawFuel
//      3f. distance to the group drawDistance
// (No 1. DATA here: the data comes in from game.js.)

// ? A word used everywhere below: "ssfr" is the specific star formation rate, the mass of new stars a
// ? galaxy makes in one year divided by the mass of stars it already has (so it is "per year"). A galaxy
// ? below 10^-11 per year counts as switched off (quenched). The data names (ssfr, mgas, mstar, ...) come
// ? from the JSON files, so I keep them as they are.

// ==================================================================================================
// # 0 · SETTINGS
// #   The fixed numbers and colours the charts share. COLOURS is exported so the page can use the very
// #   same colours for its own text and buttons.
// ==================================================================================================

// I turn the simulation's energy unit into erg with this one factor
// ? (1e10 Msun/h)(ckpc/h)^2/(0.978 Gyr/h)^2, h = 0.6774, comoving factor ignored
const CODE_ENERGY_TO_ERG = 2.94e53;

export const COLOURS = {
  quenched: "#e0455a",
  forming: "#5b8fd6",
  stars: "#f2c46d",
  gas: "#c86bd8",
  kinetic: "#e0455a",
  thermal: "#f2a65a",
  satellite: "#f2a65a",
  grid: "rgba(238,241,255,0.07)",
  axis: "rgba(255,255,255,0.45)",
  text: "rgba(238,241,255,0.75)",
  faint: "rgba(238,241,255,0.5)",
  cursor: "#ffffff",
};

// the font of every small label on the charts
const CHART_FONT = "12px Figtree, 'Segoe UI', system-ui, sans-serif";

// a tiny amount I allow so that rounding errors in times (in billions of years) do not drop a point
const TINY = 1e-9;

// the lowest star formation I draw: 10^-13 per year (a zero cannot be drawn on a log scale)
const LOWEST_SSFR = 1e-13;

// a chart shorter than this (in pixels) gets fewer labels
const SHORT_CHART_HEIGHT = 180;

// the superscript characters, for labels like "10⁻¹¹"
const SUPERSCRIPT_DIGITS = {
  "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴",
  5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹",
};

// ==================================================================================================
// # 2 · MATHS
// #   The films run in frames; the data runs in snapshots of the simulation. Here I turn a moment of
// #   the film into "between snapshot a and b" and into billions of years ago, I work out the log
// #   ranges and ticks of the axes, and a few small helpers (percent text, colour mix, switch-off).
// ==================================================================================================

// ---- 2a · film time -> cosmic time ---------------------------------------------------------------

// I turn a moment of a film (which film, and how many seconds in) into {a, b, u}: the film is between
// snapshot a and snapshot b, a fraction u of the way. Runs on every frame while a film plays.
export function filmPosition(game, clip, seconds) {
  const timeline = game.timeline;
  const framesPerSecond = game.fps;
  const decisionSnapshot = game.decision_snapshot;
  const firstSnapshot = game.snapshots[0];
  let frame = Math.max(0, Math.floor(seconds * framesPerSecond));   // the frame number of the film

  if (clip === "past") {
    // the past film first holds on the first snapshot for a moment
    if (frame < timeline.hold_start) {
      return { a: firstSnapshot, b: firstSnapshot, u: 0 };
    }
    frame -= timeline.hold_start;
    const stepsDone = Math.floor(frame / timeline.past_frames);   // each snapshot step lasts past_frames frames
    if (firstSnapshot + stepsDone >= decisionSnapshot) {
      return { a: decisionSnapshot, b: decisionSnapshot, u: 0 };   // I stop at the decision snapshot
    }
    return {
      a: firstSnapshot + stepsDone,
      b: firstSnapshot + stepsDone + 1,
      u: (frame % timeline.past_frames) / timeline.past_frames,
    };
  }

  // the future film starts at the decision snapshot and runs to the last one
  const lastSnapshot = game.snapshots[game.snapshots.length - 1];
  const stepsDone = Math.floor(frame / timeline.future_frames);
  if (decisionSnapshot + stepsDone >= lastSnapshot) {
    return { a: lastSnapshot, b: lastSnapshot, u: 0 };
  }
  return {
    a: decisionSnapshot + stepsDone,
    b: decisionSnapshot + stepsDone + 1,
    u: (frame % timeline.future_frames) / timeline.future_frames,
  };
}

// I give the lookback time (billions of years ago) of a film position, for one galaxy's series.
// Runs on every frame while a film plays, right after filmPosition.
export function lookbackAt(series, position) {
  const indexBefore = series.snap.indexOf(position.a);
  const indexAfter = series.snap.indexOf(position.b);
  // a straight line between the two snapshots' lookback times
  const lookbackBefore = series.lookback[indexBefore];
  return lookbackBefore + position.u * (series.lookback[indexAfter] - lookbackBefore);
}

// ---- 2b · axis ranges and ticks (in powers of ten) -----------------------------------------------

// I find the range of powers of ten that holds all positive values, with some room (padding) on
// each side. Runs when a log chart is drawn.
function logRange(values, padding = 0.3) {
  const logs = [];
  for (const value of values) {
    if (value > 0) {
      logs.push(Math.log10(value));   // I skip zeros: they have no logarithm
    }
  }
  const lowest = Math.floor(Math.min(...logs) - padding);
  const highest = Math.ceil(Math.max(...logs) + padding);
  return [lowest, highest];
}

// I list the whole powers of ten from lowest to highest, at most about maxTicks of them.
// Runs when a log chart is drawn.
function logTicks([lowest, highest], maxTicks = 6) {
  const step = Math.max(1, Math.ceil((highest - lowest) / maxTicks));   // I skip powers when there are too many
  const powers = [];
  for (let power = lowest; power <= highest; power += step) {
    powers.push(power);
  }
  return powers;
}

// ---- 2c · small number and colour helpers --------------------------------------------------------

// I write a chance for people: "0 %", "< 1 %" or a whole percent. Runs on the gauge and on the
// suspense, verdict and showcase screens.
export function percent(chance) {
  if (chance === 0) {
    return "0 %";
  }
  if (chance < 0.01) {
    return "< 1 %";
  }
  return `${Math.round(chance * 100)} %`;
}

// I write a power with superscript digits, for the "10⁻¹¹" labels. Runs for each tick of a log axis.
function superscript(power) {
  let text = "";
  for (const character of String(power)) {
    const superscriptCharacter = SUPERSCRIPT_DIGITS[character];
    if (superscriptCharacter === undefined) {
      text += character;
    } else {
      text += superscriptCharacter;
    }
  }
  return text;
}

// I read "#rrggbb" into its red, green and blue numbers (0 to 255). Runs inside mixColours.
function hexToRgb(hexColour) {
  const red = parseInt(hexColour.slice(1, 3), 16);
  const green = parseInt(hexColour.slice(3, 5), 16);
  const blue = parseInt(hexColour.slice(5, 7), 16);
  return [red, green, blue];
}

// I give the colour a fraction "share" of the way from one hex colour to another, with transparency
// alpha. Runs for each small piece of the gauge's arc.
function mixColours(fromHex, toHex, share, alpha) {
  const from = hexToRgb(fromHex);
  const to = hexToRgb(toHex);
  const mixed = [];
  for (let i = 0; i < 3; i++) {
    mixed.push(Math.round(from[i] + share * (to[i] - from[i])));
  }
  return `rgba(${mixed[0]},${mixed[1]},${mixed[2]},${alpha})`;
}

// True when a value is missing from the data (null or undefined). Runs inside the distance chart.
function isMissing(value) {
  return value === null || value === undefined;
}

// True when the galaxy is a satellite at some snapshot and its distance to the big galaxy is in the
// data. Runs when the page decides whether to offer the distance chart.
export function hasHostDistance(galaxy) {
  const distances = galaxy.series.host_dist_r200;
  // a central galaxy has only empty values here (null), so no distance chart
  return Array.isArray(distances) && distances.some((distance) => !isMissing(distance));
}

// I find the snapshot where the galaxy switches off for good: the start of the last stretch under
// the line, if that stretch lasts to the end. I give back -1 when there is no such moment. Runs
// inside the fuel chart.
// * A galaxy that dips under the line and comes back has not switched off. A galaxy under the line
// * from the very first snapshot gets no mark either: there is no moment to show.
function findSwitchOffIndex(ssfr, quenchedLine) {
  let switchOffIndex = -1;                               // -1 means: no switch-off moment
  if (ssfr[ssfr.length - 1] < quenchedLine) {            // only if it ends under the line
    switchOffIndex = ssfr.length - 1;
    // I walk back from the end while the galaxy stays under the line
    while (switchOffIndex > 0 && ssfr[switchOffIndex - 1] < quenchedLine) {
      switchOffIndex--;
    }
    if (switchOffIndex === 0) {
      switchOffIndex = -1;
    }
  }
  return switchOffIndex;
}

// ==================================================================================================
// # 3 · DRAWING: the live charts
// #   Each chart is redrawn on every frame of the film, up to the cursor (the moment the film shows).
// #   First a small kit of drawing helpers, then the charts, each one a function the page calls with
// #   a canvas.
// ==================================================================================================

// ---- 3a · the drawing kit ------------------------------------------------------------------------

// I size the canvas for a sharp picture on any screen and give back a clean 2D context, with the
// canvas's width and height in CSS pixels. Runs at the start of every chart.
function setupCanvas(canvas) {
  const pixelRatio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  // ! I resize the canvas only when its size really changed (resizing clears it and costs time)
  if (canvas.width !== Math.round(width * pixelRatio) || canvas.height !== Math.round(height * pixelRatio)) {
    canvas.width = Math.round(width * pixelRatio);
    canvas.height = Math.round(height * pixelRatio);
  }
  const context = canvas.getContext("2d");
  context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);   // so I can draw in CSS pixels
  context.clearRect(0, 0, width, height);
  context.font = CHART_FONT;
  return { context, width, height };
}

// I give the box the curves are drawn in, leaving room on the left and bottom for the labels.
// Runs at the start of every chart with a time axis.
function chartBox(width, height) {
  return { left: 58, right: width - 14, top: 14, bottom: height - 34 };
}

// I give the time scale of a chart: the oldest and newest lookback times of the series, and toX,
// which turns a lookback time into a pixel across. The oldest moment is on the left, today on the
// right. Runs at the start of every chart with a time axis.
function timeScale(box, series) {
  const oldest = Math.max(...series.lookback);
  const newest = Math.min(...series.lookback);
  const toX = (lookback) => box.left + ((oldest - lookback) / (oldest - newest)) * (box.right - box.left);
  return { oldest, newest, toX };
}

// I write the time labels under the chart (one every half billion years), the "billion years ago"
// title, and the y title turned upwards on the left. Runs inside every chart with a time axis.
function drawTimeAxisAndTitles(context, box, time, yTitle) {
  context.textAlign = "center";
  context.textBaseline = "top";
  context.fillStyle = COLOURS.faint;
  for (let lookback = Math.ceil(time.newest * 2) / 2; lookback <= time.oldest + TINY; lookback += 0.5) {
    context.fillText(lookback.toFixed(1), time.toX(lookback), box.bottom + 6);
  }
  context.fillStyle = COLOURS.text;
  context.fillText("billion years ago", (box.left + box.right) / 2, box.bottom + 20);
  // I turn the canvas a quarter turn to write the y title upwards
  context.save();
  context.translate(12, (box.top + box.bottom) / 2);
  context.rotate(-Math.PI / 2);
  context.textBaseline = "middle";
  context.fillText(yTitle, 0, 0);
  context.restore();
}

// I draw the axes of a log chart: grid lines, tick labels, axis titles. I give back the box and the
// two scales toX and toY. Runs at the start of drawSsfr, drawMasses and drawEnergy.
function drawLogAxes(context, width, height, series, yRange, yTicks, yTitle) {
  const box = chartBox(width, height);
  const time = timeScale(box, series);
  // toY works on a log scale, so 10, 100 and 1000 are equally spaced
  const toY = (value) => box.bottom - ((Math.log10(value) - yRange[0]) / (yRange[1] - yRange[0])) * (box.bottom - box.top);
  context.strokeStyle = COLOURS.grid;
  context.fillStyle = COLOURS.faint;
  context.lineWidth = 1;
  context.textAlign = "right";
  context.textBaseline = "middle";
  for (const power of yTicks) {
    const tickY = toY(10 ** power);
    context.beginPath();
    context.moveTo(box.left, tickY);
    context.lineTo(box.right, tickY);
    context.stroke();
    context.fillText(`10${superscript(power)}`, box.left - 6, tickY);
  }
  drawTimeAxisAndTitles(context, box, time, yTitle);
  return { box, toX: time.toX, toY };
}

// I draw one series up to the cursor (a lookback time), with a dot at the cursor.
// Runs for each line of the log charts, on every frame of the film.
function drawSeriesUpToCursor(context, axes, series, values, cursor, colour, floor) {
  // I lift values under the floor up to it (a zero cannot be drawn on a log scale)
  const points = series.lookback.map((lookback, index) => [lookback, Math.max(values[index], floor)]);
  context.strokeStyle = colour;
  context.lineWidth = 2.2;
  context.beginPath();
  let started = false;
  let lastPoint = null;
  for (let index = 0; index < points.length; index++) {
    const [lookback, value] = points[index];
    if (lookback < cursor - TINY) {                     // this point is after the cursor: the film is not there yet
      if (index > 0 && lastPoint) {                     // a partial last segment up to the cursor
        const [lookbackBefore, valueBefore] = lastPoint;
        const share = (lookbackBefore - cursor) / (lookbackBefore - lookback);   // how far the cursor is along this segment
        // * I blend in log space, so the partial segment stays on the straight line of the log chart
        const valueAtCursor = 10 ** (Math.log10(valueBefore) + share * (Math.log10(value) - Math.log10(valueBefore)));
        context.lineTo(axes.toX(cursor), axes.toY(valueAtCursor));
        context.stroke();
        drawDot(context, axes.toX(cursor), axes.toY(valueAtCursor), colour);
      }
      return;
    }
    const pointX = axes.toX(lookback);
    const pointY = axes.toY(value);
    if (!started) {
      context.moveTo(pointX, pointY);
      started = true;
    } else {
      context.lineTo(pointX, pointY);
    }
    lastPoint = points[index];
  }
  context.stroke();
  if (lastPoint) {
    drawDot(context, axes.toX(lastPoint[0]), axes.toY(lastPoint[1]), colour);
  }
}

// I draw a round dot of radius 4 px: the head of a line at the cursor. Runs at the end of each line.
function drawDot(context, x, y, colour) {
  context.fillStyle = colour;
  context.beginPath();
  context.arc(x, y, 4, 0, 2 * Math.PI);
  context.fill();
}

// I draw the dashed upright line at the moment of the player's bet (the decision snapshot).
// Runs in every chart with a time axis. It needs only axes.box and axes.toX.
function drawDecisionLine(context, axes, series, decisionSnapshot) {
  const betLookback = series.lookback[series.snap.indexOf(decisionSnapshot)];   // I find the bet's time in the series
  const betX = axes.toX(betLookback);
  context.strokeStyle = "rgba(255,255,255,0.35)";
  context.setLineDash([3, 4]);
  context.beginPath();
  context.moveTo(betX, axes.box.top);
  context.lineTo(betX, axes.box.bottom);
  context.stroke();
  context.setLineDash([]);
  context.fillStyle = COLOURS.faint;
  context.textAlign = "left";
  context.textBaseline = "bottom";
  context.fillText("your bet", betX + 5, axes.box.bottom - 4);
}

// I draw a legend in the top right corner: a small colour bar and a name per line.
// Runs at the end of drawMasses and drawEnergy.
function drawLegend(context, width, items) {
  context.textAlign = "right";
  context.textBaseline = "middle";
  let rightEdge = width - 18;
  // I write from right to left, so I take the items in reverse order
  for (const [label, colour] of items.slice().reverse()) {
    context.fillStyle = COLOURS.text;
    context.fillText(label, rightEdge, 24);
    const labelWidth = context.measureText(label).width;   // the width of the name, to put its colour bar before it
    context.fillStyle = colour;
    context.fillRect(rightEdge - labelWidth - 18, 21, 12, 6);
    rightEdge -= labelWidth + 34;
  }
}

// I stroke a path through the given [x, y] points, but only inside one rectangle (a clip), so the
// same curve can be drawn in two colours, one per side of a line. Runs in drawTimeCurve and drawFuel.
function strokePathInsideRectangle(context, rectangle, colour, lineWidth, points) {
  context.save();
  context.beginPath();
  context.rect(rectangle.x, rectangle.y, rectangle.width, rectangle.height);
  context.clip();
  context.strokeStyle = colour;
  context.lineWidth = lineWidth;
  context.beginPath();
  for (let index = 0; index < points.length; index++) {
    const [pointX, pointY] = points[index];
    if (index === 0) {
      context.moveTo(pointX, pointY);
    } else {
      context.lineTo(pointX, pointY);
    }
  }
  context.stroke();
  context.restore();
}

// ---- 3b · charts on a log scale ------------------------------------------------------------------

// A. I draw the specific star formation rate (ssfr) with the "switched off" line.
// Runs on every frame of the film when this chart is shown.
export function drawSsfr(canvas, game, galaxy, cursor) {
  const { context, width, height } = setupCanvas(canvas);
  const series = galaxy.series;
  // from 10^-13 up to at least 10^-9 per year
  const yRange = [-13, Math.max(-9, logRange(series.ssfr)[1])];
  let tickCount = 6;
  if (height < SHORT_CHART_HEIGHT) {
    tickCount = 3;                                       // fewer ticks on a short chart
  }
  const axes = drawLogAxes(context, width, height, series, yRange, logTicks(yRange, tickCount), "star formation per year");
  const quenchedY = axes.toY(game.quenched_ssfr);        // the height of the "switched off" line

  // a faint crimson band under the line, then the dashed line and its label
  context.fillStyle = "rgba(224,69,90,0.10)";
  context.fillRect(axes.box.left, quenchedY, axes.box.right - axes.box.left, axes.box.bottom - quenchedY);
  context.strokeStyle = COLOURS.quenched;
  context.setLineDash([6, 4]);
  context.beginPath();
  context.moveTo(axes.box.left, quenchedY);
  context.lineTo(axes.box.right, quenchedY);
  context.stroke();
  context.setLineDash([]);
  context.fillStyle = COLOURS.quenched;
  context.textAlign = "left";
  context.textBaseline = "top";
  context.fillText("switched off (below 10⁻¹¹ per year)", axes.box.left + 6, quenchedY + 4);
  drawDecisionLine(context, axes, series, game.decision_snapshot);

  // * The same line, steel blue above the "switched off" line and crimson below it:
  // * I draw it twice, each time clipped to one side of the line.
  context.save();
  context.beginPath();
  context.rect(0, 0, width, quenchedY);
  context.clip();
  drawSeriesUpToCursor(context, axes, series, series.ssfr, cursor, COLOURS.forming, LOWEST_SSFR);
  context.restore();
  context.save();
  context.beginPath();
  context.rect(0, quenchedY, width, height - quenchedY);
  context.clip();
  drawSeriesUpToCursor(context, axes, series, series.ssfr, cursor, COLOURS.quenched, LOWEST_SSFR);
  context.restore();
}

// B. I draw the gas mass and the stellar mass. Runs on every frame of the film when this chart is shown.
export function drawMasses(canvas, game, galaxy, cursor) {
  const { context, width, height } = setupCanvas(canvas);
  const series = galaxy.series;
  const yRange = logRange(series.mstar.concat(series.mgas), 0.2);   // one range that holds both masses
  let tickCount = 6;
  if (height < SHORT_CHART_HEIGHT) {
    tickCount = 3;
  }
  const axes = drawLogAxes(context, width, height, series, yRange, logTicks(yRange, tickCount), "mass (suns)");
  drawDecisionLine(context, axes, series, game.decision_snapshot);
  drawSeriesUpToCursor(context, axes, series, series.mgas, cursor, COLOURS.gas, 1e6);
  drawSeriesUpToCursor(context, axes, series, series.mstar, cursor, COLOURS.stars, 1e6);
  drawLegend(context, width, [["gas", COLOURS.gas], ["stars", COLOURS.stars]]);
}

// D. I draw the energy released by the black hole so far, in its wind (kinetic) and heating
// (thermal) modes. Runs on every frame of the film when this chart is shown.
export function drawEnergy(canvas, game, galaxy, cursor) {
  const { context, width, height } = setupCanvas(canvas);
  const series = galaxy.series;
  const windEnergy = series.e_kinetic.map((value) => value * CODE_ENERGY_TO_ERG);
  const heatingEnergy = series.e_thermal.map((value) => value * CODE_ENERGY_TO_ERG);
  const allPositive = windEnergy.concat(heatingEnergy).filter((value) => value > 0);
  let yRange = [55, 60];                                 // a default range when the black hole released nothing
  if (allPositive.length) {
    yRange = logRange(allPositive, 0.3);
  }
  const axes = drawLogAxes(context, width, height, series, yRange, logTicks(yRange), "energy released (erg)");
  drawDecisionLine(context, axes, series, game.decision_snapshot);
  const floor = 10 ** yRange[0];                         // zeros sit on the bottom of the chart
  drawSeriesUpToCursor(context, axes, series, heatingEnergy, cursor, COLOURS.thermal, floor);
  const windEverOn = windEnergy.some((value) => value > 0);
  // I draw the wind line only if the wind mode ever switched on
  if (windEverOn) {
    drawSeriesUpToCursor(context, axes, series, windEnergy, cursor, COLOURS.kinetic, floor);
  }
  drawLegend(context, width, [["heating mode", COLOURS.thermal], ["wind mode", COLOURS.kinetic]]);
  if (!windEverOn) {
    context.fillStyle = COLOURS.faint;
    context.textAlign = "center";
    context.textBaseline = "middle";
    const middleX = (axes.box.left + axes.box.right) / 2;
    const middleY = (axes.box.top + axes.box.bottom) / 2;
    context.fillText("the wind mode never switches on for this galaxy", middleX, middleY);
  }
}

// ---- 3c · the model's gauge ----------------------------------------------------------------------

// C. I draw the model's chance of quenching as a half-circle gauge, next to the player's guess.
// Runs on every frame while the gauge is on screen (the needle sweeps up as state.progress grows).
export function drawGauge(canvas, game, galaxy, state) {
  const { context, width, height } = setupCanvas(canvas);
  // the centre and radius of the half circle
  const gauge = {
    centreX: width * 0.36,
    centreY: height * 0.82,
    radius: Math.min(width * 0.3, height * 0.68),
  };
  drawGaugeArc(context, gauge);
  drawModelThresholdMark(context, gauge, game.threshold);
  drawGaugeNeedleOrQuestionMark(context, gauge, galaxy, state);
  drawPlayerGuess(context, width, height, state.guess);
}

// I give the point at a distance from the gauge's centre, at an angle. Runs inside the gauge helpers.
// ? Angles go from PI (left, 0 %) to 2 PI (right, 100 %): the upper half circle.
function pointOnGauge(gauge, distance, angle) {
  return [gauge.centreX + distance * Math.cos(angle), gauge.centreY + distance * Math.sin(angle)];
}

// I draw the background arc of the gauge, blue on the left turning red on the right.
// Runs first inside drawGauge.
function drawGaugeArc(context, gauge) {
  context.lineWidth = 18;
  context.lineCap = "butt";
  const pieces = 60;                                     // I draw the arc in 60 small pieces, each a little redder
  for (let piece = 0; piece < pieces; piece++) {
    const startAngle = Math.PI + (piece / pieces) * Math.PI;
    const endAngle = Math.PI + ((piece + 1) / pieces) * Math.PI;
    const redness = piece / (pieces - 1);
    context.strokeStyle = mixColours(COLOURS.forming, COLOURS.quenched, redness, 0.35);
    context.beginPath();
    context.arc(gauge.centreX, gauge.centreY, gauge.radius, startAngle, endAngle + 0.002);   // a tiny overlap hides the seams
    context.stroke();
  }
}

// I draw the small tick for the model's threshold (above it the model says "switches off"), its
// label, and the "0 %" and "100 %" labels at the two ends. Runs inside drawGauge, after the arc.
function drawModelThresholdMark(context, gauge, threshold) {
  const thresholdAngle = Math.PI + threshold * Math.PI;
  const [innerX, innerY] = pointOnGauge(gauge, gauge.radius - 14, thresholdAngle);
  const [outerX, outerY] = pointOnGauge(gauge, gauge.radius + 14, thresholdAngle);
  const [labelX, labelY] = pointOnGauge(gauge, gauge.radius + 26, thresholdAngle);
  context.strokeStyle = "rgba(255,255,255,0.6)";
  context.lineWidth = 2;
  context.beginPath();
  context.moveTo(innerX, innerY);
  context.lineTo(outerX, outerY);
  context.stroke();
  context.fillStyle = COLOURS.faint;
  context.textAlign = "center";
  context.textBaseline = "bottom";
  context.fillText("model's line", labelX, labelY);
  context.textBaseline = "top";
  context.fillText("0 %", gauge.centreX - gauge.radius, gauge.centreY + 14);
  context.fillText("100 %", gauge.centreX + gauge.radius, gauge.centreY + 14);
}

// Before the reveal I draw a big "?"; once revealed, the needle sweeps up to the model's chance as
// state.progress goes from 0 to 1, with the chance written in large type. Runs inside drawGauge.
function drawGaugeNeedleOrQuestionMark(context, gauge, galaxy, state) {
  context.textAlign = "center";
  context.textBaseline = "alphabetic";
  if (!state.revealed) {
    context.fillStyle = COLOURS.text;
    context.font = "600 34px 'Segoe UI', system-ui, sans-serif";
    context.fillText("?", gauge.centreX, gauge.centreY - 8);
    context.font = CHART_FONT;
    context.fillStyle = COLOURS.faint;
    context.fillText("hidden until you guess", gauge.centreX, gauge.centreY + 32);
    return;
  }
  const shownChance = galaxy.model_probability * state.progress;
  const needleAngle = Math.PI + shownChance * Math.PI;
  const [tipX, tipY] = pointOnGauge(gauge, gauge.radius - 6, needleAngle);
  context.strokeStyle = "#fff";
  context.lineWidth = 3;
  context.beginPath();
  context.moveTo(gauge.centreX, gauge.centreY);
  context.lineTo(tipX, tipY);
  context.stroke();
  context.fillStyle = "#fff";
  context.beginPath();
  context.arc(gauge.centreX, gauge.centreY, 6, 0, 2 * Math.PI);
  context.fill();
  context.font = "600 30px 'Segoe UI', system-ui, sans-serif";
  context.fillText(`${percent(shownChance)}`, gauge.centreX, gauge.centreY - gauge.radius * 0.35);
  context.font = CHART_FONT;
  context.fillStyle = COLOURS.faint;
  context.fillText("model's chance of switching off", gauge.centreX, gauge.centreY + 32);
}

// I write the player's guess on the right of the gauge ("not yet" before they choose).
// Runs last inside drawGauge.
function drawPlayerGuess(context, width, height, guess) {
  const guessX = width * 0.78;
  context.textAlign = "center";
  context.fillStyle = COLOURS.faint;
  context.font = CHART_FONT;
  context.fillText("your guess", guessX, height * 0.3);
  context.font = "600 18px 'Segoe UI', system-ui, sans-serif";
  if (guess) {
    if (guess === "off") {
      context.fillStyle = COLOURS.quenched;
      context.fillText("switches off", guessX, height * 0.3 + 26);
    } else {
      context.fillStyle = COLOURS.forming;
      context.fillText("keeps forming", guessX, height * 0.3 + 26);
    }
  } else {
    context.fillStyle = COLOURS.text;
    context.fillText("not yet", guessX, height * 0.3 + 26);
  }
}

// ---- 3d · the small curve under the 3D time bar --------------------------------------------------

// I draw the small star-formation (ssfr) curve under the 3D time bar. Across, it goes by snapshot
// number (firstSnapshot to lastSnapshot), with the same inset as the slider's thumb so the two line
// up; the cursor is the snapshot shown. Runs whenever the 3D view's time bar moves.
export function drawTimeCurve(canvas, game, galaxy, firstSnapshot, lastSnapshot, cursor, snapshotsIn3d, inset = 8) {
  const { context, width, height } = setupCanvas(canvas);
  const series = galaxy.series;

  // the log range: from 10^-13 up to at least 10^-9
  // (1e-12 keeps Math.max safe when every value is zero; the 0.2 leaves a little room above the top)
  const lowestPower = -13;
  const positiveSsfr = series.ssfr.filter((value) => value > 0);
  const highestValue = Math.max(...positiveSsfr, 1e-12);
  const highestPower = Math.max(-9, Math.ceil(Math.log10(highestValue) + 0.2));

  // across: by snapshot number (when the bar holds a single snapshot I divide by 1, not by 0)
  let snapshotSpan = lastSnapshot - firstSnapshot;
  if (!snapshotSpan) {
    snapshotSpan = 1;
  }
  const toX = (snapshot) => inset + ((snapshot - firstSnapshot) / snapshotSpan) * (width - 2 * inset);
  const toY = (value) => height - 4 - ((Math.log10(Math.max(value, LOWEST_SSFR)) - lowestPower) / (highestPower - lowestPower)) * (height - 10);
  const quenchedY = toY(game.quenched_ssfr);

  drawTimeCurveQuenchedBand(context, width, height, inset, quenchedY);
  drawTimeCurveBet(context, height, game.decision_snapshot, firstSnapshot, lastSnapshot, toX);

  // the curve, steel blue above the switched-off line and crimson below it
  const points = [];
  for (let index = 0; index < series.snap.length; index++) {
    const snapshot = series.snap[index];
    if (snapshot >= firstSnapshot && snapshot <= lastSnapshot) {
      points.push([toX(snapshot), toY(series.ssfr[index])]);
    }
  }
  strokePathInsideRectangle(context, { x: 0, y: 0, width, height: quenchedY }, COLOURS.forming, 1.8, points);
  strokePathInsideRectangle(context, { x: 0, y: quenchedY, width, height: height - quenchedY }, COLOURS.quenched, 1.8, points);

  // the moments that exist in 3D (small dots at the bottom), and the one shown (an upright line)
  context.fillStyle = "rgba(238,241,255,0.45)";
  for (const snapshot of snapshotsIn3d) {
    context.beginPath();
    context.arc(toX(snapshot), height - 2, 1.6, 0, 2 * Math.PI);
    context.fill();
  }
  const cursorX = toX(cursor);
  context.strokeStyle = "rgba(238,241,255,0.85)";
  context.lineWidth = 1;
  context.beginPath();
  context.moveTo(cursorX, 0);
  context.lineTo(cursorX, height);
  context.stroke();

  drawTimeCurveCursorDot(context, series, cursor, cursorX, toY, quenchedY);
}

// I draw the faint crimson band under the "switched off" line of the small curve, the dashed line
// and its label. Runs inside drawTimeCurve.
function drawTimeCurveQuenchedBand(context, width, height, inset, quenchedY) {
  context.fillStyle = "rgba(224,69,90,0.10)";
  context.fillRect(inset, quenchedY, width - 2 * inset, height - quenchedY);
  context.strokeStyle = "rgba(224,69,90,0.7)";
  context.setLineDash([4, 3]);
  context.lineWidth = 1;
  context.beginPath();
  context.moveTo(inset, quenchedY);
  context.lineTo(width - inset, quenchedY);
  context.stroke();
  context.setLineDash([]);
  context.font = "11px Figtree, 'Segoe UI', sans-serif";
  context.fillStyle = "rgba(224,69,90,0.9)";
  context.textAlign = "right";
  context.textBaseline = "top";
  context.fillText("switched off", width - inset - 2, quenchedY + 2);
}

// I mark the player's bet on the small curve, only if it lies inside the bar's range.
// Runs inside drawTimeCurve.
function drawTimeCurveBet(context, height, betSnapshot, firstSnapshot, lastSnapshot, toX) {
  const betInsideBar = betSnapshot >= firstSnapshot && betSnapshot <= lastSnapshot;
  if (!betInsideBar) {
    return;
  }
  context.strokeStyle = "rgba(238,241,255,0.3)";
  context.setLineDash([2, 3]);
  context.beginPath();
  context.moveTo(toX(betSnapshot), 2);
  context.lineTo(toX(betSnapshot), height - 2);
  context.stroke();
  context.setLineDash([]);
  context.fillStyle = "rgba(238,241,255,0.55)";
  context.textAlign = "left";
  context.textBaseline = "top";
  context.fillText("your bet", toX(betSnapshot) + 4, 1);
}

// I draw the dot on the small curve at the cursor: crimson under the line, blue above it.
// Runs last inside drawTimeCurve.
function drawTimeCurveCursorDot(context, series, cursor, cursorX, toY, quenchedY) {
  // indexBefore and indexAfter are the snapshots on each side of the cursor
  // ! When no snapshot is after the cursor, findIndex gives -1 and indexBefore ends at 0: kept as it was.
  const indexBefore = Math.max(0, series.snap.findIndex((snapshot) => snapshot > cursor) - 1);
  const indexAfter = Math.min(series.snap.length - 1, indexBefore + 1);
  let share = 0;
  if (series.snap[indexAfter] !== series.snap[indexBefore]) {
    share = (cursor - series.snap[indexBefore]) / (series.snap[indexAfter] - series.snap[indexBefore]);
  }
  // * I blend the two values in log space, like the curve itself
  const logBefore = Math.log10(Math.max(series.ssfr[indexBefore], LOWEST_SSFR));
  const logAfter = Math.log10(Math.max(series.ssfr[indexAfter], LOWEST_SSFR));
  const logAtCursor = logBefore + share * (logAfter - logBefore);
  const cursorY = toY(10 ** logAtCursor);
  if (cursorY > quenchedY) {
    context.fillStyle = COLOURS.quenched;                // under the line (lower on screen): crimson
  } else {
    context.fillStyle = COLOURS.forming;
  }
  context.beginPath();
  context.arc(cursorX, cursorY, 3.5, 0, 2 * Math.PI);
  context.fill();
}

// ---- 3e · fuel left ------------------------------------------------------------------------------

// B. I draw the fuel left: the galaxy's star-forming gas (all its gas when the data has no
// star-forming gas) as a share of what it had at the first snapshot, on a plain linear scale. The
// moment the galaxy switches off is marked in crimson once the film reaches it.
// Runs on every frame of the film when this chart is shown.
export function drawFuel(canvas, game, galaxy, cursor) {
  const { context, width, height } = setupCanvas(canvas);
  const series = galaxy.series;
  // star-forming gas when the data has it and the galaxy starts with some; otherwise all its gas
  const useStarFormingGas = Boolean(series.mgas_sf && series.mgas_sf[0] > 0);
  let gas = series.mgas;
  if (useStarFormingGas) {
    gas = series.mgas_sf;
  }
  // 100 % = the gas at the first snapshot
  let startingGas = Math.max(...gas, 1);
  if (gas[0] > 0) {
    startingGas = gas[0];
  }
  const gasPercent = gas.map((value) => (100 * value) / startingGas);
  // the top of the chart: a round 50 %, at least 100 % and at most 400 %
  const roundedUp = Math.ceil(Math.max(...gasPercent) / 50) * 50;
  const topPercent = Math.min(400, Math.max(100, roundedUp));

  // the same box and time axis as the log charts, but with a plain linear y axis
  const box = chartBox(width, height);
  const time = timeScale(box, series);
  const toX = time.toX;
  const toY = (value) => box.bottom - (value / topPercent) * (box.bottom - box.top);

  drawFuelGrid(context, box, toY, topPercent, height);
  let yTitle = "gas left";
  if (useStarFormingGas) {
    yTitle = "star-forming gas left";
  }
  drawTimeAxisAndTitles(context, box, time, yTitle);
  drawDecisionLine(context, { box, toX }, series, game.decision_snapshot);

  // the switch-off moment's x, only once the film is there (null otherwise)
  const switchOffIndex = findSwitchOffIndex(series.ssfr, game.quenched_ssfr);
  let switchOffX = null;
  if (switchOffIndex >= 0 && cursor <= series.lookback[switchOffIndex] + TINY) {
    switchOffX = toX(series.lookback[switchOffIndex]);
  }

  // the line, up to the cursor; after the switch-off moment it turns crimson
  const points = fuelPointsUpToCursor(series.lookback, gasPercent, cursor, toX, toY);
  // * Two clipped passes: purple left of the switch-off moment, crimson right of it.
  // * With no moment, the split is at the right edge, so the crimson part is empty.
  let splitX = width;
  if (switchOffX !== null) {
    splitX = switchOffX;
  }
  const passes = [
    { from: 0, to: splitX, colour: COLOURS.gas },
    { from: splitX, to: width, colour: COLOURS.quenched },
  ];
  for (const pass of passes) {
    if (pass.to <= pass.from) {
      continue;                                          // an empty side: nothing to draw
    }
    const column = { x: pass.from, y: 0, width: pass.to - pass.from, height };
    strokePathInsideRectangle(context, column, pass.colour, 2.2, points);
  }
  if (points.length) {
    const [headX, headY] = points[points.length - 1];
    let headColour = COLOURS.gas;
    if (switchOffX !== null && headX > switchOffX) {
      headColour = COLOURS.quenched;
    }
    drawDot(context, headX, headY, headColour);
  }
  if (switchOffX !== null) {
    drawSwitchOffMark(context, box, switchOffX);
  }
}

// I draw the fuel chart's grid lines and their percent labels. Runs inside drawFuel.
function drawFuelGrid(context, box, toY, topPercent, height) {
  context.lineWidth = 1;
  context.textAlign = "right";
  context.textBaseline = "middle";
  let step = 100;
  if (topPercent <= 200) {
    step = 50;
  }
  for (let value = 0; value <= topPercent + TINY; value += step) {
    // the 100 % line (the starting amount) is a little brighter than the others
    if (value === 100) {
      context.strokeStyle = "rgba(238,241,255,0.22)";
    } else {
      context.strokeStyle = COLOURS.grid;
    }
    context.beginPath();
    context.moveTo(box.left, toY(value));
    context.lineTo(box.right, toY(value));
    context.stroke();
    // on a short chart I label only every 100 %
    if (value % 100 === 0 || height > SHORT_CHART_HEIGHT) {
      context.fillStyle = COLOURS.faint;
      context.fillText(`${value} %`, box.left - 6, toY(value));
    }
  }
}

// I give the [x, y] pixel points of the fuel line up to the cursor: every snapshot the film has
// reached, then one last point at the cursor. Runs inside drawFuel.
function fuelPointsUpToCursor(lookbacks, gasPercent, cursor, toX, toY) {
  const points = [];
  for (let index = 0; index < gasPercent.length; index++) {
    // points the film has reached
    if (lookbacks[index] >= cursor - TINY) {
      points.push([toX(lookbacks[index]), toY(gasPercent[index])]);
      continue;
    }
    if (index > 0) {
      // then one last point at the cursor, part of the way to the next snapshot (linear here)
      const share = (lookbacks[index - 1] - cursor) / (lookbacks[index - 1] - lookbacks[index]);
      points.push([toX(cursor), toY(gasPercent[index - 1] + share * (gasPercent[index] - gasPercent[index - 1]))]);
    }
    break;
  }
  return points;
}

// I draw the crimson dashed upright line at the switch-off moment and its label. Runs last inside
// drawFuel, once the film has reached that moment.
function drawSwitchOffMark(context, box, switchOffX) {
  context.strokeStyle = COLOURS.quenched;
  context.setLineDash([5, 4]);
  context.beginPath();
  context.moveTo(switchOffX, box.top);
  context.lineTo(switchOffX, box.bottom);
  context.stroke();
  context.setLineDash([]);
  context.fillStyle = COLOURS.quenched;
  // near the right edge I write the label on the left of the line, so it stays inside the chart
  const nearRightEdge = switchOffX > box.right - 90;
  let labelX = switchOffX + 6;
  context.textAlign = "left";
  if (nearRightEdge) {
    labelX = switchOffX - 6;
    context.textAlign = "right";
  }
  context.textBaseline = "top";
  context.fillText("switched off", labelX, box.top);
}

// ---- 3f · distance to the big galaxy -------------------------------------------------------------

// C. Satellites only: I draw the distance to the central galaxy of its group, in units of the
// group's radius (R200c; 1 = the edge of the group), so the dive into the big galaxy's hot gas can
// be seen. Runs on every frame of the film when this chart is shown.
export function drawDistance(canvas, game, galaxy, cursor) {
  const { context, width, height } = setupCanvas(canvas);
  const series = galaxy.series;
  const distances = series.host_dist_r200;
  const knownDistances = distances.filter((distance) => !isMissing(distance));
  // the top: 10 % above the largest distance, rounded up to a half, and at least 1.5
  const topDistance = Math.max(1.5, Math.ceil(Math.max(...knownDistances) * 1.1 * 2) / 2);
  const box = chartBox(width, height);
  const time = timeScale(box, series);
  const toX = time.toX;
  const toY = (value) => box.bottom - (value / topDistance) * (box.bottom - box.top);

  drawDistanceGrid(context, box, toY, topDistance);
  drawTimeAxisAndTitles(context, box, time, "distance to the big galaxy");
  drawDecisionLine(context, { box, toX }, series, game.decision_snapshot);
  drawDistancePath(context, series.lookback, distances, cursor, toX, toY);
}

// I draw the distance chart's grid lines with their labels, and the dashed "edge of the group" line.
// Runs inside drawDistance.
function drawDistanceGrid(context, box, toY, topDistance) {
  context.lineWidth = 1;
  context.textAlign = "right";
  context.textBaseline = "middle";
  let step = 1;
  if (topDistance <= 2) {
    step = 0.5;
  }
  for (let value = 0; value <= topDistance + TINY; value += step) {
    context.strokeStyle = COLOURS.grid;
    context.beginPath();
    context.moveTo(box.left, toY(value));
    context.lineTo(box.right, toY(value));
    context.stroke();
    context.fillStyle = COLOURS.faint;
    context.fillText(String(value), box.left - 6, toY(value));
  }
  // the edge of the group
  context.strokeStyle = "rgba(238,241,255,0.45)";
  context.setLineDash([5, 4]);
  context.beginPath();
  context.moveTo(box.left, toY(1));
  context.lineTo(box.right, toY(1));
  context.stroke();
  context.setLineDash([]);
  context.fillStyle = COLOURS.text;
  context.textAlign = "right";
  context.textBaseline = "bottom";
  context.fillText("edge of the group", box.right - 4, toY(1) - 3);
}

// I draw the satellite's path, only where the galaxy is a satellite, up to the cursor, with a dot
// at its head. Runs last inside drawDistance.
function drawDistancePath(context, lookbacks, distances, cursor, toX, toY) {
  context.strokeStyle = COLOURS.satellite;
  context.lineWidth = 2.2;
  let lastPoint = null;
  context.beginPath();
  for (let index = 0; index < distances.length; index++) {
    const distance = distances[index];
    const lookback = lookbacks[index];
    if (lookback < cursor - TINY) {                     // past the cursor: I finish with a piece up to it, then stop
      if (lastPoint && !isMissing(distance) && index > 0) {
        const share = (lookbacks[index - 1] - cursor) / (lookbacks[index - 1] - lookback);
        const distanceAtCursor = distances[index - 1] + share * (distance - distances[index - 1]);
        context.lineTo(toX(cursor), toY(distanceAtCursor));
        lastPoint = [toX(cursor), toY(distanceAtCursor)];
      }
      break;
    }
    if (isMissing(distance)) {
      lastPoint = null;                                  // not a satellite here: a gap in the line
      continue;
    }
    if (lastPoint) {
      context.lineTo(toX(lookback), toY(distance));
    } else {
      context.moveTo(toX(lookback), toY(distance));     // after a gap I start a new piece
    }
    lastPoint = [toX(lookback), toY(distance)];
  }
  context.stroke();
  if (lastPoint) {
    drawDot(context, lastPoint[0], lastPoint[1], COLOURS.satellite);
  }
}
