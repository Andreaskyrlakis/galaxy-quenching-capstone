# Code guide: "Will it switch off?"

This guide tells you **in which order to read the game's code**, how a game flows from screen to screen, and
where each thing lives. You do not need to be a programmer: every file starts with a short "what this file does",
every function has a one-line comment saying what it does and when it runs, and the comments are written in plain
English, in the first person ("I load the data, I draw the sky").

## 1. The seven parts

The code is cut into seven numbered parts. The numbers are the same in every file, in this guide and in `game.css`.

| Part | Name | Where | In one line |
|---|---|---|---|
| 0 | SETTINGS | `game.js` (top) | every option, timing and word of the game, and the `state` of a round |
| 1 | DATA | `game.js` | where the films are; what the player has already met (kept in the browser) |
| 2 | MATHS | `game.js` | answers -> box of galaxies -> one galaxy; how many galaxies fit; "billion years ago" |
| 3 | DRAWING | `sky.js`, `viewer3d.js`, `charts.js` | the sky of points, the 3D galaxy, the live charts |
| 4 | SCREENS | `screens/4a-…` to `screens/4i-…` | one file per part of the game, in the order a player meets them |
| 5 | SOUND | `sound.js` | the music and the small sounds |
| 6 | STARTUP | `game.js` (bottom) | load the data, build the sky, connect every button |

Each part starts with a big framed banner that you can spot anywhere (GitHub, Nuvolos, any editor):

```js
// ==================================================================================================
// # 2 · MATHS: from the player's answers to a galaxy
// #   The four answers (size, gas, black hole, where it lives) make a "box" of galaxies ...
// ==================================================================================================
```

A smaller section inside a part looks like `// ---- 0e · the four questions -----------`.

## 2. Reading order

Read the files in this order. Each file's header also says which file to read next.

| Step | File | Lines | What you learn |
|---|---|---|---|
| 1 | `index.html` (the map at the top of `<body>`) | ~60 | the seven screens of the page and their ids |
| 2 | `game.js` | ~730 | parts 0, 1, 2 and 6: the settings, the data, the maths, and how the game starts |
| 3 | `screens/4a-screens.js` | ~110 | how the page changes screen (`showScreen()`) |
| 4 | `screens/4b-choose.js` | ~500 | the four questions, the rolling counter, the narrowing sky |
| 5 | `screens/4c-film.js` | ~640 | the film player, the bet, the model "thinking" |
| 6 | `screens/4d-suspense.js` | ~390 | the future film, the model's gauge, the slowed end, the black, the big verdict |
| 7 | `screens/4e-verdict.js` | ~130 | who was right, the score |
| 8 | `screens/4f-showcase.js` | ~460 | the three remarkable galaxies, the home cards and the home map |
| 9 | `screens/4g-fullscreen.js` | ~115 | full screen |
| 10 | `screens/4h-view3d.js` | ~360 | the 3D screen's time bar |
| 11 | `screens/4i-opening.js` | ~250 | the opening (a galaxy shrinks into its point of light) |
| 12 | `sky.js` | ~790 | how the 12,710 points are drawn (part 3) |
| 13 | `charts.js` | ~1010 | how the charts are drawn (part 3) |
| 14 | `viewer3d.js` | ~1040 | how the 3D galaxy is drawn with three.js (part 3; the hardest file, read it last among the drawings) |
| 15 | `sound.js` | ~1030 | the music (part 5) |

Steps 1 to 11 are the game itself (about 3,500 lines). Steps 12 to 15 are the "engines" it calls; you can read
them later, or only their headers.

## 3. How a game flows, screen by screen

Each box is a screen (`<body data-screen="...">`). The arrows say which button leads where, and in which file
the code runs.

