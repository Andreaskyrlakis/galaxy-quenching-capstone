// ==================================================================================================
// # FILE: viewer3d.js  ·  PART 3 · DRAWING (with its settings in part 0)
// #   The 3D view of one galaxy, moment by moment. I read a copy of the real gas cells and star
// #   particles from small binary files (written by src/game_assets.py): about 15,000 of each for the
// #   normal view, up to 150,000 of each ("cloud_full_*") for the full-screen view. Each particle
// #   becomes a soft round sprite as big as it really is in the simulation. Between two moments the two
// #   clouds fade into each other: no particle is moved or invented.
// #   Read it after: game.js and screens/4h-view3d.js.   It is used by: screens/4h-view3d.js (class
// #   GalaxyViewer) and screens/4g-fullscreen.js (setFull).
// ==================================================================================================

// Map of this file
//   0.  SETTINGS        the libraries, the size of one particle in the files, light, framing, glide, meter
//   3a. particle colour and light   starColour, starWeight, gasWeight, gasColour
//   3b. shaders                     FLAT_VERTEX, VERTEX, FRAGMENT (the sprites), METER, TONEMAP
//   3c. the viewer: renderer, scene, camera, draw loop, sizes
//                                   constructor, makeRenderer, makeCameraAndControls, makeToneMapPass,
//                                   makeExposureMeter, setStartingState, watchSize, startDrawLoop, drawFrame,
//                                   setFull, pixelRatio, pixelsPerUnit, resize, fitDistance
//   3d. the opening glide           pose, startIntro, stepIntro, endIntro
//   3e. light metering (exposure)   readMeter, wantedExposure, calibrate, drawAndMeter, measureLight,
//                                   holdExposure, releaseExposure
//   3f. framing a galaxy            replay, measure (+ valueAtShare, meanLight, shareInsideRadius)
//   3g. loading the clouds (data)   get, startDownload, load, evict, clear (+ removeCloudFromCard)
//   3h. showing clouds              display
//   3i. reading a binary cloud      build, readParticles, gasShareOf, placeFirstCloud, makeParticleGroup
//                                   (+ makeEmptyKind)
//   3j. options from the page       recolour, set
//   What the page uses: new GalaxyViewer(container, bar), load, get, display, clear, replay, setFull, set,
//   holdExposure, releaseExposure, and the fields full and failed (and frame.counts on a cloud).

// ==================================================================================================
// # 0 · SETTINGS
// #   The libraries, the layout of one particle in the binary files, and the numbers the look was
// #   tuned with: light, framing, the opening glide and the exposure meter.
// ==================================================================================================

import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";

// ---- 0a · the binary files and the graphics card's memory ----------------------------------------

// ! One particle takes exactly 10 bytes in the file: int16 x, y, z, uint8 kind, uint8 value,
// ! uint16 size (in 0.01 kpc). It must match cloud() in src/game_assets.py.
const RECORD = 10;
// the number of particles of each kind the brightness below was tuned for
const REFERENCE = 15000;
// gas mass / stellar mass of a typical galaxy of the game (the median of the pool)
const GAS_RATIO_REF = 4;
// * Light: the stars of every galaxy shine with the same total light (so every galaxy can be seen). Its gas
// * shines with the square root of its real gas mass compared with its stars at that moment, so a gas-poor
// * galaxy looks gas-poor (but its gas can still be seen). Each particle carries an equal share of its kind's light.
// clouds I keep ready on the graphics card: all 13 saved moments and two more (others are rebuilt when needed)
const KEEP = 15;

// ---- 0b · the light of one particle --------------------------------------------------------------

// * A star particle's light follows its real age, as a stellar population fades: about age^-0.6, so young
// * stars shine several times more than old ones. A galaxy that stops making stars therefore dims as its stars age.
const STAR_FADE = 0.6;
// * Gas that is forming stars glows, up to 1 + GAS_GLOW times, by its real star-formation rate, so a galaxy
// * that stops forming stars loses its glow and dims.
const GAS_GLOW = 4;

// ---- 0c · framing and the opening glide ----------------------------------------------------------

// * Framing: the camera looks at the galaxy from 27 degrees above its disc, from the distance at which 80 % of
// * its stars fill FILL of the free part of the view (the part above the time bar), so small and large galaxies
// * fill it alike.
const VIEW_DIR = new THREE.Vector3(0, 0.28, 0.55).normalize();   // the direction the camera looks from
const FILL = 0.8;
// the starting exposure, before the meter has measured anything
const EXPOSURE = 1.35;
// The opening: the camera glides in from further out and higher above the disc while the light comes up.
const INTRO_MS = 2800;       // how long the glide lasts, in milliseconds
const INTRO_FAR = 2.7;       // it starts 2.7 times further out than the resting view
const INTRO_HIGHER = 0.55;   // ... this much higher above the disc (in radians)
const INTRO_TURN = -0.85;    // ... and turned this much around it (in radians)
// visitors who ask their system for less motion get no glide
const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---- 0d · the exposure meter ---------------------------------------------------------------------

// the meter's picture is METER_N x METER_N pixels (128 x 128)
const METER_N = 128;
// I read the meter every 300 ms
const METER_MS = 300;
// the brightest 1.5 % of the view (from 98.5 % of the sorted pixels) is brought to 85 % white
const CORE = 0.985;
const CORE_LEVEL = 1.9;
// * ... and a sparse galaxy (a bright core with lone points around it) is lifted until its typical lit point
// * shows, at most 4 times brighter: its core then turns white, as a long exposure would show it.
const BODY_LEVEL = 0.3;
const LIFT_MAX = 4;
// * While the time bar plays, the exposure is held at its value at the start of playback, so a galaxy that fades
// * looks dimmer (and turns golden as its stars age). The meter may still lower it, or raise it by at most
// * LOCK_LIFT (15 %), so that a galaxy that switches off never turns nearly black. A zoom of more than LOCK_ZOOM
// * (12 %) or a new size of view lets it adapt again.
const LOCK_LIFT = 1.15;
const LOCK_ZOOM = 0.12;
// the lowest and highest exposure, for a view of REF_AREA; a bigger view spreads the same light over more pixels
const EXPOSURE_RANGE = [0.2, 12];
// CSS pixels: the laptop view the light was tuned on
const REF_AREA = 760 * 560;

