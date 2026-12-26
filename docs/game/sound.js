// ==================================================================================================
// # FILE: sound.js  ·  PART 5 · SOUND
// #   The music and the small sounds of the game. The music is off at start (browsers block sound that
// #   plays by itself); one click starts it with a fade-in, another click fades it out. Each part of the
// #   game has its own track, and each of the three remarkable galaxies has a "boss" track whose sound
// #   follows the galaxy's real numbers during its film (Web Audio filters), with a boom on the frame
// #   where the galaxy switches off.
// #   Read it after: game.js and screens/4a-screens.js (they set the body data-* attributes I watch).
// #   It is used by: index.html, which loads it as a plain script. Nothing calls it: it watches the page.
// ==================================================================================================
//
// What I watch (I never call game.js, I only look at the page):
//   - <body data-screen data-mode data-galaxy>, written by go() in screens/4a-screens.js;
//   - the #finale layer (the verdict word) and the end panel of a remarkable galaxy (.phase[data-phase="show-end"]);
//   - the <video id="film"> element (where the film is, to keep the music in step);
//   - window.gameScore (the galaxies' numbers and the film's timeline, set by game.js).
//
// The volume and the on/off choice are remembered between visits; the music dips a little during the verdict.
//
// Everything sits inside one closed function (so none of my names leak into the page), in this order
// (the same numbers as in docs/game/CODE_GUIDE.md):
//   5a settings (tracks, gains, fades)       5b state and memory          5c which track for the screen
//   5d track players (laps, crossfades)      5e adaptive boss music       5f the clock (tick)
//   5g music button and slider               5h following the game        5i small interface sounds
//   5j loading ahead, window.gameSound
//
// ! THE TIMINGS IN THIS FILE WERE TUNED BY EAR, AGAINST THE FILM, IN SEVERAL BROWSERS.
// ! Every number marked "// !" below is a tuned value or a fragile spot: change it only with a listening test.
//
// ? Two clocks are used side by side:
// ?   - performance.now(): milliseconds of page time. My "now" values and score.* times are on this clock.
// ?   - ctx.currentTime: seconds on the Web Audio clock. A sound "set ahead" on it starts exactly on time,
// ?     even if the page is busy, which is why the boom can land on the film's exact frame.
(function () {

  // ==================================================================================================
  // # 5a · SETTINGS: the tracks, their loudness, the timings of the fades
  // #   Each part of the game has a track; each remarkable galaxy has its own "boss" track. The gains even
  // #   out the loudness of the files. Times are in seconds.
  // ==================================================================================================

  // the two names under which the browser remembers my choices (localStorage keys: do not rename, or players lose them)
  const KEY = "will-it-switch-off:sound", VOLUME_KEY = "will-it-switch-off:volume";
  // DEFAULT_VOLUME: 30 % for a first visit. DIP: the share of the volume kept during the verdict (40 %).
  const DEFAULT_VOLUME = 0.3, DIP = 0.4;            // DIP: share of the volume kept during the verdict
  // ! the fade lengths, in seconds, tuned to feel crisp: a change of screen sounds clean, with no lag.
  // *   FADE_IN when the music is turned on, FADE_OUT when it is turned off, CROSS when one track hands over to
  // *   another, END_FADE when a film's music must stop at once (its end, or "Watch again").
  const FADE_IN = 0.15, FADE_OUT = 0.3, CROSS = 0.4, END_FADE = 0.3;  // seconds: crisp (clean changes, no lag)
  // ! LAP: I never let an mp3 loop by itself (there is often a tiny gap at the seam). Instead, 1.5 s before the
  // ! end, a fresh copy of the same track starts and the two crossfade over those 1.5 s.
  const LAP = 1.5;   // seconds: each track crossfades into a fresh copy of itself this long before its end (an mp3 that
                     // simply loops can leave a short gap at the seam)
  // The tracks. src: the file. gain: a loudness correction for that file (1 = as recorded).
  // ! the gains were set by ear: Cosmic Navigation is about 2 dB softer than the others, so they play a little
  // ! below it (see audio/CREDITS.md).
  // ? end (optional, unused today): where a track's music stops if silence follows; it would then loop there.
  const TRACKS = {
    menu: { src: "audio/cosmic-navigation.mp3", gain: 1 },             // Cosmic Navigation
    choose: { src: "audio/space-echo.mp3", gain: 0.95 },               // Space Echo: slow and quiet, room to think
    film: { src: "audio/film-gravity-turn.mp3", gain: 0.95 },          // Gravity Turn: drive under the film
    starFactory: { src: "audio/boss-star-factory.mp3", gain: 0.85 },        // Space Boss Battle
    fastestShutdown: { src: "audio/boss-fastest-shutdown.mp3", gain: 0.85 }, // Determined Pursuit
    jellyfish: { src: "audio/boss-stripped-galaxy.mp3", gain: 0.85 },        // Chase
  };
  // the boss track of each remarkable galaxy, by its id in the data (the same ids as in game.json)
  const BOSS = { 395850: "starFactory", 269639: "fastestShutdown", 224668: "jellyfish" };
  // the music controls in index.html: the box around them, the on/off button, the volume slider
  const box = document.getElementById("sound-box");
  const button = document.getElementById("sound-toggle");
  const slider = document.getElementById("sound-volume");
  // no music button on the page: I do nothing at all
  if (!button) return;

  // ==================================================================================================
  // # 5b · STATE AND MEMORY: is the music on, at which volume
  // #   The on/off choice and the volume are kept in the browser (localStorage), so they come back next visit.
  // #   The small objects here (master, duck, players) are what the clock in 5f moves, 30 times a second.
  // ==================================================================================================

  // on: is the music on now. openTimer: closes the slider on a touch screen (5g). ticker: the running clock (5f),
  // or null when it is stopped. last: the time of the previous tick (ms). volume: the slider's value, 0 to 1.
  let on = false, openTimer = null, ticker = null, last = 0, volume = savedVolume();
  // master: the overall level of the music. v is where it is now, target where it is going, rate how fast
  // (level per second). It fades in and out, and dips for the verdict. Each player also has its own crossfade share x.
  const master = { v: 0, target: 0, rate: 1 };
  // duck: the music steps back by half (-6 dB) for a moment under each small sound, so the sound is heard.
  // v is the current factor (1 = no dip), from/until the window of the dip in performance.now() milliseconds.
  const duck = { v: 1, from: 0, until: 0 };
  // players: every track that can be heard. The one playing now is the LAST in the list; the others are fading out.
  let players = [];   // the track playing now is the last one; the others are fading out

  // I save a value in the browser. Runs when the player clicks the music button or moves the slider.
  // * the try/catch: some private-browsing modes refuse localStorage; the choice then lasts for this visit only.
  function store(key, value) { try { localStorage.setItem(key, value); } catch (error) { /* this visit only */ } }
  // I answer "did the player leave the music on last time?". Runs once, at page load (5g).
  function wanted() { try { return localStorage.getItem(KEY) === "on"; } catch (error) { return false; } }
  // I read back the saved volume, or give the default if there is none (or it is not a number between 0 and 1).
  // Runs once, at page load.
  function savedVolume() {
    try {
      const v = parseFloat(localStorage.getItem(VOLUME_KEY));
      return Number.isFinite(v) && v >= 0 && v <= 1 ? v : DEFAULT_VOLUME;
    } catch (error) { return DEFAULT_VOLUME; }
  }

  // ==================================================================================================
  // # 5c · WHICH TRACK FOR WHAT IS ON SCREEN
  // #   I read what the game wrote on <body> (data-screen, data-mode, data-galaxy) to choose the track and
  // #   its level. These functions only look; they change nothing.
  // ==================================================================================================

  // I name the track for what the page shows now ("menu", "choose", "film" or a boss key).
  // Runs when the music starts (5g), at each change of screen (5h) and before loading ahead (5g).
  function scene() {
    const d = document.body.dataset, screen = d.screen || "home";
    // a remarkable galaxy ("showcase" mode): its boss track on its intro, during its film, and after it
    // (where it comes back as its muffled intro version, see 5e)
    if (d.mode === "showcase" && (screen === "meet" || screen === "film" || screen === "3d")) return BOSS[d.galaxy] || "starFactory";
    if (filmOver()) return "menu";                   // a game's film is over: its music stops, the game's intro music comes back
    if (screen === "choose") return "choose";
    if (screen === "meet" || screen === "film") return "film";
    return "menu";                                   // the home, the list of remarkable galaxies
  }

  // I answer "is a remarkable galaxy's film over?" (its end panel, its 3D view). Then its boss track plays again
  // as on its intro screen. Used by the adaptive music (5e) on each tick.
  const bossIntroAgain = () => document.body.dataset.mode === "showcase" && filmOver();

  // I answer "has the film ended?": the verdict (the large word, then the verdict screen), a remarkable galaxy's
  // end panel, or the 3D view. ("Watch again" plays the film again, and its music with it: then this is false.)
  // Runs on each tick and at each change of screen.
  function filmOver() {
    // fin: the #finale layer with the verdict word; end: the end panel of a remarkable galaxy
    const screen = document.body.dataset.screen, fin = document.getElementById("finale");
    const end = document.querySelector('.phase[data-phase="show-end"]');
    return screen === "verdict" || screen === "3d" || (screen === "film" && ((fin && !fin.hidden) || (end && !end.hidden)));
  }

  // I give the level the music should reach: the slider's volume, or 40 % of it (DIP) while the verdict is on screen.
  // Runs when the music starts, at each change of screen, and when the slider moves.
  function level() {
    const finale = document.getElementById("finale");
    const verdict = document.body.dataset.screen === "verdict" || (finale && !finale.hidden);
    return verdict ? volume * DIP : volume;
  }

  // ==================================================================================================
  // # 5d · THE TRACK PLAYERS: loading ahead, laps without a gap, crossfades
  // #   A "player" is one <audio> element with its own fade share x. A track never just loops (an mp3 can
  // #   leave a gap at the seam): shortly before its end a fresh copy fades in (a "lap"). Changing part
  // #   crossfades tracks.
  // ==================================================================================================
  // ? A player is a small object: { key, audio, gain, end, x, target, rate } plus, for a boss track, node and vol
  // ? (its Web Audio plugs). x is its crossfade share (0 silent, 1 full); target and rate say where x goes and how fast.
  // ? Some players also carry next (its next lap, loaded ahead), lapping (a lap has started) and jumpBack (see lap()).

  // primed: <audio> elements made ahead of time, one per track, already loading in the background (the music still
  // off, or a part not reached yet), so a track starts at once when it is asked for
  const primed = {};
  // I make a loading <audio> element for a track and keep it in `primed`, unless one is ready already or the track
  // is playing. spare = true makes one more for a track that is playing (for its next lap or a restart).
  // Runs in the chain of preloadAll() (5g) and right after makePlayer() uses up a primed element.
  function prime(key, spare = false) {             // spare: one more, ready for a fresh start of a track playing now
    if (!TRACKS[key] || primed[key] || (!spare && players.some((p) => p.key === key))) return;
    const a = new Audio();
    a.preload = "auto";
    a.loop = true;
    a.src = TRACKS[key].src;
    primed[key] = a;
  }
  // I run a job when the browser is idle (at the latest after 4 s), or after 1.5 s on browsers without that feature.
  // Used once, to start loading the sounds after the page has settled (5j).
  const idle = (fn) => (window.requestIdleCallback ? window.requestIdleCallback(fn, { timeout: 4000 }) : setTimeout(fn, 1500));
  // ROOMY: a computer (mouse, hover) not saving data. It has room to load the sound ahead, before it is turned on;
  // a phone waits for the music button to be touched (5j), so a player who never turns the sound on downloads nothing.
  const ROOMY = window.matchMedia("(hover: hover) and (pointer: fine)").matches && !(navigator.connection && navigator.connection.saveData);

  // I build a player for a track: I take its primed <audio> element if there is one (else a new one), start it
  // silent, and for a boss track plug it into the Web Audio filters of 5e.
  // Runs whenever a track must start: the music turned on, a change of part, a lap, a restart.
  function makePlayer(key) {
    const track = TRACKS[key] || TRACKS.menu, audio = primed[key] || new Audio(track.src);
    // * I just used up the primed copy: I prime a spare right away (setTimeout 0 = just after this), so the next lap
    // * or restart of this track also starts at once
    if (primed[key] && preloading) setTimeout(() => prime(key, true), 0);   // the next one ready (a lap, a restart)
    delete primed[key];
    audio.volume = 0;                                // silent until the fade sets its level (a media element starts at full)
    audio.loop = true;
    audio.preload = "auto";
    // x: 0 = silent; target 1 = it will fade up; rate = 1 / CROSS, so a full fade takes CROSS seconds
    const player = { key, audio, gain: track.gain, end: track.end, x: 0, target: 1, rate: 1 / CROSS };
    // a boss track goes through the filters of the adaptive music (where the browser has Web Audio)
    if (isBoss(key) && graph()) {
      try {
        // node: the <audio> element as a Web Audio source; vol: its own volume knob inside Web Audio
        player.node = ctx.createMediaElementSource(audio);
        player.vol = ctx.createGain();                 // its own level (fades, slider, mute), from silent
        player.vol.gain.value = 0;
        // ! a browser quirk: once inside Web Audio, the level is set on vol, and the element itself must stay at full
        audio.volume = 1;                              // the element at full: in Chrome its volume still scales what it
                                                       // sends to Web Audio (at 0 the boss track is never heard)
        // the path of the sound: element -> vol -> the shared filters (bus.hp, then bus.lp, bus.gain) -> speakers
        player.node.connect(player.vol);
        player.vol.connect(bus.hp);
      } catch (error) { player.node = null; player.vol = null; audio.volume = 0; /* plays as it is */ }
    }
    return player;
  }

  // I stop a player for good and free its memory (and its next lap if one was loaded).
  // Runs when a track has faded out (5f) or when the music restarts on another track (5g).
  function release(player) {
    if (player.next) { release(player.next); player.next = null; }
    // * removing src and calling load() makes the browser drop the downloaded sound (pause alone would keep it)
    player.audio.pause(); player.audio.removeAttribute("src"); player.audio.load();
    if (player.node) { try { player.node.disconnect(); player.vol.disconnect(); } catch (error) { /* already gone */ } }
  }

  // I give the time (in seconds) where a track loops: where its music stops if silence follows, else its end.
  // Infinity while the length is not known yet (then no lap is planned). Runs on each tick.
  function loopPoint(player) {
    const d = player.audio.duration;
    return player.end || (Number.isFinite(d) ? d : Infinity);
  }

  // I start the next lap of the track playing now: a fresh copy fades in from its start while this one fades out,
  // both over LAP seconds. Runs from the clock (5f), LAP seconds before the track's loop point.
  // ! a phone may refuse a new sound without a tap: then this copy stays, and the clock makes it jump back to its
  // ! start at its loop point (jumpBack), which is the best that can be done without a second element.
  function lap(player) {
    const fresh = player.next || makePlayer(player.key);
    player.next = null;
    player.lapping = true;
    Object.assign(fresh, { x: 0, target: 1, rate: 1 / LAP });
    setPitch(fresh.audio, player.audio.playbackRate);          // a lap after a power-off keeps its lower pitch
    Object.assign(player, { target: 0, rate: 1 / LAP });
    players.push(fresh);
    const play = fresh.audio.play();
    // refused: I drop the fresh copy and bring the old one back to full, marked to jump back to its start
    if (play && play.catch) play.catch(() => {
      release(fresh);
      players = players.filter((q) => q !== fresh);
      Object.assign(player, { target: 1, rate: 1 / LAP, lapping: false, jumpBack: true });
    });
  }

  // I play one track. If the browser refuses (no click or tap yet), and it was the track that should be heard,
  // the button shows the music as off. I resolve to true when it plays, false when refused.
  // Runs when the music starts (5g), when a part's track is switched in (switchTo) and on a restart (5h).
  function playIt(player) {
    const play = player.audio.play();
    if (!play || !play.then) return Promise.resolve(true);
    return play.then(() => true, () => {
      if (players.length && player === players[players.length - 1]) { on = false; show(); }
      return false;
    });
  }

  // I send the overall level towards `target` so that it gets there in `seconds` (0 = at once).
  // Runs when the music starts or stops, and at each change of screen (for the verdict dip).
  function setMaster(target, seconds) {
    master.target = target;
    // rate = distance / time; never below 0.001 per second, so a fade cannot get stuck
    master.rate = seconds > 0 ? Math.max(Math.abs(target - master.v) / seconds, 0.001) : Infinity;
  }

  // I crossfade to a part's track. Already playing it: nothing changes. Still fading out: it comes back up.
  // cut = true (a film's end): the music playing stops at once with a short fade, without waiting for the new track.
  // Runs at each change of screen (5h).
  function switchTo(key, cut = false) {
    const current = players[players.length - 1];
    if (current && current.key === key) return;
    let player = players.find((p) => p.key === key);
    if (player) players = players.filter((p) => p !== player);
    else player = makePlayer(key);
    const others = players.slice();
    players.push(player);
    player.target = 1;
    // cut (a film's end): its music stops at once with a short fade, without waiting for the next track
    if (cut) others.forEach((p) => { p.target = 0; p.rate = 1 / END_FADE; });
    // handOver: the moment the new track really plays, it fades up and the others fade down, both over CROSS
    const handOver = () => {
      if (players[players.length - 1] !== player) return;   // another part came first
      player.rate = 1 / CROSS;
      others.forEach((p) => { if (p.target !== 0) { p.target = 0; p.rate = 1 / CROSS; } });
    };
    // already loaded and playing (readyState 3 = enough data to play): hand over now
    if (!player.audio.paused && player.audio.readyState >= 3) { handOver(); return; }
    // ! otherwise the new track waits, silent (rate 0), and the old one keeps playing: no hole of silence between them
    player.rate = 0;                                  // it waits, silent, until it really plays (no gap in between)
    player.audio.addEventListener("playing", handOver, { once: true });
    // ! a safety net: after 1.2 s of loading I change anyway (handOver ignores a second call once it is done)
    setTimeout(handOver, 1200);                       // a slow load: change anyway
    if (on) playIt(player);
  }

  // One small step of a fade: I move `value` towards `target` by rate × dt (dt in seconds), never past it.
  // Used by the clock (5f) for every fade: master, duck and each player's x.
  function step(value, target, rate, dt) {
    if (value < target) return Math.min(target, value + rate * dt);
    return Math.max(target, value - rate * dt);
  }

  // ==================================================================================================
  // # 5e · ADAPTIVE BOSS MUSIC for the three remarkable galaxies
  // #   The boss track goes through Web Audio filters (high-pass, low-pass, gain) whose "dials" follow the
  // #   galaxy's real numbers from game.json, in step with the film. Crossing the switched-off line fires a
  // #   boom and a collapse.
  // ==================================================================================================
  // * One grammar for all three galaxies (the design note with its sources is adaptive-music-design.md in the
  // * project's notes):
  // * - reading the intro = the build: the boss track enters muffled and opens slowly;
  // * - "Watch its life" = the drop: a moment of near-silence, an impact, the full track;
  // * - during the film, two dials from the galaxy's real numbers in game.json, in step with the film's clock:
  // *   energy = star formation (brighter and louder), body = fuel, its star-forming gas (the bass thins as it drains);
  // *   while the galaxy still makes stars, the music stays clear (never below FILM_LP and FILM_GAIN): its quietest
  // *   moments are a little softer, its burst the brightest and loudest;
  // * - crossing the switched-off line = one boom, as strong as the crossing is sharp; the music then collapses
  // *   (muffled down to LP_SHUT as its star formation falls), a crash also powers it down (its pitch slides down),
  // *   and a quiet dark drone stays.
  // ? The three "dials" (the filters on the shared bus):
  // ?   lp = low-pass frequency in Hz: only sound below it passes. Low (350) = muffled, as through a wall; 16000 = open.
  // ?   hp = high-pass frequency in Hz: only sound above it passes. 20 = full bass; 300 = thin, no bass.
  // ?   gain = loudness, 0 to 1.

  // ! tuned values (by ear). LP_SHUT: the muffled sound after the switch-off. LP_OPEN: fully open. HP_FULL / HP_THIN:
  // ! full bass / thin bass. DECADES: how many powers of ten below the galaxy's own peak count as "zero" on a dial.
  const LP_SHUT = 350, LP_OPEN = 16000, HP_FULL = 20, HP_THIN = 300, DECADES = 2.5;
  // ! FILM_LP and FILM_GAIN: the floor of the music while the galaxy still makes stars (never more muffled or softer).
  // ! COLLAPSE_MS: for 2 s after the switch-off the dials follow the data closely (a fast collapse).
  const FILM_LP = 3500, FILM_GAIN = 0.75, COLLAPSE_MS = 2000;
  // ! the build on the intro screen: the low-pass opens from 350 Hz to 1200 Hz over 25 s of reading.
  // ! the power-off of a crash: the pitch slides down to 85 % of its speed over 1.4 s.
  const BUILD_FROM = 350, BUILD_TO = 1200, BUILD_MS = 25000, POWER_OFF_S = 1.4, POWER_OFF_RATE = 0.85;
  // ! crisp timing, measured in the sound files and tuned against the film:
  // !   IMPACT_HIT (0.743 s): where the hit is inside watch-impact.mp3; BOOM_HIT (0.205 s): the same inside
  // !   shutdown-boom.mp3. I start each file right at its hit, so it lands at once (the swell before the impact's
  // !   hit is a burst of static, harsh when cut into).
  // !   DROP_S (6 ms): the drop's hit lands this long after "Watch its life".
  // !   LOOKAHEAD (0.25 s): a switch-off is set on the audio clock up to this far ahead, to sound on the film's very frame.
  // !   CRISP (0.04 s): the time constant of the collapse (how fast the dials fall after the switch-off).
  const IMPACT_HIT = 0.743, DROP_S = 0.006, BOOM_HIT = 0.205, LOOKAHEAD = 0.25, CRISP = 0.04;
  // ctx: the Web Audio context (made on the first tap that turns the sound on). bus: its shared filters {hp, lp, gain}.
  // drone: the dark drone after a switch-off, or null.
  let ctx = null, bus = null, drone = null;
  // score: everything the adaptive music remembers about the galaxy on screen.
  // ?   galaxy: its id; data: its numbers (galaxyData); meetAt: when its intro screen opened (ms);
  // ?   dropAt: when the drop's hit lands (ms); fired: has the switch-off fired; offAt: when it sounds (ms);
  // ?   steep: how sharp the crossing was; lastScreen: the screen at the previous tick; shape: the last dial settings
  // ?   (for window.gameSound); holdUntil: until when the tick must not touch the dials (a change set ahead on the
  // ?   audio clock is still happening); pending: sounds set ahead and not heard yet (so "Watch again" can cancel them).
  const score = { galaxy: null, data: null, meetAt: 0, dropAt: 0, fired: false, offAt: 0, steep: 0, lastScreen: "", shape: null,
    holdUntil: 0, pending: [] };

  // I answer "is this track one of the three boss tracks?". Used when building a player and on each tick.
  function isBoss(key) { return Object.values(BOSS).includes(key); }

  // I build the shared filters the boss tracks go through: high-pass -> low-pass -> gain -> speakers.
  // Runs the first time a boss player is made or the music is turned on; later calls just return the context.
  // ? returns null where the browser has no Web Audio: the boss tracks then play plain, without the dials.
  function graph() {
    if (ctx) return ctx;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    try {
      ctx = new AC();
      const hp = ctx.createBiquadFilter(), lp = ctx.createBiquadFilter(), gain = ctx.createGain();
      hp.type = "highpass"; hp.frequency.value = HP_FULL;
      lp.type = "lowpass"; lp.frequency.value = LP_OPEN;
      hp.connect(lp); lp.connect(gain); gain.connect(ctx.destination);
      bus = { hp, lp, gain };
    } catch (error) { ctx = null; bus = null; }
    return ctx;
  }

  // I set a track's playback speed. At normal speed (1) the pitch is kept; slower, the pitch drops with the speed,
  // like a machine stopping. Runs during a power-off (5e tick), at its end, and on a lap.
  // ? the three preservesPitch names are the same switch in different browsers
  function setPitch(audio, rate) {
    const keep = rate === 1;                       // a power-off lowers the pitch with the speed, like a machine stopping
    audio.preservesPitch = keep; audio.mozPreservesPitch = keep; audio.webkitPreservesPitch = keep;
    audio.playbackRate = rate;
  }

  // I prepare a galaxy's numbers for the dials: log SFR and log fuel (and their peaks), and where it crosses the
  // switched-off line (in snapshots, can fall between two) with how sharply (decades of sSFR per snapshot).
  // Runs once each time a new remarkable galaxy comes on screen.
  // ? SFR = star formation rate; fuel = mgas_sf, its star-forming gas; sSFR = SFR per unit of stellar mass.
  // ? gs.offLine is the sSFR below which the game calls a galaxy switched off.
  function galaxyData(id) {
    const gs = window.gameScore, s = gs && gs.series(id);
    if (!s) return null;
    const lg = (v) => Math.log10(Math.max(v || 0, 1e-30));   // (a zero would be minus infinity)
    const sfr = s.sfr.map(lg), fuel = s.mgas_sf.map(lg), ssfr = s.ssfr.map(lg), off = Math.log10(gs.offLine);
    // cross: the snapshot where it crosses the line (null if it never does); steep: the drop in log sSFR at that step
    let cross = null, steep = 0;
    for (let i = 1; i < ssfr.length; i += 1) {
      if (ssfr[i - 1] >= off && ssfr[i] < off) {
        // the first drop below the line: I place the crossing between the two snapshots by a straight line in log sSFR
        cross =s.snap[i - 1] + (ssfr[i - 1] - off) / (ssfr[i - 1] - ssfr[i]);
        steep = ssfr[i - 1] - ssfr[i];
        break;
      }
    }
    return { snap: s.snap, sfr, fuel, sfrMax: Math.max(...sfr), fuelMax: Math.max(...fuel), cross, steep };
  }

  // I tell where the film is, in snapshots (a decimal number). The past film runs from the first snapshot to the
  // decision, the future film from the decision on, with the holds the films were rendered with.
  // Runs on each tick during a remarkable galaxy's film. Returns null when no film is loaded.
  // ! this must match how the films were rendered (gs.timeline: hold_start, past_frames, future_frames; gs.fps).
  // ! If the films are re-rendered with other holds, the music falls out of step unless game.json says so too.
  function filmSnapshot() {
    const v = document.getElementById("film"), gs = window.gameScore;
    if (!v || !gs || !v.currentSrc) return null;
    // f: the frame on screen; the past film holds hold_start frames, then past_frames per snapshot
    const T = gs.timeline, f = v.currentTime * gs.fps, steps = gs.decision - gs.first;
    // the future clip is recognised by its file name
    if (v.currentSrc.includes("future")) return gs.decision + Math.min(steps, Math.max(0, f / T.future_frames));
    return gs.first + Math.min(steps, Math.max(0, (f - T.hold_start) / T.past_frames));
  }

  // I read a series' value at snapshot `snap`, which can fall between two snapshots: a straight line between them.
  // Used by dialsAt(). (d is the galaxy's data, for its list of snapshots.)
  function at(series, d, snap) {
    const x = Math.min(d.snap.length - 1, Math.max(0, snap - d.snap[0])), i = Math.min(d.snap.length - 2, Math.floor(x)), u = x - i;
    return series[i] + (series[i + 1] - series[i]) * u;
  }

  // I decide the dials' settings for what is on screen now: { lp, hp, gain, tc } (tc = how fast they glide, seconds),
  // or null to hold them where they are. Runs on each tick, from adapt().
  function shape(now) {
    const b = document.body.dataset;
    // not a remarkable galaxy (or no data): the filters wide open, the music as recorded
    if (b.mode !== "showcase" || !score.data) return { lp: LP_OPEN, hp: HP_FULL, gain: 1, tc: 0.3 };
    // the build: the low-pass opens from BUILD_FROM to BUILD_TO over BUILD_MS, on a log scale (u goes from 0 to 1)
    if (b.screen === "meet" || bossIntroAgain()) {                 // the build, while you read (and after the film)
      const u = Math.min(1, (now - score.meetAt) / BUILD_MS);
      return { lp: BUILD_FROM * Math.pow(BUILD_TO / BUILD_FROM, u), hp: HP_FULL, gain: 0.8, tc: 0.25 };
    }
    if (b.screen !== "film") return null;                          // the end panel, 3D: as the film left it
    if (now < score.dropAt) return { lp: BUILD_FROM, hp: HP_FULL, gain: 0.04, tc: 0.02 };   // the breath before the drop
    const s = filmSnapshot();
    if (s === null) return null;
    const down = score.fired && now >= score.offAt;                // switched off: the collapse
    // ! the glide speed: very fast (0.05 s) for 400 ms after the drop, CRISP during the 2 s collapse, else 0.15 s
    const fresh = now - score.dropAt < 400;                        // the drop opens at once, then the data glides
    const falling = down && now - score.offAt < COLLAPSE_MS;       // ... the collapse follows the data closely
    return { ...dialsAt(s, down), tc: fresh ? 0.05 : falling ? CRISP : 0.15, s };
  }

  // I turn a moment of the galaxy's life (snapshot s) into dial settings, before or after its switch-off (down).
  // Used by shape() on each tick, by drop() and by switchOff().
  function dialsAt(s, down) {
    const d = score.data;
    // e (energy) and f (fuel) go from 0 to 1: 1 at the galaxy's own peak, 0 at DECADES (2.5) powers of ten below it
    const e = Math.min(1, Math.max(0, 1 + (at(d.sfr, d, s) - d.sfrMax) / DECADES));
    const f = Math.min(1, Math.max(0, 1 + (at(d.fuel, d, s) - d.fuelMax) / DECADES));
    // more energy opens the low-pass (brighter) and raises the gain; less fuel raises the high-pass (thinner bass);
    // frequencies move on a log scale, as the ear hears them
    // lo and g0: the floor of the low-pass and of the gain (lower once switched off: 350 Hz and 0.45)
    const lo = down ? LP_SHUT : FILM_LP, g0 = down ? 0.45 : FILM_GAIN;
    return { lp: lo * Math.pow(LP_OPEN / lo, e), hp: HP_FULL * Math.pow(HP_THIN / HP_FULL, 1 - f), gain: g0 + (1 - g0) * e, e, f };
  }

  // I give the audio's own delay to the ear, in seconds (so a sound set for a frame leaves the speakers as the frame
  // shows). Used by switchOff().
  const outLatency = () => (ctx ? (ctx.outputLatency || 0) + (ctx.baseLatency || 0) : 0);
  // I answer "can this small sound play exactly on time?": Web Audio is running and the sound is decoded in memory (5i).
  const crisp = (name) => Boolean(ctx && ctx.state === "running" && sfxBuf[(SFX[name] && SFX[name].use) || name]);

  // I give the seconds (of real time) until the film reaches the switched-off line, or null when it is not ahead in
  // this clip (or the film is paused). Runs on each tick while the switch-off has not fired.
  function untilCross(cross) {
    const v = document.getElementById("film"), gs = window.gameScore;
    if (!v || v.paused || !gs || !v.currentSrc) return null;
    const T = gs.timeline, future = v.currentSrc.includes("future");
    if (future ? cross < gs.decision : cross > gs.decision) return null;
    // t: the film time (seconds) of the crossing, by the same rules as filmSnapshot(), backwards
    const t = future ? ((cross - gs.decision) * T.future_frames) / gs.fps : (T.hold_start + (cross - gs.first) * T.past_frames) / gs.fps;
    return (t - v.currentTime) / (v.playbackRate || 1);
  }

  // "Watch its life", the drop: the music hushes at once, the impact plays from its hit, and on that hit the
  // music opens to the film's first moment. Runs once, when the screen goes from a remarkable galaxy's intro to its film.
  function drop(now) {
    // no Web Audio sounds: the impact in full (with its swell), and the music opens on its hit, IMPACT_HIT later
    if (!crisp("impact") || !score.data) {            // no Web Audio sounds: the impact in full, the music opens on its hit
      score.dropAt = now + IMPACT_HIT * 1000;
      sfx("impact");
      return;
    }
    // t: now on the audio clock; hit: when the music opens; o: the dials at the film's first moment
    const t = ctx.currentTime, hit = t + DROP_S, o = dialsAt(score.data.snap[0], false);   // the film's first moment
    sfx("impact", 1, t);
    score.dropAt = now + DROP_S * 1000;
    // ! the tick must not touch the dials for 40 ms after the hit: the changes below are already set on the audio clock
    score.holdUntil = score.dropAt + 40;
    // for each dial: down to quiet at once (time constant 0.01 s), then open on the hit (0.03 s)
    for (const [param, quiet, open] of [[bus.lp.frequency, BUILD_FROM, o.lp], [bus.hp.frequency, HP_FULL, o.hp], [bus.gain.gain, 0.04, o.gain]]) {
      param.cancelScheduledValues(t);
      param.setTargetAtTime(quiet, t, 0.01);
      param.setTargetAtTime(open, hit, 0.03);
    }
  }

  // The switched-off line: the boom (from its hit, no swell), the collapse and the drone, all at once, `lead` seconds
  // from now (the frame where the galaxy crosses the line). Runs once per film, from adapt(), when the crossing is
  // less than LOOKAHEAD away (or already passed).
  function switchOff(now, lead, d) {
    // ! I subtract the speakers' delay so the boom is HEARD on the crossing frame, not just sent then
    const ahead = Math.max(0, lead - outLatency()), when = ctx ? ctx.currentTime + ahead : 0;
    score.fired = true;
    score.offAt = now + ahead * 1000;
    score.steep = d.steep;
    // the boom's strength follows the sharpness of the crossing (between 0.3 and 1)
    score.pending = [sfx("boom", Math.min(1, Math.max(0.3, d.steep / 0.7)), when)];
    if (d.steep < 0.5) score.pending.push(sfx("air", 1, when));   // a slow crossing: the boom with a falling breath of air
    startDrone(when);
    if (!ctx) return;
    // the collapse: the dials fall to their switched-off values at the crossing, with the CRISP time constant
    const c = dialsAt(d.cross, true);
    score.holdUntil = score.offAt + 40;
    for (const [param, value] of [[bus.lp.frequency, c.lp], [bus.hp.frequency, c.hp], [bus.gain.gain, c.gain]]) {
      param.cancelScheduledValues(ctx.currentTime);
      param.setTargetAtTime(value, when, CRISP);
    }
  }

  // I glide one dial towards a value from now, with time constant tc (seconds). Runs on each tick, from adapt().
  // * cancelScheduledValues first: a newer setting replaces any older plan for that dial
  function setDial(param, value, tc) {
    const t = ctx.currentTime;
    param.cancelScheduledValues(t);
    param.setTargetAtTime(value, t, tc);
  }

  // The heart of the adaptive music: I follow the screen and the film, set the dials, fire the switch-off.
  // Runs on each tick of the clock (5f) and at once after each change of screen (5h).
  function adapt(now) {
    if (!bus) return;
    const b = document.body.dataset;
    // a new remarkable galaxy on screen: I load its numbers and undo any power-off left from the previous one
    if (b.mode === "showcase" && b.galaxy && b.galaxy !== score.galaxy) {
      Object.assign(score, { galaxy: b.galaxy, data: galaxyData(b.galaxy), fired: false });
      endPowerOff();
    }
    if (b.screen !== score.lastScreen) {                           // a new screen: the build starts, or the drop
      if (b.screen === "meet") score.meetAt = now;
      // ! the drop only fires on the step intro -> film, in showcase mode (not on "Watch again", which stays on film)
      if (b.screen === "film" && score.lastScreen === "meet" && b.mode === "showcase") drop(now);
      if (b.screen !== "film" && b.screen !== "verdict" && b.screen !== "3d") { score.fired = false; endPowerOff(); }
      score.lastScreen = b.screen;
    }
    const sh = shape(now);
    if (sh && now >= score.holdUntil) {              // (a change set ahead on the audio clock is left to happen)
      setDial(bus.lp.frequency, sh.lp, sh.tc);
      setDial(bus.hp.frequency, sh.hp, sh.tc);
      setDial(bus.gain.gain, sh.gain, sh.tc);
    }
    if (sh) score.shape = sh;
    // the switched-off line, crossed in the film (and back before it, on "Watch again": all undone). Its moment in the
    // film is known: within LOOKAHEAD of it, everything is set on the audio clock for that very frame.
    const d = score.data, s = sh && sh.s;
    if (b.mode === "showcase" && b.screen === "film" && !filmOver() && d && d.cross !== null && typeof s === "number") {
      if (!score.fired) {
        const lead = untilCross(d.cross);
        // already past the line (a jump in the film): fire now; else fire ahead, when it is close enough
        if (s >= d.cross) switchOff(now, 0, d);
        else if (lead !== null && lead <= LOOKAHEAD && crisp("boom")) switchOff(now, lead, d);
      } else if (now > score.offAt + 100 && s < d.cross - 0.05) {
        // the film went back before the line ("Watch again"): I undo the switch-off
        score.fired = false;
        endPowerOff();
      }
    }
    // a crash (a sharp crossing, steep >= 0.5) powers the music down: its pitch slides down over 1.4 s
    if (score.fired && score.steep >= 0.5 && now >= score.offAt && !filmOver()) {
      // u: 0 to 1 over POWER_OFF_S; r: the speed, from 1 down to POWER_OFF_RATE
      const u = Math.min(1, (now - score.offAt) / 1000 / POWER_OFF_S);
      const r = 1 - (1 - POWER_OFF_RATE) * u;
      // * only when the change is big enough to matter (0.004), so I do not touch the element on every tick
      players.forEach((p) => { if (isBoss(p.key) && Math.abs(p.audio.playbackRate - r) > 0.004) setPitch(p.audio, r); });
    }
    // the drone's level: 60 % of the music's level while switched off in a remarkable galaxy's film, else silent
    if (drone) drone.level(Math.min(1, master.v * 0.6 * (score.fired && b.mode === "showcase" && !filmOver() ? 1 : 0)));   // (it ends with the film)
  }

  // I undo a switch-off: normal pitch again, the drone stopped, the sounds set ahead and not yet heard cancelled.
  // Runs on a new galaxy, on leaving the film's screens, on "Watch again" before the line.
  function endPowerOff() {
    players.forEach((p) => { if (p.audio.playbackRate !== 1) setPitch(p.audio, 1); });
    if (drone) { drone.stop(); drone = null; }
    score.pending.forEach((src) => { try { if (src) src.stop(); } catch (error) { /* already over */ } });   // set ahead, not heard yet
    score.pending = [];
    score.holdUntil = 0;
  }

  // I start the dark drone of a galaxy that has switched off: from its decoded sound, looping, set to start with
  // the boom (`when`, on the audio clock). Runs from switchOff(). Its level is set on each tick by adapt().
  // drone ends up as an object with two functions: level(v) and stop().
  function startDrone(when = 0) {
    if (drone || !on) return;
    if (crisp("drone")) {
      // src: the decoded drone, looping; g: its volume knob, from silent
      const src = ctx.createBufferSource(), g = ctx.createGain();
      src.buffer = sfxBuf.drone;
      src.loop = true;
      g.gain.value = 0;
      src.connect(g);
      g.connect(ctx.destination);
      src.start(Math.max(ctx.currentTime, when));
      drone = {
        level: (v) => g.gain.setTargetAtTime(v, ctx.currentTime, 0.05),
        stop: () => { try { src.stop(); } catch (error) { /* not started */ } src.disconnect(); g.disconnect(); },
      };
      return;
    }
    // no Web Audio or not decoded: a plain <audio> element instead (it starts now, not exactly on the frame)
    const a = new Audio("audio/sfx/dark-drone.mp3");
    a.loop = true;
    a.volume = 0;
    drone = { level: (v) => { a.volume = Math.min(1, v); }, stop: () => a.pause() };
    const play = a.play();
    if (play && play.catch) play.catch(() => { drone = null; });   // no file or refused: no drone
  }

  // ==================================================================================================
  // # 5f · THE CLOCK: one tick, 30 times a second
  // #   Each tick moves every fade one small step, dips the music under small sounds, starts laps, lets go
  // #   of the tracks that have faded out, and updates the adaptive music. With the music off and silent,
  // #   it stops.
  // ==================================================================================================

  // One tick of the clock. Runs about every 33 ms while the music is on or fading out (started by run()).
  function tick() {
    // dt: the seconds since the last tick. ! capped at 0.5 s: after a hidden tab, fades do not jump all at once.
    const now = performance.now(), dt = Math.min(0.5, (now - last) / 1000);
    // ! the dip under a small sound: down to 0.5 inside its window, back to 1 after; rate 1/0.06 = 60 ms each way
    duck.v = step(duck.v, now >= duck.from && now < duck.until ? 0.5 : 1, 1 / 0.06, dt);   // 60 ms down, 60 ms back up
    last = now;
    master.v = step(master.v, master.target, master.rate, dt);
    players.forEach((p) => {
      p.x = step(p.x, p.target, p.rate, dt);
      // a track's loudness = the overall level × its file's gain × its crossfade share × the dip under small sounds
      const level = Math.min(1, Math.max(0, master.v * p.gain * p.x * duck.v));
      // a boss track's level goes on its Web Audio knob (20 ms glide, no clicks); the others on the element itself
      if (p.vol) p.vol.gain.setTargetAtTime(level, ctx.currentTime, 0.02);
      else p.audio.volume = level;
      // no lap possible (refused): back to the start at the loop point, before any silence or gap
      // ! 0.035 s early: one tick is 0.033 s, so the jump never misses the end
      if (p.jumpBack && !p.audio.paused && p.audio.currentTime >= loopPoint(p) - 0.035) p.audio.currentTime = 0;
    });
    adapt(now);
    // the track playing now: load its next lap a few seconds ahead, then start it
    const current = players[players.length - 1];
    if (on && current && current.target === 1 && !current.lapping && !current.jumpBack && !current.audio.paused) {
      // at: its loop point; t: where it is now (both in seconds)
      const at = loopPoint(current), t = current.audio.currentTime;
      if (Number.isFinite(at)) {
        // ! the next copy is made 8 s before the lap starts, so it has loaded by then
        if (!current.next && t >= at - LAP - 8) current.next = makePlayer(current.key);
        if (t >= at - LAP) lap(current);
      }
    }
    // drop the tracks that have faded out
    players = players.filter((p) => {
      if (p.target === 0 && p.x === 0) { release(p); return false; }
      return true;
    });
    // faded out after "off": pause everything and stop ticking
    if (!on && master.v === 0) {
      players.forEach((p) => p.audio.pause());
      clearInterval(ticker); ticker = null;
    }
  }

  // I start the clock if it is not running. Runs whenever something must move: music on or off, a change of screen,
  // a small sound's dip.
  function run() {
    if (ticker) return;
    last = performance.now();
    ticker = setInterval(tick, 1000 / 30);
  }

  // ==================================================================================================
  // # 5g · THE MUSIC BUTTON AND ITS VOLUME SLIDER
  // #   start() and stop() turn the music on and off with a fade. Browsers only allow sound after a click or
  // #   a tap, so a player who left the music on gets it back at their first gesture on the page.
  // ==================================================================================================

  // I open the volume slider for 4 s (touch screens have no hover to open it). Runs when the music starts or the
  // slider is used.
  function openSlider() {
    if (!box) return;
    box.classList.add("open");
    clearTimeout(openTimer);
    openTimer = setTimeout(() => box.classList.remove("open"), 4000);
  }

  // I show the on/off state and the volume on the button and slider (labels for screen readers included).
  // Runs at load, on each click of the button, each move of the slider, and when the browser refuses to play.
  function show() {
    button.setAttribute("aria-pressed", on ? "true" : "false");
    button.setAttribute("aria-label", on ? "Turn the music off" : "Turn the music on");
    button.title = on ? "Music on" : "Music off";
    if (box) box.classList.toggle("playing", on);
    if (slider) {
      slider.value = String(Math.round(volume * 100));
      // --fill: a CSS variable the slider's style uses to colour its filled part
      slider.style.setProperty("--fill", `${Math.round(volume * 100)}%`);
      slider.setAttribute("aria-valuetext", `${Math.round(volume * 100)} percent`);
    }
  }

  // I turn the music on: the track of the part on screen, with a FADE_IN fade. I return a promise of true (it plays)
  // or false (the browser refused). Runs on a click of the button, on the slider moved while off, or at the first
  // gesture of a player who left the music on.
  function start() {
    on = true; show(); openSlider();
    // ! a browser quirk: Web Audio starts "suspended" and only a user's tap may wake it, so I wake it here
    if (graph() && ctx.state === "suspended") ctx.resume().catch(() => {});   // the tap that turns the sound on wakes it
    preloadAll();                                    // every sound loads now (if not yet): nothing waits after this
    // the track of the part on screen, at full share (a track left from another part is let go)
    const key = scene(), current = players[players.length - 1];
    if (!current || current.key !== key) {
      players.forEach(release);
      const player = makePlayer(key);
      player.x = 1;
      players = [player];
    }
    // * playing: true if the track that should be heard really plays (the last player's answer)
    const playing = Promise.all(players.map(playIt)).then((all) => all[all.length - 1]);
    setMaster(level(), FADE_IN);
    run();
    return playing;
  }

  // Every sound loaded ahead, so no change of music or sound ever waits for the network: the small sounds decoded into
  // memory, and each music track downloaded in full, low priority and one after another (the part on screen first),
  // with a player ready on it.
  // ? Decoding the six tracks too would take about 240 MB of memory; a track already downloaded starts in a few
  // ? hundredths of a second anyway.
  // preloading: the promise of that chain once it has started (null before), so it runs only once.
  let preloading = null;
  // I start loading every sound. Runs when the music starts, or earlier (5j): on a computer once the page has
  // settled, on a phone when the music button is touched.
  function preloadAll() {
    if (preloading) return preloading;
    loadSfx(true);
    // keys: the track on screen first, then the others
    const first = scene(), keys = [first, ...Object.keys(TRACKS).filter((k) => k !== first)];
    // full: download one file completely (the browser then keeps it in its cache), never failing the chain
    const full = (src) => (window.fetch ? fetch(src, { priority: "low" }).then((r) => r.arrayBuffer()).catch(() => null) : Promise.resolve(null));
    // * one track after another (a chain of promises), each downloaded and then primed, so they do not compete
    preloading = keys.reduce((chain, key) => chain.then(() => full(TRACKS[key].src)).then(() => prime(key)), Promise.resolve());
    return preloading;
  }

  // I turn the music off: the drone stops, the slider closes, the music fades out over FADE_OUT.
  // The clock pauses everything once the fade reaches 0. Runs on a click of the button.
  function stop() {
    on = false; show();
    if (drone) { drone.stop(); drone = null; }
    if (box) { clearTimeout(openTimer); box.classList.remove("open"); }
    setMaster(0, FADE_OUT);
    run();
  }

  // the music button: on <-> off, and the choice remembered.
  // * stopPropagation: the click does not reach the page's own click handlers (it is not a game click)
  button.addEventListener("click", (event) => {
    event.stopPropagation();
    if (on) stop(); else start();
    store(KEY, on ? "on" : "off");
  });

  // the slider: each move sets the volume (0 to 1), remembers it, and applies it at once
  if (slider) {
    slider.addEventListener("input", () => {
      volume = Math.min(1, Math.max(0, Number(slider.value) / 100));
      store(VOLUME_KEY, String(volume));
      openSlider();
      if (!on && volume > 0) { start(); store(KEY, "on"); }   // moving the slider while off turns the music on
      // * on: the level jumps straight to the new value (no fade), so the slider feels direct
      else if (on) { master.v = master.target = level(); }
      show();
    });
    slider.addEventListener("click", (event) => event.stopPropagation());
  }

  // Remembered as on: start at the first gesture on the page that the browser accepts for sound.
  // ! a browser quirk: on phones a pointerdown is not enough (only the touchend or click after it), so I keep
  // ! listening until play() succeeds. The `true` in addEventListener catches the gesture before the game sees it.
  if (wanted()) {
    const GESTURES = ["pointerup", "touchend", "click", "keydown"];
    const stopListening = () => GESTURES.forEach((name) => window.removeEventListener(name, resume, true));
    // trying: a start is under way, so a second gesture does not start it twice
    let trying = false;
    // I try to start the music on a gesture. Runs on each listened gesture until it works.
    function resume(event) {
      if (event.target instanceof Node && (box || button).contains(event.target)) { stopListening(); return; }   // the sound controls decide for themselves
      if (on || trying) return;
      trying = true;
      start().then((ok) => { trying = false; if (ok) stopListening(); else stop(); });
    }
    GESTURES.forEach((name) => window.addEventListener(name, resume, true));
  }

  // ==================================================================================================
  // # 5h · FOLLOWING THE GAME: a new screen, a new track
  // #   I watch <body>'s data attributes (a MutationObserver): each time the game changes the screen, I
  // #   follow it with the right track (crossfading). The verdict: a dip, back up after.
  // ==================================================================================================

  // wasOver: was the film over at the previous change (to notice the moment it ends, or plays again)
  let wasOver = false;
  // I follow a change of screen: the right track, the right level, the adaptive music at once.
  // Runs each time <body>'s data-screen / data-mode / data-galaxy changes, #finale shows or hides, or a remarkable
  // galaxy's end panel shows or hides (5i).
  const follow = () => {
    // over: is the film over now; ended: did that just change (the film just ended, or just started again)
    const over = filmOver(), ended = over !== wasOver;
    wasOver = over;
    if (!on) return;
    const key = scene(), current = players[players.length - 1];
    if (isBoss(key) && current && current.key === key && ended) restart(key, over);   // a remarkable galaxy's film ends, or plays again
    // * the cut (a quick stop of the film's music) only when the film just ended and the home music comes back
    else switchTo(key, key === "menu" && Boolean(current) && current.key !== "menu" && over);
    setMaster(level(), CROSS);
    run();
    adapt(performance.now());                       // the drop and the dials answer the change at once, not at the next tick
  };

  // I play the same boss track afresh from its start: its muffled intro version when the film ends (as on its intro
  // screen), its film version when it plays again. The track playing goes with a short END_FADE fade.
  // Runs from follow(), when a remarkable galaxy's film ends or plays again.
  function restart(key, over) {
    const fresh = makePlayer(key);
    players.forEach((p) => { p.target = 0; p.rate = 1 / END_FADE; });
    Object.assign(fresh, { target: 1, rate: 1 / END_FADE });
    players.push(fresh);
    if (over) score.meetAt = performance.now();      // the build starts again, muffled
    playIt(fresh);
  }
  // the watchers: <body>'s three data attributes, and whether the #finale layer is hidden
  new MutationObserver(follow).observe(document.body, { attributes: true, attributeFilter: ["data-screen", "data-mode", "data-galaxy"] });
  const finale = document.getElementById("finale");
  if (finale) new MutationObserver(follow).observe(finale, { attributes: true, attributeFilter: ["hidden"] });

  // ==================================================================================================
  // # 5i · SMALL SOUNDS OF THE INTERFACE: clicks, hover ticks, the bet, the verdict
  // #   Decoded once into memory, then played on the audio clock (no delay). If that is not possible, a copy
  // #   of an <audio> element plays instead. Clicks are caught for the whole page in one place.
  // ==================================================================================================
  // Only while the sound is on, and at the slider's volume: a soft click for buttons, answers and cards, a richer
  // one for Start, "Watch its life" and "Show the future", a "locked in" for the bet, and a short sting when the
  // verdict appears (switched off, or kept making stars).
  // ? the fields of each sound: src its file; gain its loudness; use another sound's decoded file; rate its speed
  // ? (higher = higher pitch); light = no dip of the music, and never as a media copy; at = where it starts in its file.
  const SFX = {
    click: { src: "audio/sfx/ui-click.mp3", gain: 0.6 },
    // the pointer (or the keyboard) moving onto something to press: the same tick, higher and about 12 dB softer, no dip
    hover: { src: "audio/sfx/ui-click.mp3", use: "click", gain: 0.15, rate: 1.6, light: true },
    start: { src: "audio/sfx/ui-start.mp3", gain: 0.7 },
    bet: { src: "audio/sfx/bet-lock.mp3", gain: 0.8 },
    off: { src: "audio/sfx/verdict-off.mp3", gain: 0.9 },
    on: { src: "audio/sfx/verdict-on.mp3", gain: 0.9 },
    // ! `at` values are tuned to the files (see IMPACT_HIT, DROP_S, BOOM_HIT in 5e): a new file needs new values
    impact: { src: "audio/sfx/watch-impact.mp3", gain: 1, at: IMPACT_HIT - DROP_S },   // the drop on "Watch its life"
    boom: { src: "audio/sfx/shutdown-boom.mp3", gain: 1, at: BOOM_HIT },  // crossing the switched-off line: its hit at once
    air: { src: "audio/sfx/fade-air.mp3", gain: 0.9 },            // ... slowly
    drone: { src: "audio/sfx/dark-drone.mp3", gain: 1 },          // (played by startDrone)
  };
  // `at`: where a sound starts in its file (the part before is left out, so its hit comes at once)

  // The small sounds are fetched and decoded once, in the background, then each plays from memory on the audio clock:
  // no load, no decoder start.
  // * I decode with an OfflineAudioContext: it opens no sound device, so nothing is asked of the browser before the
  // * music is turned on.
  // sfxBuf: the decoded sounds, by name. sfxEl: <audio> elements for the fallback. asked: names already fetched.
  const sfxBuf = {}, sfxEl = {}, asked = new Set();
  // dec: the offline decoder (undefined = not tried yet, null = not available)
  let dec;
  // I fetch and decode the small sounds (the long drone only with drone = true: it is needed only once the sound is on).
  // Runs from preloadAll(); each sound is fetched only once.
  function loadSfx(drone = false) {
    if (dec === undefined) {
      const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      // a tiny offline context (1 channel, 1 sample, 48 kHz): only its decoder is used
      try { dec = OAC && window.fetch ? new OAC(1, 1, 48000) : null; } catch (error) { dec = null; }
    }
    if (!dec) return;
    for (const [name, s] of Object.entries(SFX)) {
      if (asked.has(name) || s.use || (name === "drone" && !drone)) continue;   // (`use`: another sound's file)
      asked.add(name);
      fetch(s.src, { priority: "low" })
        .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status)))))
        .then((data) => dec.decodeAudioData(data))
        .then((buffer) => { sfxBuf[name] = buffer; })
        .catch(() => { /* this one plays as a media copy */ });
    }
  }
  // I plan the music's dip under a small sound: from time t (ms, performance.now) for 300 ms, and make sure the clock runs.
  function duckAt(t) { duck.from = t; duck.until = t + 300; run(); }
  // I play a small sound now (or at `when`, on the audio clock), at `strength` (0 to 1).
  // I return its Web Audio source when it is set on the audio clock (so it can be cancelled), else null.
  // Runs on clicks, hovers, the verdict, the drop and the switch-off.
  function sfx(name, strength = 1, when = 0) {
    const s = SFX[name];
    if (!on || !s || volume === 0) return null;
    // ! the level: in step with the slider (DEFAULT_VOLUME gives 0.9 × gain), tuned by ear
    const level = Math.min(1, (volume / DEFAULT_VOLUME) * 0.9 * s.gain * strength);   // about 5 dB above where it was
    if (crisp(name)) {
      // t: when it starts on the audio clock (never in the past); src: the decoded sound; g: its volume knob
      const t = Math.max(ctx.currentTime, when), src = ctx.createBufferSource(), g = ctx.createGain();
      src.buffer = sfxBuf[s.use || name];
      if (s.rate) src.playbackRate.value = s.rate;
      src.connect(g);
      g.connect(ctx.destination);
      // ! cutting into the middle of a file (at): a 4 ms ramp up from silence, else a click is heard
      if (s.at) { g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(level, t + 0.004); }   // cut in: a 4 ms edge, no click
      else g.gain.value = level;
      src.onended = () => { src.disconnect(); g.disconnect(); };
      src.start(t, s.at || 0);
      // the music's dip, at the moment the sound starts (converted from the audio clock to page time)
      if (!s.light) duckAt(performance.now() + (t - ctx.currentTime) * 1000);
      return src;
    }
    if (s.light) return null;                       // a hover tick only from memory: never a media copy
    // no Web Audio, or not decoded yet: a media copy, as before (so the same sound can overlap itself)
    if (!sfxEl[name]) { sfxEl[name] = new Audio(s.src); sfxEl[name].preload = "auto"; }
    const a = sfxEl[name].cloneNode();
    a.volume = level;
    duckAt(performance.now());
    const play = a.play();
    if (play && play.catch) play.catch(() => {});   // a missing file or a refused sound: nothing to hear, nothing breaks
    return null;
  }
  // Every click on a button in the page: the bet sound on an answer of the bet, the richer sound on the three
  // "go" buttons, a soft click on everything else. (The `true` catches it before the game's own handlers.)
  document.addEventListener("click", (event) => {
    const el = event.target instanceof Element ? event.target.closest("button") : null;
    if (!el || el.disabled || (box && box.contains(el))) return;   // the music button and its slider make no click
    if (el.matches("[data-guess]")) sfx("bet");
    else if (el.id === "go-choose" || el.id === "meet-go" || el.id === "play-future") sfx("start");
    else sfx("click");
  }, true);
  // A soft tick each time the pointer moves onto a button, a card, an answer or a remarkable galaxy on the map (a mouse
  // or a pen: a finger has no hover), and when the keyboard moves to one. Sweeping across a row ticks once per button,
  // at most one tick every 40 ms.
  // hovered: the thing under the pointer now; lastTick: when the last tick played (ms); skyHand: is the map's
  // pointer a hand now
  let hovered = null, lastTick = 0, skyHand = false;
  // I play the hover tick for a newly entered element (once per element, at most every 40 ms).
  // Runs on pointerover, on keyboard focus, and when the map's pointer turns into a hand.
  function tickOn(el) {
    if (el === hovered) return;                     // still on the same one (or between its own words)
    hovered = el;
    if (!el || el.disabled || (box && box.contains(el))) return;
    const now = performance.now();
    // ! 40 ms: tuned so a quick sweep across a row of buttons does not rattle
    if (now - lastTick < 40) return;
    lastTick = now;
    sfx("hover");
  }
  document.addEventListener("pointerover", (event) => {
    if (event.pointerType === "touch") return;
    tickOn(event.target instanceof Element ? event.target.closest("button") : null);
  }, true);
  document.addEventListener("focusin", (event) => {
    const el = event.target instanceof Element ? event.target.closest("button") : null;
    if (el && el.matches(":focus-visible")) { hovered = null; tickOn(el); }   // the keyboard (not a click's focus)
  });
  // the map's remarkable galaxies: the sky's pointer turns into a hand over one (game.js sets the cursor). I watch
  // the sky's style and tick when the hand appears.
  const skyEl = document.getElementById("sky");
  if (skyEl) {
    new MutationObserver(() => {
      const hand = skyEl.style.cursor === "pointer";
      if (hand && !skyHand) tickOn(skyEl);
      else if (!hand && hovered === skyEl) hovered = null;
      skyHand = hand;
    }).observe(skyEl, { attributes: true, attributeFilter: ["style"] });
  }
  // The verdict sting: in a game, when its word appears in large type (#finale gets the class "word"); "off" if
  // the galaxy switched off, "on" if it kept making stars. shown: was the word already showing (so it plays once).
  if (finale) {
    let shown = false;
    new MutationObserver(() => {
      const now = finale.classList.contains("word");
      if (now && !shown) sfx(document.getElementById("finale-word")?.classList.contains("off") ? "off" : "on");
      shown = now;
    }).observe(finale, { attributes: true, attributeFilter: ["class"] });
  }
  // For a remarkable galaxy: the sting when its end panel appears, and the music follows it (5h)
  const showEnd = document.querySelector('.phase[data-phase="show-end"]');
  if (showEnd) {
    new MutationObserver(() => {
      if (!showEnd.hidden) sfx(document.getElementById("show-truth")?.classList.contains("off") ? "off" : "on");
      follow();                                     // its end panel (or "Watch again"): the music changes with it
    }).observe(showEnd, { attributes: true, attributeFilter: ["hidden"] });
  }

  // ==================================================================================================
  // # 5j · LOADING AHEAD, AND A READ-ONLY WINDOW FOR CHECKS
  // #   Ready for the tap that turns the sound on: the small sounds decode and the tracks load. On a computer
  // #   (not saving data) once the page has settled; on a phone only when the music button is touched or
  // #   focused, so a player who never turns the sound on downloads nothing.
  // ==================================================================================================

  // I start loading everything (preloadAll runs only once, however often this is called)
  const ready = () => { preloadAll(); };
  if (ROOMY) {
    // a computer: when the browser is idle after the page has fully loaded
    const warm = () => idle(ready);
    if (document.readyState === "complete") warm(); else window.addEventListener("load", warm, { once: true });
  }
  // any device: as soon as the pointer, a finger or the keyboard reaches the music controls
  ["pointerenter", "pointerdown", "touchstart", "focusin"].forEach((name) => (box || button).addEventListener(name, ready, { once: true, passive: true }));

  // The adaptive music's state, for checking by measurement (read only): the tests call window.gameSound.state()
  // in the browser to see what the music is doing. Each entry of tracks is
  // [track, crossfade share, target, time in the file, element volume, goes through Web Audio].
  window.gameSound = { state: () => ({ on, galaxy: score.galaxy, shape: score.shape, fired: score.fired, graph: Boolean(bus),
    cross: score.data ? score.data.cross : null, steep: score.data ? score.data.steep : null,
    rate: players.length ? players[players.length - 1].audio.playbackRate : 1, drone: Boolean(drone),
    tracks: players.map((p) => [p.key, +p.x.toFixed(2), p.target, +p.audio.currentTime.toFixed(1), +p.audio.volume.toFixed(2), Boolean(p.vol)]) }) };

  // at load: the button and slider show the saved state (music off until a gesture, the saved volume)
  show();
})();