```
                         ┌─────────────────────────────┐
     page opens  ──────► │ opening (4i)                │  once per visit; any key or click skips it
                         └──────────────┬──────────────┘
                                        ▼
                         ┌─────────────────────────────┐
                         │ home                        │ ◄──── the title in the top bar, from anywhere
                         │ sky + Start + three cards   │
                         └───┬──────────────────┬──────┘
                 Start (4b)  │                  │  a card, or "Meet three remarkable galaxies" (4f)
                             ▼                  ▼
           ┌──────────────────────────┐   ┌──────────────────────────┐
           │ choose                   │   │ showcase (the list) / meet│
           │ 4 questions, the counter │   │ one galaxy, "Watch its    │
           └────────────┬─────────────┘   │ life"                     │
       Watch its past   │  (4c)           └─────────────┬────────────┘
                        ▼                               │ (4c, 4f)
           ┌──────────────────────────────────────────┐ │
           │ film                                      │◄┘
           │  past ─► bet ─► model thinking (6.4 s)   │   a remarkable galaxy: past runs straight into
           │       ─► Show the future (4d) ─► slowed   │   its future, no bet, then its end panel
           │       end ─► black ─► big verdict word    │   ("Watch again" / "See it in 3D")
           └────────────────────┬─────────────────────┘
                                ▼  (4e)
           ┌──────────────────────────────────────────┐
           │ verdict                                   │  Play again ─► choose
           │ the truth, both bets, the score,          │  Watch the future again ─► film ─► verdict
           │ the sky coloured by the model's chance    │
           └────────────────────┬─────────────────────┘
                     See it in 3D│  (4h)
                                ▼
           ┌──────────────────────────────────────────┐
           │ 3d                                        │  Back ─► verdict (or the film's end panel)
           │ the galaxy's real particles through time  │
           └──────────────────────────────────────────┘
```

All along, `sound.js` (part 5) watches `<body data-screen>` and changes the music; it never calls the game.

## 4. The comment tags (and their colours in VS Code)

| Tag | Meaning | Colour in VS Code |
|---|---|---|
| `// # …` | a part's or a file's title (inside a `=====` banner) | bold cyan |
| `// ====…` | the lines of a banner | cyan |
| `// ---- …` | a smaller section inside a part | soft cyan |
| `// ! …` | **warning**: do not change this lightly (a timing tuned by eye or ear, an order that matters, a browser quirk) | red |
| `// * …` | **explanation**: why it is done this way | green |
| `// ? …` | **note**: background, a source, a fact | blue |
| `// …` | a plain comment | grey (as usual) |

The colours come from the free VS Code extension **Better Comments** (`aaron-bond.better-comments`), which each reader
can install. Without it, and on GitHub and Nuvolos, the tags show without colour, but the banners stay easy to see.

## 5. What is in each file

### `game.js`: parts 0, 1, 2 and 6

| Part | Main names |
|---|---|
| 0 Settings | `MEDIA_BASE`, `REDUCED_MOTION`, `CHARTS`, `MODEL_INPUTS`, `MODEL_THINKING_MS` / `MODEL_THINKING_HOLD_MS`, `PAUSE_BEFORE_FUTURE_MS`, `SUSPENSE`, `QUESTION_KEYS`, `SHORT_ANSWERS`, `QUESTION_TOPICS`; the screens' settings (`SCREEN_ORDER`, `COUNTER_ROLL_MS`, `NEXT_QUESTION_DELAY_MS`, `REEL_REST_POSITION`, `GAUGE_DIAL`, `ICON_RIGHT` / `ICON_WRONG`, `SHOWCASE_INTRO`, `SECONDS_PER_SNAPSHOT_3D`, `OPENING_MS`); `byId()`; the `state` of a round; `gameData`, `sky`, `skyData`, `skyEdges` |
| 1 Data | `mediaFile()` (a galaxy's file address); `playedBoxes`, `foundGalaxies`, `rememberGalaxyMet()` (the browser's memory) |
| 2 Maths | `findChosenBox()`, `pickGalaxyToPlay()`, `whichPointsFit()`, `countGalaxiesThatFit()`, `billionYearsAgo()`, `billionYearsAgoAnyGalaxy()` |
| 6 Startup | `startGame()` calls, in this order: `loadData()`, `showSkyAndOpening()`, then one `wire…()` per part of the page (`wireStartAndHome()`, `wireQuestions()`, `wireFilm()`, `wireFullScreen()`, `wireVerdict()`, `wireRemarkableGalaxies()`, `wireGalaxyMetBefore()`, `wireShowcaseEnd()`, `wire3dScreen()`), then `startFrameLoopAndLayout()` |

### `screens/`: part 4