// ==================================================================================================
// # 3 · DRAWING: the 3D galaxy
// #   Every particle becomes a soft sprite on the graphics card (WebGL, through three.js). The sprites
// #   add up their light in a high-range picture, a meter measures how bright it is, and a last pass
// #   tone-maps it to the screen, so dense cores stay readable instead of burning out to white.
// ==================================================================================================

// ---- 3a · particle colour and light --------------------------------------------------------------

// The colour of a star particle: young stars blue-white, old stars gold (age class 0..255 = 0 to 12 Gyr).
// Runs for every star particle when a cloud is read (build).
function starColour(ageClass) {
  // fully gold from 60 % of the age scale (about 7 Gyr)
  const towardsOld = Math.min(1, ageClass / 255 / 0.6);
  // red, green, blue between 0 and 1
  const young = [0.62, 0.75, 1.0];
  const old = [1.0, 0.78, 0.5];
  return young.map((youngValue, channel) => youngValue + towardsOld * (old[channel] - youngValue));
}

// The light of a star particle by its real age (see STAR_FADE). Runs for every star particle when a cloud is read.
function starWeight(ageClass) {
  const ageGyr = (ageClass / 255) * 12;   // age class 0..255 = 0 to 12 Gyr
  // I keep the age at 0.05 Gyr or more, so the newest stars do not get an endless light
  return Math.pow(Math.max(ageGyr, 0.05), -STAR_FADE);
}

// The light of a gas cell by its star formation (see GAS_GLOW). Runs for every gas cell when a cloud is read.
function gasWeight(starFormationClass) {
  if (starFormationClass > 0) {
    return 1 + GAS_GLOW * (0.4 + 0.6 * (starFormationClass / 255));
  }
  return 1;
}

// The colour of a gas cell: plain purple, or (byStarFormation, the "star formation" option) dark blue when it
// forms no stars and orange to red the more it forms. Runs when a cloud is read, and again when the option changes.
function gasColour(starFormationClass, byStarFormation) {
  if (!byStarFormation) return [0.78, 0.42, 0.85];
  if (starFormationClass === 0) return [0.25, 0.3, 0.55];   // not forming stars
  const share = starFormationClass / 255;
  return [1.0, 0.75 - 0.25 * share, 0.45 - 0.3 * share];
}

// ---- 3b · shaders --------------------------------------------------------------------------------
// ? A shader is a small program that runs on the graphics card. The text inside these strings is GLSL, not
// ? JavaScript. I only added // comments inside them; the code itself is the one the look was tuned with.

// The flat vertex shader of the full-screen passes (tone mapping and meter): one square that fills the screen.
// ! It is all on one line, so it must never get a // comment (it would hide the rest of the line).
const FLAT_VERTEX = "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";

// VERTEX runs once per particle: it places the sprite on screen and sets its size in pixels
const VERTEX = `
  attribute float size;
  attribute vec3 colour;
  attribute float light;
  uniform float pixelsPerUnit;
  uniform float sizeScale;
  uniform float pixelRatio;
  varying vec3 vColour;
  varying float vFade;
  varying float vLight;
  void main() {
    vLight = light;
    // the particle's position as seen from the camera (mv.z is minus its distance)
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    // its real size in pixels: the further away, the smaller
    float px = sizeScale * size * pixelsPerUnit / -mv.z;
    gl_PointSize = clamp(px, 1.6 * pixelRatio, 256.0);
    // a sprite spread over more pixels is fainter per pixel (a big, diffuse gas cell stays a faint haze)
    vFade = min(1.0, 36.0 * pixelRatio * pixelRatio / (gl_PointSize * gl_PointSize));
    vColour = colour;
    gl_Position = projectionMatrix * mv;
  }`;

// FRAGMENT runs once per pixel of each sprite: a soft round blob whose light is added to the picture
const FRAGMENT = `
  uniform float opacity;
  uniform float fade;
  uniform float weighted;   // 1: light by age and star formation; 0: every particle alike (to calibrate the meter)
  uniform float wMean;      // the mean weight of the galaxy's first cloud (opacity is divided by it)
  varying vec3 vColour;
  varying float vFade;
  varying float vLight;
  void main() {
    vec2 d = gl_PointCoord - vec2(0.5);
    float r2 = dot(d, d) * 4.0;          // 0 at the centre, 1 at the edge
    if (r2 > 1.0) discard;
    // the sprite's shape and its size fading keep the crisp look the view was tuned on; its light is linear in
    // opacity and fade (added as is, ONE + ONE), so a crossfade between two moments keeps the picture's light
    float shape = exp(-3.0 * r2) * (1.0 - r2 * r2) * vFade;
    float a = shape * shape * opacity * fade * mix(wMean, vLight, weighted);
    gl_FragColor = vec4(vColour * a, a);
  }`;

// METER: the exposure meter. It writes the brightness of a small copy of the picture, on a log scale (2^-20 to
// 2^4), into the red byte. I read it back a few times a second so that every galaxy, at any size of view and
// any zoom, shows its bright core alike.
const METER = `
  uniform sampler2D hdr;
  varying vec2 vUv;
  void main() {
    // the brightness of the pixel, as the eye weighs red, green and blue
    float l = dot(texture2D(hdr, vUv).rgb, vec3(0.2126, 0.7152, 0.0722));
    // log2 of it, from -20..4 squeezed into 0..1
    gl_FragColor = vec4(clamp((log2(max(l, 1e-7)) + 20.0) / 24.0, 0.0, 1.0), 0.0, 0.0, 1.0);
  }`;

// TONEMAP: light is compressed on its brightness only, so colours keep their hue; the very brightest parts
// fade towards white, as on a long-exposure photograph
const TONEMAP = `
  uniform sampler2D hdr;
  uniform float exposure;
  varying vec2 vUv;
  void main() {
    vec3 c = texture2D(hdr, vUv).rgb;
    // the brightness of the pixel, and the same brightness compressed into 0..1
    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float lt = 1.0 - exp(-exposure * l);
    vec3 col = c * (lt / max(l, 1e-5));
    // the brightest parts turn a little towards white
    col = mix(col, vec3(lt), smoothstep(0.75, 1.0, lt) * 0.55);
    gl_FragColor = vec4(pow(clamp(col, 0.0, 1.0), vec3(0.92)), 1.0);
  }`;

// ---- 3f/3g/3i · small helpers used by the viewer below -------------------------------------------

// The value a share of the way up a sorted list (share 0.8: 80 % of the list is below it), or 0 for an empty list.
// Runs when a galaxy is framed (measure).
function valueAtShare(sortedList, share) {
  if (!sortedList.length) return 0;
  return sortedList[Math.floor(sortedList.length * share)];
}

// The mean light weight of one kind's particles (1 when there are none). Runs when a galaxy is framed.
function meanLight(kind) {
  let total = 0;
  for (let index = 0; index < kind.k; index++) total += kind.light[index];
  if (!kind.k) return 1;
  return total / kind.k;
}

// The share of one kind's particles that lie within a radius of the centre (at least 1 %).
// Runs when a galaxy is framed.
function shareInsideRadius(kind, radius) {
  let inside = 0;
  for (let index = 0; index < kind.k; index++) {
    const distance = Math.hypot(kind.pos[3 * index], kind.pos[3 * index + 1], kind.pos[3 * index + 2]);
    if (distance < radius) inside += 1;
  }
  return Math.max(0.01, inside / kind.k);
}

// Empty arrays for one kind of particle: positions and colours (3 numbers each), size, light and the raw value
// byte; k counts the particles filled in so far. Runs twice (gas, stars) each time a cloud is read.
function makeEmptyKind(count) {
  return {
    pos: new Float32Array(count * 3),
    col: new Float32Array(count * 3),
    size: new Float32Array(count),
    light: new Float32Array(count),
    raw: new Uint8Array(count),
    k: 0,
  };
}

// Take a cloud's groups of points out of the scene and free their memory on the graphics card.
// Runs when a cloud is forgotten (evict) or every cloud is (clear).
function removeCloudFromCard(scene, cloud) {
  for (const group of Object.values(cloud.groups)) {
    scene.remove(group);
    group.geometry.dispose();
    group.material.dispose();
  }
}

export class GalaxyViewer {
  // ---- 3c · the viewer: renderer, scene, camera, draw loop, sizes ------------------------------

  // I build the whole 3D view inside container; bar is the time bar over its bottom (the galaxy is centred
  // above it). Runs once, the first time the player opens the 3D view.
  // ! The order of the steps below is the order three.js needs: renderer, camera, buffers, then the loop.
  constructor(container, bar = null) {
    this.container = container;
    this.bar = bar;
    this.insets = { top: 0, bottom: 0 };
    this.extent = null;        // where the galaxy's stars are (set from its first cloud)
    this.intro = null;         // the opening glide, while it runs
    this.userMoved = false;    // once the visitor turns or zooms, the camera is theirs
    this.full = false;
    this.makeRenderer(container);
    this.makeCameraAndControls();
    this.makeToneMapPass();
    this.makeExposureMeter();
    this.setStartingState();
    this.watchSize(container, bar);
    this.resize();
    this.startDrawLoop();
  }