| File | Main functions |
|---|---|
| `4a-screens.js` | `showScreen()`, `slideOldScreenOut()`, `fitSkyToScreen()` |
| `4b-choose.js` | the rolling counter (`showCount()`, `rollReel()`, `openSlot()`, `foldSlot()`), `showQuestion()`, `answerQuestion()`, `markPlayableAnswers()`, the row of answers (`renderAnswerRow()`), `openChooseScreen()` |
| `4c-film.js` | `playClip()`, loading ahead (`preloadClip()`), the handoff (`startHandoff()`, `finishHandoff()`), the labels (`updateFilmLabels()`), `tick()` (every frame), `startRound()`, `onClipEnded()`, `makeGuess()`, `showModelReading()` |
| `4d-suspense.js` | `startFuture()`, the gauge (`sealGauge()`, `swingNeedle()`, `landNeedle()`, `showNeedleLanding()`), `checkSlowEnd()`, `startFinale()`, `endSuspense()` |
| `4e-verdict.js` | `revealTruth()` (`countScore()`, `writeVerdict()`, `writeBoxShare()`), `backToSky()` |
| `4f-showcase.js` | `openShowcaseList()`, `openMeetScreen()`, `morphCardAndIntro()`, `startShowcaseFilm()`, `watchAgain()`, `buildHomeCards()`, `homeMapMarks()`, `galaxyThumbnail()` |
| `4g-fullscreen.js` | `toggleFullScreen()`, `togglePageFullScreen()`, `fullScreenChanged()` |
| `4h-view3d.js` | `open3dScreen()`, `setupTimeBar()`, `cloudAt()`, `blendAt()`, `draw3dFrame()`, `tick3d()`, `wire3dControls()` |
| `4i-opening.js` | `playOpening()`, `startPullBack()`, `describeHeroGalaxy()`, `describeMotionFilms()` |

### Part 3: the drawings

| File | What it gives the game |
|---|---|
| `sky.js` | class `Sky`: the 12,710 points with their halos and twinkle; the plain, narrowed and coloured looks; the marks and names on the home map |
| `charts.js` | `filmPosition()` and `lookbackAt()` (film time -> cosmic time); `drawSsfr()` (star formation), `drawFuel()`, `drawDistance()`, `drawTimeCurve()` (under the 3D time bar), `percent()` |
| `viewer3d.js` | class `GalaxyViewer` (three.js): reads `cloud_<snap>.bin`, colours the particles, the camera and its opening glide, the automatic exposure, the fade between two clouds |

### `sound.js`: part 5

`sound.js` never calls `game.js` or the `screens/` files: it only watches the page (`<body data-screen / data-mode /
data-galaxy>`, the `#finale` layer, the film element) and reads `window.gameScore` (each galaxy's numbers, set in
`loadData()`). Its code is exactly the one that was tested by ear; only its comments were rewritten.

| Section | What it does | Main names |
|---|---|---|
| 5a Settings | the tracks and their loudness, the fade times | `TRACKS`, `BOSS`, `FADE_IN`, `CROSS`, `LAP` |
| 5b State and memory | on/off and volume, kept in the browser | `on`, `volume`, `master`, `duck` |
| 5c Which track | the track for the screen shown, lower during the verdict | `scene()`, `filmOver()`, `level()` |
| 5d Track players | loading ahead, laps without a gap, crossfades | `prime()`, `makePlayer()`, `lap()`, `switchTo()` |
| 5e Adaptive boss music | filters whose dials follow the galaxy's star formation and fuel; the boom at the switch-off | `graph()`, `galaxyData()`, `dialsAt()`, `drop()`, `switchOff()`, `adapt()` |
| 5f The clock | 30 ticks a second: fades, laps, clean-up | `tick()`, `run()` |
| 5g Button and slider | turning the music on and off | `start()`, `stop()`, `show()`, `preloadAll()` |
| 5h Following the game | a new screen -> a new track | `follow` (a `MutationObserver`), `restart()` |
| 5i Small sounds | click, hover tick, bet, verdict, impact, boom | `SFX`, `loadSfx()`, `sfx()`, `tickOn()` |
| 5j Loading ahead | what loads before the music is on; `window.gameSound` for checks | `ready` |

### How the files load

`index.html` loads one module, `game.js`. It imports `charts.js`, `sky.js` and the nine `screens/` files, and the
screen files import what they need from `game.js` and from each other. The browser runs each file once:
`charts.js`, `sky.js` and the `screens/` files first, `game.js` last, so by the time `startGame()` runs every
function exists. The `<link rel="modulepreload">` lines in the `<head>` only fetch the files early, all at once.
`viewer3d.js` (and three.js) load the first time the 3D view opens. `sound.js` is a plain script that runs on its own.

Two rules keep this working:

- every setting lives in part 0 of `game.js`; a screen file imports the ones it uses;
- a variable that changes (`gameData`, `sky`, `viewer`...) can only be changed in the file that declares it.
  `game.js` sets `gameData`, `sky`, `skyData` and `skyEdges` in `startGame()`, and `screens/4h-view3d.js` sets
  `viewer`. The other files read the current value through their import.

## 6. From the TNG simulation to the screen

```
TNG100-1 catalogue + merger trees + snapshots 72..84 (TNG JupyterLab)
  │  src/game_galaxies.py        pool of training galaxies, model's out-of-part chance, boxes, one galaxy per box
  ▼
data/game/game_galaxies.csv, game_pool.csv
  │  src/tng_game_render.py      (on the Lab) the past/future films, posters, labels, 3D particle extracts
  │  src/game_showcase_motion.py the "motion" films of the remarkable galaxies
  │  src/game_cosmic_web*.py     the cosmic-web background (docs/game/bg/)
  ▼
data/game/lab/<id>/  (films, posters, quantities.csv, meta.json, extracts/*.f32)
  │  src/game_assets.py          packs everything for the page
  ▼
docs/game/data/game.json   docs/game/data/map.json   docs/game/media/<id>/*.mp4, *.jpg, cloud_*.bin
  │  game.js     startGame(): fetch game.json + map.json      (part 6)
  │  game.js     answers -> box -> galaxy                      (part 2)
  │  sky.js      draws the 12,710 points                       (part 3)
  │  screens/    the screens, film, bet, gauge, verdict         (part 4)
  │  charts.js   the live chart under the film                 (part 3)
  │  viewer3d.js reads cloud_<snap>.bin, draws in 3D           (part 3)
  │  sound.js    follows <body data-screen/data-mode>          (part 5)
  ▼
the screen
```

The Python scripts in `src/` use their own block numbers (0 settings, 1 data, 2 processing, 3 rendering,
4 writing the files, 5 running the script).

## 7. The data files

**`data/game.json`** (written by `src/game_assets.py`):

- `snapshots` (72 … 84), `decision_snapshot` (78: the moment of the bet), `fps` (30), `timeline` (frames held and
  frames per snapshot in the films), `quenched_ssfr` (1e-11 per year: the "switched off" line), `threshold` (the
  model's decision line, about 0.32), `pool` (`n`, `quenched_share`).
- `boxes`: one per mix of answers: `size`, `gas`, `wind`, `place`, `n` galaxies, `n_quenched`, `quenched_share`,
  `keeper` (the most typical galaxy, its film plays), `quencher` (the most typical one that switched off), `galaxies`.
- `galaxies`: by id: `model_probability`, `quenched` (the truth), `is_central`, `map_x` / `map_y` (its point in the
  sky), `films` (which MP4s exist), `labels` (the numbers written over the film, frame by frame), `series` (one value
  per snapshot: `lookback`, `mstar`, `mgas`, `sfr`, `ssfr`, `bh_mass`, energies, `halo_mass`, `host_dist_*`…),
  `cloud_steps` (the 3D snapshots), `cloud_scale_kpc`.
- `showcase`: the three remarkable galaxies (`id`, `title`, `story`, `thumb`, `meet`); `hero`: the opening picture;
  `motion_ids`: galaxies whose films are of the "motion" style.

**`data/map.json`**: the sky. `fields` names the columns of each point in `points` (12,710 rows):
`x` (log stellar mass), `y` (log gas / stars), `chance` (the model's), `quenched`, `is_central`, `id`, `wind`, `box`;
`edges` gives the tertile cuts of the size and gas answers.

**`media/<id>/cloud_<snap>.bin`**: one 10-byte record per particle, little-endian: `int16 x, y, z` (position /
`cloud_scale_kpc` × 32767), `uint8 kind` (0 gas, 1 star), `uint8 value` (gas: star-formation class; star: age class),
`uint16 size` (in 0.01 kpc). Written by `cloud()` in `game_assets.py`, read by `viewer3d.js`.

## 8. Where to change common things

- A word on screen: `index.html` (fixed text), `game.js` part 0 (`SHORT_ANSWERS`, `MODEL_INPUTS`, `QUESTION_TOPICS`, `SHOWCASE_INTRO`) or the screen file that writes the text (`screens/`).
- A timing: `game.js` part 0 (`MODEL_THINKING_MS`, `SUSPENSE`, `PAUSE_BEFORE_FUTURE_MS`, `COUNTER_ROLL_MS`, `NEXT_QUESTION_DELAY_MS`, `OPENING_MS`).
- A colour: `game.css` part 0 (variables), `charts.js` `COLOURS`, `sky.js` settings.
- A music track or its loudness: `sound.js` 5a (`TRACKS`, `BOSS`).
- Which galaxies play: `src/game_galaxies.py` (`pick()`), then `src/game_assets.py` to rebuild `game.json`.