  // I make the WebGL renderer and put its canvas first in the container. Runs once, from the constructor.
  makeRenderer(container) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: "high-performance" });
    this.renderer.setClearColor(0x000000, 1);
    this.renderer.domElement.setAttribute("aria-label", "3D view of the galaxy: drag to turn, scroll or pinch to zoom");
    container.prepend(this.renderer.domElement);
    this.scene = new THREE.Scene();
  }

  // I make the camera and the mouse/touch controls around the galaxy. Runs once, from the constructor.
  makeCameraAndControls() {
    // a 45 degree field of view; the camera sees from 0.05 to 5000 kpc away
    this.camera = new THREE.PerspectiveCamera(45, 1, 0.05, 5000);
    // drag to turn and scroll to zoom around the galaxy; it also turns slowly on its own
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.06;
    this.controls.rotateSpeed = 0.6;
    this.controls.zoomSpeed = 0.7;
    this.controls.autoRotate = true;
    this.controls.autoRotateSpeed = 0.5;
    this.controls.enablePan = false;
    // Runs when the visitor starts to turn or zoom: from then on the camera is theirs.
    this.controls.addEventListener("start", () => {
      this.userMoved = true;
      this.endIntro();
      this.controls.autoRotate = false;
    });
  }

  // I make the high-range picture the sprites add up into, and the pass that tone-maps it to the screen.
  // Runs once, from the constructor.
  makeToneMapPass() {
    // * half-float pixels can hold light above 1; samples: 4 smooths the edges
    this.target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
    // the tone-map pass is one flat square that fills the screen, seen by a flat camera
    this.post = new THREE.Scene();
    this.postCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.tonemap = new THREE.ShaderMaterial({
      vertexShader: FLAT_VERTEX,
      fragmentShader: TONEMAP,
      uniforms: { hdr: { value: this.target.texture }, exposure: { value: EXPOSURE } },
      depthTest: false,
      depthWrite: false,
    });
    this.post.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.tonemap));
  }

  // I make the exposure meter (see METER): a small picture and the arrays I read it into.
  // Runs once, from the constructor.
  makeExposureMeter() {
    this.meter = new THREE.WebGLRenderTarget(METER_N, METER_N);
    this.meterScene = new THREE.Scene();
    const meterMaterial = new THREE.ShaderMaterial({
      vertexShader: FLAT_VERTEX,
      fragmentShader: METER,
      uniforms: { hdr: { value: this.target.texture } },
      depthTest: false,
      depthWrite: false,
    });
    this.meterScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), meterMaterial));
    this.meterPixels = new Uint8Array(METER_N * METER_N * 4);   // red, green, blue, alpha per meter pixel
    this.meterLevels = new Float32Array(METER_N * METER_N);
  }

  // I set the exposure, the options and the (empty) store of clouds. Runs once, from the constructor.
  setStartingState() {
    // the exposure: now (shown), target (wanted), next (when to read the meter), last (the last frame's time),
    // lock (the exposure held while playing), lockDist (the camera distance then), pendingAt (when to take the lock)
    this.exposure = { now: EXPOSURE, target: EXPOSURE, next: 0, last: 0, lock: null, lockDist: 0, pendingAt: 0 };
    this.size = { w: 0, h: 0 };
    this.introLight = 1;
    this.show = { stars: true, gas: true, bySf: false };   // the options the page can switch (see set)
    // the light of the earlier (squared) look, 0.6 squared and 6 squared, now linear
    this.starLight = 0.36;
    this.gasLight = 36;
    this.cache = new Map();                               // the clouds loaded or loading, by file url
    this.failed = new Set();                              // the urls that failed: I do not try them again
    this.shown = [];                                      // the clouds on screen now (one, or two during a crossfade)
  }

  // I ask to be told when the box, the time bar or the window changes size. Runs once, from the constructor.
  watchSize(container, bar) {
    const watch = new ResizeObserver(() => this.resize());
    watch.observe(container);
    if (bar) watch.observe(bar);
    window.addEventListener("resize", () => this.resize());
  }

  // I draw one frame now, then ask the browser for the next one, forever. Runs once, from the constructor.
  startDrawLoop() {
    const loop = () => {
      this.drawFrame();
      // ! requestAnimationFrame is asked for at the end of each frame, as before
      this.frame = requestAnimationFrame(loop);
    };
    loop();
  }

  // I draw one frame: the sprites into the high-range picture, the meter, the exposure, then the screen.
  // Runs once per screen frame, from the draw loop.
  drawFrame() {
    const now = performance.now();
    if (this.intro) this.stepIntro(now);
    this.controls.update();
    // 1. the sprites add their light into the high-range picture
    this.renderer.setRenderTarget(this.target);
    this.renderer.clear();
    this.renderer.render(this.scene, this.camera);
    if (this.exposure.lock) {
      const distance = this.camera.position.distanceTo(this.controls.target);
      const zoomChange = Math.abs(distance / this.exposure.lockDist - 1);
      if (zoomChange > LOCK_ZOOM) {
        this.releaseExposure();                             // the visitor zoomed: the exposure adapts again
      }
    }
    // 2. the meter, a few times a second
    if (this.calibratePending && this.shown.length && this.extent) this.calibrate();
    if (this.shown.length && now >= this.exposure.next) {
      this.exposure.next = now + METER_MS;
      this.measureLight();
    }
    // 3. the exposure eases towards its target (seconds since the last frame, at most 0.1)
    let lastFrameTime = this.exposure.last;
    if (!lastFrameTime) lastFrameTime = now;
    const seconds = Math.min(0.1, (now - lastFrameTime) / 1000);
    this.exposure.last = now;
    this.exposure.now += (this.exposure.target - this.exposure.now) * Math.min(1, seconds * 3);
    this.tonemap.uniforms.exposure.value = this.exposure.now * this.introLight;
    // 4. the tone-mapped picture goes to the screen (render target null = the screen)
    this.renderer.setRenderTarget(null);
    this.renderer.render(this.post, this.postCamera);
  }

  // I switch full screen on or off: the screen's own resolution, capped at 2x (the sprites are soft anyway).
  // Runs when the 3D view enters or leaves full screen (screens/4g-fullscreen.js).
  setFull(full) {
    this.full = full;
    this.resize();
  }

  // How many screen pixels I use per CSS pixel: at most 1.5 in the normal view, 2 in full screen.
  // Runs on every resize and when a cloud's sprites are made.
  pixelRatio() {
    let largest = 1.5;
    if (this.full) largest = 2;
    return Math.min(window.devicePixelRatio || 1, largest);
  }

  // How many pixels one kpc covers at distance 1 from the camera (the shader divides by the real distance).
  // Runs on every resize and when a cloud's sprites are made.
  pixelsPerUnit() {
    const height = this.renderer.domElement.height;
    return height / (2 * Math.tan((this.camera.fov * Math.PI) / 360));
  }

  // I fit the picture, the camera and every cloud's sprites to the size of the box.
  // Runs at the start and whenever the box, the time bar or the window changes size.
  resize() {
    const width = this.container.clientWidth;
    const height = this.container.clientHeight;
    if (!width || !height) return;                          // hidden: nothing to size
    if (width !== this.size.w || height !== this.size.h) {
      // a new size of view
      this.size = { w: width, h: height };
      this.releaseExposure();
    }
    const ratio = this.pixelRatio();
    this.renderer.setPixelRatio(ratio);
    this.renderer.setSize(width, height, false);
    this.target.setSize(Math.round(width * ratio), Math.round(height * ratio));
    this.camera.aspect = width / height;
    // the time bar covers the bottom of the view: the picture is shifted up so the galaxy sits in the middle of the rest
    let barTop = height;
    if (this.bar) barTop = this.bar.offsetTop;
    if (barTop > 0 && barTop < height) this.insets.bottom = height - barTop;
    else this.insets.bottom = 0;
    const shift = Math.round((this.insets.bottom - this.insets.top) / 2);
    if (shift) this.camera.setViewOffset(width, height, 0, shift, width, height);
    else this.camera.clearViewOffset();
    this.camera.updateProjectionMatrix();
    // every cloud already built gets the new pixel scale
    for (const entry of this.cache.values()) {
      if (!entry.frame) continue;
      for (const group of Object.values(entry.frame.groups)) {
        group.material.uniforms.pixelsPerUnit.value = this.pixelsPerUnit();
        group.material.uniforms.pixelRatio.value = ratio;
      }
    }
    // a new size (full screen, a turned phone) frames the galaxy again, unless the visitor has moved the camera
    if (this.extent && !this.userMoved && !this.intro) {
      // same direction from the centre, new distance
      const offset = this.camera.position.clone().sub(this.controls.target).setLength(this.fitDistance());
      this.camera.position.copy(this.controls.target).add(offset);
    }
  }

  // The distance at which the galaxy's stars fill FILL of the free part of the view, across and up-down.
  // Runs on a resize and on every step of the opening glide.
  fitDistance() {
    const width = this.container.clientWidth;
    const height = this.container.clientHeight;
    if (!width || !height) return this.lastFit || 20;       // hidden: keep the last framing
    const tanHalfView = Math.tan((this.camera.fov * Math.PI) / 360);   // tan of half the field of view
    // the free height, at least 40 % of the view
    const free = Math.max(height * 0.4, height - this.insets.top - this.insets.bottom);
    // half the view's height and width at distance 1
    const halfUp = tanHalfView * (free / height);
    const halfAcross = tanHalfView * (width / height);
    const tilt = Math.asin(VIEW_DIR.y);                     // the view is 27 degrees above the disc
    const radius = this.extent.r;
    const thickness = this.extent.z;
    // the galaxy's size seen from the tilted view: across, and up-down (the tilted disc plus its thickness)
    const across = radius;
    const upDown = radius * Math.sin(tilt) + thickness * Math.cos(tilt);
    // far enough back that both fit: the larger of the two distances
    this.lastFit = Math.max(across / (FILL * halfAcross), upDown / (FILL * halfUp));
    return this.lastFit;
  }

  // ---- 3d · the opening glide ------------------------------------------------------------------

  // Where the camera is on the opening glide: progress 0 far out and high above the disc, 1 the resting view.
  // Runs on every frame of the glide.
  pose(progress) {
    const eased = 1 - (1 - progress) ** 3;                  // ease out: fast at first, settling softly
    // the resting direction as angles (phi from the top, theta around); the glide starts higher and turned
    const rest = new THREE.Spherical().setFromVector3(VIEW_DIR);
    const distance = this.fitDistance() * (INTRO_FAR + (1 - INTRO_FAR) * eased);
    const phi = rest.phi - INTRO_HIGHER * (1 - eased);
    const theta = rest.theta + INTRO_TURN * (1 - eased);
    return new THREE.Vector3().setFromSphericalCoords(distance, phi, theta).add(this.controls.target);
  }

  // I start the opening glide (or jump straight to the resting view for visitors who asked for less motion).
  // Runs when a galaxy's first cloud is ready, and when the same galaxy is shown again (replay).
  startIntro() {
    this.releaseExposure();
    this.controls.target.set(0, 0, 0);                      // the camera looks at the galaxy's centre
    if (REDUCED) {
      // less motion: straight to the rest
      this.camera.position.copy(this.pose(1));
      this.endIntro();
      return;
    }
    this.intro = { t0: performance.now() };
    this.controls.autoRotate = false;
    this.stepIntro(this.intro.t0);
  }

  // I move the camera one step along the glide and bring the light up. Runs on every frame while the glide runs.
  stepIntro(now) {
    const progress = Math.min(1, (now - this.intro.t0) / INTRO_MS);
    this.camera.position.copy(this.pose(progress));
    const light = Math.min(1, progress / 0.4);              // the light comes up in the first part of the glide
    this.introLight = 1 - (1 - light) ** 2;
    if (progress >= 1) this.endIntro();
  }

  // I end the glide: full light, the slow turn, and a new calibration of the meter.
  // Runs when the glide ends, or when the visitor grabs the camera during it.
  endIntro() {
    this.intro = null;
    this.introLight = 1;
    this.controls.autoRotate = !this.userMoved;             // then the slow turn, until the visitor takes over
    this.calibratePending = true;                           // the resting view: calibrate the meter on it
  }

  // ---- 3e · light metering (the automatic exposure) --------------------------------------------

  // I read the picture just drawn through the exposure meter and say three things: its core (the mean of the
  // brightest 1.5 %), its typical lit point, and the share of the view that is lit. Runs from measureLight and calibrate.
  readMeter() {
    this.renderer.setRenderTarget(this.meter);
    this.renderer.render(this.meterScene, this.postCamera);
    // I copy the meter's pixels from the graphics card back to JavaScript
    this.renderer.readRenderTargetPixels(this.meter, 0, 0, METER_N, METER_N, this.meterPixels);
    this.renderer.setRenderTarget(this.target);
    const levels = this.meterLevels;
    // undo the METER shader's log scale: the red byte 0..255 back to a brightness from 2^-20 to 2^4
    for (let i = 0; i < levels.length; i++) levels[i] = 2 ** ((this.meterPixels[4 * i] / 255) * 24 - 20);
    levels.sort();                                          // darkest first
    // the brightest 1.5 %
    let sum = 0;
    const from = Math.floor(levels.length * CORE);
    for (let i = from; i < levels.length; i++) sum += levels[i];
    // the first pixel that is not black (-1 when the whole picture is black)
    let firstLit = -1;
    for (let i = 0; i < levels.length; i++) {
      if (levels[i] > 1e-4) {
        firstLit = i;
        break;
      }
    }
    // lit: the brightness 90 % of the way up the lit pixels
    let lit = 0;
    let litShare = 0;
    if (firstLit >= 0) {
      lit = levels[firstLit + Math.floor((levels.length - firstLit) * 0.9)];
      litShare = 1 - firstLit / levels.length;
    }
    return { core: sum / (levels.length - from), lit: lit, litShare: litShare };
  }

  // The exposure a meter reading asks for: its core to 85 % white, or for a sparse view up to 4 times more.
  // null for a black picture. Runs from measureLight and calibrate.
  wantedExposure({ core, lit, litShare }) {
    if (core <= 1e-5) return null;                          // a black picture: nothing to measure
    // sparse: much of the view is still black (a dense galaxy lights 85 % or more of it, a sparse one about 55 %)
    const sparse = Math.min(1, Math.max(0, (0.8 - litShare) / 0.2));
    // the exposure that brings the core to its level, and the one that brings the typical lit point to its level
    const fromCore = CORE_LEVEL / core;
    let fromBody = fromCore;
    if (lit > 1e-5) fromBody = BODY_LEVEL / lit;
    // at least fromCore; lifted towards fromBody, but never past LIFT_MAX times fromCore (and only when sparse)
    return Math.max(fromCore, Math.min(fromBody, (1 + (LIFT_MAX - 1) * sparse) * fromCore));
  }

  // * The light by age and star formation makes young and star-forming points brighter and leaves less of the
  // * same light to old stars and diffuse gas; the meter would then darken the whole picture. So, once per galaxy
  // * (on its first picture, then on its resting view), I also measure the picture with every particle alike, and
  // * correct the meter so that the typical lit point (old stars, diffuse gas) is as bright as it was before the
  // * light followed the particles: the first view keeps its look, active regions glow, later moments that really
  // * dim look dimmer.
  // I work out that correction (extent.calib). Runs from the draw loop on a galaxy's first picture and resting view.
  calibrate() {
    // every material of the clouds on screen
    const materials = [];
    for (const cloud of this.shown) {
      for (const group of Object.values(cloud.groups)) materials.push(group.material);
    }
    // ! every particle alike first, then the real light (so "weighted" is left at 1 afterwards)
    const alike = this.drawAndMeter(materials, 0);
    const weighted = this.drawAndMeter(materials, 1);
    if (alike.wanted && weighted.wanted && this.extent) {
      // how much dimmer the typical lit point became with the real light
      let bodyDimming = 1;
      if (alike.reading.lit > 1e-5 && weighted.reading.lit > 1e-5) {
        bodyDimming = alike.reading.lit / weighted.reading.lit;
      }
      // the correction, kept between 0.5 and 4
      this.extent.calib = Math.min(4, Math.max(0.5, (alike.wanted * bodyDimming) / weighted.wanted));
    }
    this.calibratePending = false;
  }

  // I draw the picture once with the given setting (weighted 0: every particle alike, 1: the real light), read
  // the meter, and say what exposure it would want. Runs twice from calibrate.
  drawAndMeter(materials, weighted) {
    for (const material of materials) material.uniforms.weighted.value = weighted;
    this.renderer.setRenderTarget(this.target);
    this.renderer.clear();
    this.renderer.render(this.scene, this.camera);
    const reading = this.readMeter();
    return { reading: reading, wanted: this.wantedExposure(reading) };
  }

  // I read the exposure meter and set the exposure the picture eases towards (see wantedExposure, calibrate,
  // holdExposure). Runs from the draw loop every METER_MS.
  measureLight() {
    const reading = this.readMeter();
    // ? kept on the viewer so the page's tests can read them
    this.lastCore = reading.core;
    this.lastLit = reading.lit;
    this.lastLitShare = reading.litShare;
    // a view bigger than the tuning view may take a larger exposure (gain), never a smaller one
    const gain = Math.max(1, (this.container.clientWidth * this.container.clientHeight) / REF_AREA);
    const wanted = this.wantedExposure(reading);
    if (!wanted) return;
    let calibration = 1;
    if (this.extent && this.extent.calib) calibration = this.extent.calib;
    const calibrated = wanted * calibration;
    // kept inside EXPOSURE_RANGE (scaled by gain)
    let target = Math.min(EXPOSURE_RANGE[1] * gain, Math.max(EXPOSURE_RANGE[0] * gain, calibrated));
    const exposure = this.exposure;
    if (exposure.pendingAt && performance.now() >= exposure.pendingAt) {
      // the start of playback: this picture sets the held exposure
      exposure.pendingAt = 0;
      exposure.lock = target;
      exposure.lockDist = this.camera.position.distanceTo(this.controls.target);
    }
    if (exposure.lock) target = Math.min(target, exposure.lock * LOCK_LIFT);   // while held: at most 15 % above it
    exposure.target = target;
  }

  // I hold the exposure while the time bar plays (see LOCK_LIFT). fresh: measure it again on the picture about
  // to be shown (playing again from the start), else keep the one already held.
  // Runs when the player presses play or drags the time bar (screens/4h-view3d.js).
  holdExposure(fresh = false) {
    if (this.exposure.lock && !fresh) return;
    this.exposure.lock = null;
    this.exposure.pendingAt = performance.now() + 150;     // once the start of playback is on screen
    this.exposure.next = 0;                                 // read the meter on the next frame
  }

  // I let the exposure adapt freely again (no held value, none waiting).
  // Runs on a zoom, a new size of view, and at the start of the glide.
  releaseExposure() {
    this.exposure.lock = null;
    this.exposure.pendingAt = 0;
  }

  // ---- 3f · framing a galaxy -------------------------------------------------------------------

  // I frame the same galaxy again and glide in again. Runs when the player opens the 3D view of the same galaxy.
  replay() {
    if (!this.extent) return;
    this.userMoved = false;
    this.startIntro();
  }

  // * Where the galaxy's stars are (80 % of them lie within r of the spin axis and within z of the disc plane),
  // * and how its gas is drawn in that frame. Gas drawn from few, large cells (small galaxies) would cover its
  // * stars with big blobs: its sprites are made smaller (never larger than real). And where the gas inside the
  // * frame would outshine the stars there, it is made fainter, down to a balance that still follows its real
  // * gas: a gas-rich galaxy keeps more gas light than its stars, a gas-poor one less.
  // I measure all that on frameKind (usually the stars). Runs once per galaxy, on its first cloud (placeFirstCloud).
  measure(frameKind, gas, gasShare = 1, stars = null) {
    // each particle's distance from the spin axis and from the disc plane
    const fromAxis = new Float32Array(frameKind.k);
    const fromPlane = new Float32Array(frameKind.k);
    for (let index = 0; index < frameKind.k; index++) {
      fromAxis[index] = Math.hypot(frameKind.pos[3 * index], frameKind.pos[3 * index + 2]);   // three.js: y is the spin axis
      fromPlane[index] = Math.abs(frameKind.pos[3 * index + 1]);
    }
    fromAxis.sort();
    fromPlane.sort();
    // at least 1.5 kpc across and 0.3 kpc thick, so a tiny galaxy is not zoomed in too far
    const extent = {
      r: Math.max(1.5, valueAtShare(fromAxis, 0.8)),
      z: Math.max(0.3, valueAtShare(fromPlane, 0.8)),
      gasSize: 1,
      gasLight: 1,
      starW: 1,
      gasW: 1,
    };
    if (stars && stars.k) extent.starW = meanLight(stars);   // the mean light by age of the first cloud's stars
    if (gas.k) extent.gasW = meanLight(gas);                 // ... and by star formation of its gas
    if (gas.k && frameKind !== gas) {                        // only when the frame came from the stars
      const sortedSizes = gas.size.slice(0, gas.k).sort();
      // the gas sprites shrink when the median cell is big next to the galaxy (between 0.4 and 1 times their size)
      const medianSize = valueAtShare(sortedSizes, 0.5);
      extent.gasSize = Math.max(0.4, Math.min(1, (0.1 * extent.r) / (2 * Math.max(0.05, medianSize))));
      // * the balance of gas and star light in the frame that the view was tuned on (when the light of each kind
      // * went as the square of its share), kept for this galaxy: the earlier rule, then the same balance now
      // * that light is linear (each kind's light no longer depends on how many particles it has)
      const frameRadius = 1.4 * extent.r;
      const shareRatio = shareInsideRadius(gas, frameRadius) / shareInsideRadius(frameKind, frameRadius);
      const earlier = Math.min(1, Math.min(1.6, Math.max(0.4, 1.2 * gasShare)) / (10 * gasShare * shareRatio));
      extent.gasLight = Math.min(4, gasShare * earlier * earlier * (frameKind.k / gas.k));
    }
    return extent;
  }

  // ---- 3g · loading the clouds (the data: download, keep, forget) ------------------------------

  // A cloud ready to show, or null while it loads (I start the download on the first ask).
  // Runs on every frame of the time bar, for the moments it shows (screens/4h-view3d.js).
  get(url, scaleKpc, masses) {
    const entry = this.cache.get(url);
    if (entry && entry.frame) {
      // ready: I note when it was last used (the least used are forgotten first)
      entry.used = performance.now();
      return entry.frame;
    }
    if (!entry && !this.failed.has(url)) this.startDownload(url, scaleKpc, masses);
    return null;
  }

  // I start downloading one cloud and keep a placeholder for it in the cache; once the bytes arrive I build the
  // cloud. Runs from get, the first time a cloud is asked for.
  startDownload(url, scaleKpc, masses) {
    const record = { frame: null, used: performance.now(), error: null };
    this.cache.set(url, record);
    record.promise = fetch(url)
      .then((response) => {
        if (!response.ok) throw new Error(`could not load ${url}`);
        return response.arrayBuffer();
      })
      .then((buffer) => {
        record.frame = this.build(new DataView(buffer), scaleKpc, masses);
        this.evict();
        return record.frame;
      })
      .catch((error) => {
        // a failed url is never tried again
        record.error = error;
        this.cache.delete(url);
        this.failed.add(url);
        throw error;
      });
    record.promise.catch(() => {});                       // no "unhandled error" warning when nobody waits for it
  }

  // I wait for a cloud (used for the first one, so that errors can be reported).
  // Runs when the 3D view opens on a galaxy.
  async load(url, scaleKpc, masses) {
    const ready = this.get(url, scaleKpc, masses);
    if (ready) return ready;
    return this.cache.get(url).promise;
  }

  // I keep at most KEEP clouds on the graphics card and forget the ones used longest ago (never one on screen).
  // Runs each time a new cloud has been built.
  evict() {
    // the loaded clouds, least recently used first
    const loaded = [];
    for (const entry of this.cache.entries()) {
      if (entry[1].frame) loaded.push(entry);
    }
    loaded.sort((first, second) => first[1].used - second[1].used);
    while (loaded.length > KEEP) {
      const [url, entry] = loaded.shift();
      if (this.shown.includes(entry.frame)) continue;       // never the one on screen
      removeCloudFromCard(this.scene, entry.frame);         // frees the graphics card's memory
      this.cache.delete(url);
    }
  }

  // I forget every cloud and reset the camera and the exposure. Runs when the 3D view opens on a new galaxy.
  clear() {
    for (const entry of this.cache.values()) {
      if (!entry.frame) continue;
      removeCloudFromCard(this.scene, entry.frame);
    }
    this.cache.clear();
    this.failed.clear();
    this.shown = [];
    this.placed = false;
    this.extent = null;
    this.intro = null;
    this.userMoved = false;
    this.calibratePending = false;
    this.introLight = 1;
    this.exposure.now = EXPOSURE;
    this.exposure.target = EXPOSURE;
    this.exposure.next = 0;
    this.exposure.lock = null;
    this.exposure.pendingAt = 0;
  }

  // ---- 3h · showing clouds ---------------------------------------------------------------------

  // I show cloud first, cloud second, or a crossfade between them (blend 0: only first; 1: only second).
  // Runs on every frame of the time bar (screens/4h-view3d.js).
  display(first, second, blend) {
    // each cloud with its fade; I drop a missing cloud and one that would be invisible
    let firstFade = 1;
    if (second) firstFade = 1 - blend;
    const wanted = [];
    if (first && firstFade > 0.001) wanted.push([first, firstFade]);
    if (second && blend > 0.001) wanted.push([second, blend]);
    // clouds on screen that are not wanted any more leave the scene
    for (const cloud of this.shown) {
      const stillWanted = wanted.some(([wantedCloud]) => wantedCloud === cloud);
      if (stillWanted) continue;
      for (const group of Object.values(cloud.groups)) this.scene.remove(group);
    }
    for (const [cloud, fade] of wanted) {
      this.recolour(cloud);                                 // in case the gas colour option changed since it was built
      for (const [name, group] of Object.entries(cloud.groups)) {
        group.material.uniforms.fade.value = fade;
        group.visible = this.show[name];
        if (group.parent !== this.scene) this.scene.add(group);
      }
    }
    this.shown = wanted.map(([cloud]) => cloud);
  }

  // ---- 3i · reading a binary cloud (the data side: bytes -> particles -> buffers on the graphics card)

  // I turn one downloaded file (a DataView over its bytes) into a cloud: one group of points for gas, one for
  // stars. Runs once per file, when its download ends.
  build(view, scaleKpc, masses) {
    const parts = this.readParticles(view, scaleKpc);
    // I keep the gas's raw values, to recolour it later without reading the file again
    const frame = {
      groups: {},
      gasRaw: parts.gas.raw,
      counts: { gas: parts.gas.k, stars: parts.stars.k },
      bySf: this.show.bySf,
    };
    const gasShare = this.gasShareOf(masses);
    if (!this.placed) this.placeFirstCloud(parts, gasShare, scaleKpc);
    let look = this.extent;
    if (!look) look = { gasSize: 1, gasLight: 1 };
    for (const [name, kind] of Object.entries(parts)) {
      if (!kind.k) continue;                                // a kind with no particles gets no group
      frame.groups[name] = this.makeParticleGroup(name, kind, look, gasShare);
    }
    return frame;
  }

  // I read every particle of a file into two sets of arrays, one for gas and one for stars.
  // Runs from build, once per file.
  readParticles(view, scaleKpc) {
    const count = view.byteLength / RECORD;                // the number of particles: 10 bytes each
    // a first pass counts the stars (byte 6 is the kind: 1 = star, 0 = gas), to size the arrays
    let starCount = 0;
    for (let index = 0; index < count; index++) {
      if (view.getUint8(index * RECORD + 6) === 1) starCount += 1;
    }
    const parts = { gas: makeEmptyKind(count - starCount), stars: makeEmptyKind(starCount) };
    for (let index = 0; index < count; index++) {
      const start = index * RECORD;                         // where this particle's 10 bytes start
      // ! positions are stored as whole numbers from -32767 to 32767, standing for -scaleKpc to +scaleKpc
      // ! (true: the bytes are little-endian)
      const x = (view.getInt16(start, true) / 32767) * scaleKpc;
      const y = (view.getInt16(start + 2, true) / 32767) * scaleKpc;
      const z = (view.getInt16(start + 4, true) / 32767) * scaleKpc;
      // value: a star's age class, or a gas cell's star-formation class (0 to 255)
      const kindByte = view.getUint8(start + 6);
      const value = view.getUint8(start + 7);
      const isStar = kindByte === 1;
      let kind = parts.gas;
      if (isStar) kind = parts.stars;
      const place = kind.k++;                               // this particle's place in its kind's arrays
      // * the file's disc frame has z as the spin axis; three.js uses y up
      kind.pos[3 * place] = x;
      kind.pos[3 * place + 1] = z;
      kind.pos[3 * place + 2] = -y;
      kind.size[place] = view.getUint16(start + 8, true) / 100;   // kpc
      kind.raw[place] = value;
      if (isStar) {
        kind.light[place] = starWeight(value);
        kind.col.set(starColour(value), 3 * place);
      } else {
        kind.light[place] = gasWeight(value);
        kind.col.set(gasColour(value, this.show.bySf), 3 * place);
      }
    }
    return parts;
  }

  // How much the gas shines compared with a typical galaxy: the square root of its gas-to-star mass ratio over
  // the typical one, kept between 0.12 and 2.5 (1 when the masses are unknown). Runs from build, once per file.
  gasShareOf(masses) {
    if (masses && masses.mstar > 0) {
      // * square root: a gas-poor galaxy stays thinner but never invisible
      return Math.min(2.5, Math.max(0.12, Math.sqrt(masses.mgas / masses.mstar / GAS_RATIO_REF)));
    }
    return 1;
  }

  // The first cloud of a galaxy: I frame it from where its stars are (its gas when it has almost no stars), set
  // its gas for the frame, then glide in. Runs from build, once per galaxy.
  placeFirstCloud(parts, gasShare, scaleKpc) {
    let frameKind = parts.gas;
    if (parts.stars.k >= 50) frameKind = parts.stars;
    this.extent = this.measure(frameKind, parts.gas, gasShare, parts.stars);
    this.controls.minDistance = this.extent.r * 0.6;
    this.controls.maxDistance = scaleKpc * 4;
    this.placed = true;
    this.extent.calib = 1;
    this.startIntro();
    this.calibratePending = true;                           // on its first picture (then again on the resting view)
  }

  // I turn one kind's arrays into a group of points on the graphics card, with its own sprite size and light.
  // Runs from build, once per kind (gas, stars) per file.
  makeParticleGroup(name, kind, look, gasShare) {
    // the arrays become buffers on the graphics card, one per attribute the VERTEX shader reads
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(kind.pos, 3));
    geometry.setAttribute("colour", new THREE.BufferAttribute(kind.col, 3));
    geometry.setAttribute("size", new THREE.BufferAttribute(kind.size, 1));
    geometry.setAttribute("light", new THREE.BufferAttribute(kind.light, 1));
    // the kind's total light is shared out over its particles (a denser copy: lighter particles)
    const perParticle = REFERENCE / kind.k;
    // the sprite size per kind, as tuned by eye
    let sizeScale = 2.0 * look.gasSize;
    if (name === "stars") sizeScale = 0.8;
    // * light by star age and by gas star formation, divided by their mean in the galaxy's first cloud, so that
    // * the first view keeps its balance and a later moment with older stars and less star-forming gas is dimmer
    let meanWeight;
    let kindLight;
    if (name === "stars") {
      meanWeight = look.starW || 1;
      kindLight = this.starLight / meanWeight;
    } else {
      meanWeight = look.gasW || 1;
      kindLight = (this.gasLight * gasShare * look.gasLight) / meanWeight;
    }
    const material = new THREE.ShaderMaterial({
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      transparent: true,
      depthWrite: false,
      depthTest: false,
      // ! plain addition of light: not THREE.AdditiveBlending, which multiplies by alpha once more (light would go
      // ! as the square of each particle's share, and a crossfade between two moments would dim the picture by half)
      blending: THREE.CustomBlending,
      blendEquation: THREE.AddEquation,
      blendSrc: THREE.OneFactor,
      blendDst: THREE.OneFactor,
      blendSrcAlpha: THREE.OneFactor,
      blendDstAlpha: THREE.OneFactor,
      uniforms: {
        pixelsPerUnit: { value: this.pixelsPerUnit() },
        pixelRatio: { value: this.pixelRatio() },
        sizeScale: { value: sizeScale },
        opacity: { value: kindLight * perParticle },
        fade: { value: 0 },
        weighted: { value: 1 },
        wMean: { value: meanWeight },
      },
    });
    const points = new THREE.Points(geometry, material);
    points.frustumCulled = false;
    return points;
  }

  // ---- 3j · options from the page --------------------------------------------------------------

  // I give a cloud's gas the colours of the current option (plain purple or by star formation).
  // Runs when a cloud is shown (display) and when the player switches the option (set).
  recolour(frame) {
    if (!frame.groups.gas || frame.bySf === this.show.bySf) return;   // no gas, or already right
    const colours = frame.groups.gas.geometry.getAttribute("colour");
    for (let index = 0; index < frame.gasRaw.length; index++) {
      const colour = gasColour(frame.gasRaw[index], this.show.bySf);
      colours.setXYZ(index, colour[0], colour[1], colour[2]);
    }
    colours.needsUpdate = true;                             // send the new colours to the graphics card
    frame.bySf = this.show.bySf;
  }

  // I switch an option: "stars" or "gas" (shown or hidden), or "bySf" (gas coloured by star formation).
  // Runs when the player clicks a layer button under the 3D view (screens/4h-view3d.js).
  set(option, on) {
    this.show[option] = on;
    for (const cloud of this.shown) {
      if (option === "bySf") this.recolour(cloud);
      else if (cloud.groups[option]) cloud.groups[option].visible = on;
    }
  }
}
