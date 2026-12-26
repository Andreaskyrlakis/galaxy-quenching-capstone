// ==================================================================================================
// # FILE: screens/4b-choose.js  ·  PART 4b · SCREENS: choosing a galaxy
// #   The "choose" screen: four questions, one at a time (size, gas, black hole, where it lives).
// #   Each answer narrows the sky to the galaxies that fit and rolls a counter down; answers that lead
// #   to no film are dimmed. Once the four are given, "Watch its past" appears.
// #   Read it after: 4a-screens.js.   Used by: game.js (the buttons), 4f-showcase.js.
// ==================================================================================================

import {
  byId, countGalaxiesThatFit, COUNTER_ROLL_MS, findChosenBox, gameData, boxKeyOf, NEXT_QUESTION_DELAY_MS, playedBoxes,
  QUESTION_KEYS, QUESTION_TOPICS, REDUCED_MOTION, REEL_REST_POSITION, SHORT_ANSWERS, sky, state, whichPointsFit,
} from "../game.js";
import { fitSkyToScreen, showScreen } from "./4a-screens.js";
import { endSuspense } from "./4d-suspense.js";


// ==================================================================================================
// # 4b · THE ROLLING COUNTER
// #   How many galaxies fit: a counter whose digits roll on reels, like an old car's mileage counter,
// #   right beside the open question. A choice rolls it down while the galaxies that no longer fit fade
// #   out of the sky; then the next question comes in and the counter glides to it. Once the four
// #   answers are given, it glides down to the line above "Watch its past".
// ==================================================================================================

// The counter's memory:
//   slots:      one per character of the number shown, units first (slot 0 is always the units)
//   value:      the number shown (null before the first one)
//   digitWidth: the width of one digit, in em, once measured (0 before)
//   waiting:    whether I am waiting for the counter's font to load, to measure again
const counter = { slots: [], value: null, digitWidth: 0, waiting: false };

// The timer that opens the next question a moment after a choice.
let nextQuestionTimer = 0;

// I make a new place of the counter: a comma, or a digit whose reel holds five turns of 0 to 9.
// Runs when the number grows a digit.
function makeSlot(isComma) {
  const element = document.createElement("span");
  if (isComma) {
    element.className = "odo-c";
    element.textContent = ",";
    return { comma: isComma, el: element };
  }
  element.className = "odo-d";
  const reel = document.createElement("span");
  reel.className = "odo-reel";
  reel.innerHTML = "<i>0</i><i>1</i><i>2</i><i>3</i><i>4</i><i>5</i><i>6</i><i>7</i><i>8</i><i>9</i>".repeat(5);
  element.appendChild(reel);
  // token: a number that changes at each roll, so an old "back to rest" can tell it is out of date
  return { comma: isComma, el: element, reel, token: 0 };
}

// I move a reel to a position (in digits from its top), at once (milliseconds = 0) or as a smooth roll.
function placeReel(slot, position, milliseconds = 0) {
  if (milliseconds) slot.reel.style.transition = `transform ${milliseconds}ms cubic-bezier(0.2, 0.75, 0.25, 1)`;
  else slot.reel.style.transition = "none";
  slot.reel.style.transform = `translateY(${(-position).toFixed(3)}em)`;
}

// I roll one reel to a digit: down (the digit falls, counting down) or up, with extra whole turns if asked.
// Runs for each digit of the counter when the number changes.
function rollReel(slot, digit, goingDown, extraTurns, milliseconds) {
  const reelStyle = getComputedStyle(slot.reel);
  const fontPixels = parseFloat(reelStyle.fontSize) || 16;
  // where the reel stands now, in digits (read from its CSS transform, which may be half-way through a roll)
  let positionNow = REEL_REST_POSITION + digit;
  if (reelStyle.transform && reelStyle.transform !== "none") {
    positionNow = -new DOMMatrixReadOnly(reelStyle.transform).m42 / fontPixels;
  }
  // * The same picture, moved to the middle turn of the reel (so there is room to roll either way).
  const from = REEL_REST_POSITION + (((positionNow % 10) + 10) % 10);
  let to = REEL_REST_POSITION + digit;
  if (Math.abs(from - to) < 0.01 && !extraTurns) {
    placeReel(slot, to);
    return;
  }
  if (goingDown) {
    if (to >= from - 0.01) to -= 10;
    to -= 10 * extraTurns;
  } else if (to <= from + 0.01) {
    to += 10;
  }
  slot.token += 1;
  const token = slot.token;                         // a newer roll of this reel cancels the "back to rest" below
  placeReel(slot, from);
  void slot.reel.offsetWidth;                      // ! I make the browser apply the start position before the roll
  placeReel(slot, to, milliseconds);
  // back to the resting turn, unseen (the same digit shows), once the roll is over
  setTimeout(() => {
    if (slot.token === token) placeReel(slot, REEL_REST_POSITION + digit);
  }, milliseconds + 40);
}

// I measure the width of a digit in the counter's font (on screen, once its font has loaded). If the font is
// still loading, I measure again once it is there. Runs the first time the counter shows a number.
function measureDigitWidth(countBox) {
  const probe = document.createElement("span");
  probe.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap";
  countBox.appendChild(probe);
  let widest = 0;
  for (const digit of "0123456789") {
    probe.textContent = digit;
    widest = Math.max(widest, probe.getBoundingClientRect().width);
  }
  probe.remove();
  const fontPixels = parseFloat(getComputedStyle(countBox).fontSize);
  const fontReady = !document.fonts || document.fonts.check(`300 ${fontPixels}px Unbounded`);
  const measured = widest > 0 && fontPixels > 0;
  if (measured && fontReady) {
    counter.digitWidth = widest / fontPixels;
    countBox.style.setProperty("--dw", `${counter.digitWidth.toFixed(3)}em`);
  } else if (measured && !counter.waiting) {
    counter.waiting = true;
    document.fonts.load(`300 ${fontPixels}px Unbounded`).then(() => {
      counter.digitWidth = 0;
      counter.waiting = false;
      if (counter.value !== null) showCount(counter.value, false);
    }).catch(() => {});
  }
}

// A place the number no longer has (1,328 -> 984): it folds away, then leaves the counter.
function foldSlot(slot) {
  if (!slot || slot.el.classList.contains("odo-out")) return;
  slot.el.classList.add("odo-out");
  const element = slot.el;
  setTimeout(() => {
    if (!element.classList.contains("odo-out")) return;   // it came back in the meantime
    element.remove();
    const keptSlots = [];
    for (const other of counter.slots) {
      if (other.el !== element) keptSlots.push(other);
    }
    counter.slots = keptSlots;
  }, 450);
}

// A new place on the left (984 -> 1,328): it opens (when the counter rolls) and shows its digit at rest.
function openSlot(countBox, index, character, rolling) {
  const slot = makeSlot(character === ",");
  counter.slots[index] = slot;
  countBox.prepend(slot.el);
  if (rolling) {
    slot.el.classList.add("odo-out");
    // ! two frames later, so the browser draws it folded first and then opens it
    requestAnimationFrame(() => requestAnimationFrame(() => slot.el.classList.remove("odo-out")));
  }
  if (!slot.comma) placeReel(slot, REEL_REST_POSITION + Number(character));
  return slot;
}

// How many extra whole turns a reel spins: a big drop spins the right-hand reels a turn or two, like a real counter.
function extraTurnsFor(place, goingDown, oldValue, newValue) {
  if (!goingDown) return 0;
  if (Math.abs(oldValue - newValue) < 10 ** (place + 1)) return 0;
  if (place === 0) return 2;
  return 1;
}

// How long a reel rolls: the units roll a little longer, then the tens; the far-left digits settle a little sooner.
function rollDurationFor(place, digitCount) {
  let milliseconds = COUNTER_ROLL_MS;
  if (place === 0) milliseconds += 140;
  else if (place === 1) milliseconds += 70;
  if (digitCount - 1 - place > 2) milliseconds -= 60;
  return milliseconds;
}

// I show a number on the counter, rolling (animate = true) or at once. Runs after every answer.
export function showCount(newValue, animate = true) {
  const countBox = byId("count");
  if (!counter.slots.length) countBox.textContent = "";
  if (!counter.digitWidth) measureDigitWidth(countBox);
  const oldValue = counter.value;
  const rolling = animate && !REDUCED_MOTION && oldValue !== null && oldValue !== newValue;
  const goingDown = oldValue !== null && newValue < oldValue;
  // I read the number from right to left ("1,328" -> 8, 2, 3, ",", 1), so slot 0 is always the units
  const characters = [...newValue.toLocaleString("en")].reverse();
  let digitCount = 0;
  for (const character of characters) {
    if (character !== ",") digitCount += 1;
  }
  const length = Math.max(characters.length, counter.slots.length);
  let place = 0;                                     // 0 for the units, 1 for the tens...
  for (let i = 0; i < length; i += 1) {
    const character = characters[i];
    if (character === undefined) {
      foldSlot(counter.slots[i]);                    // the number is shorter now
      continue;
    }
    let slot = counter.slots[i];
    if (!slot) slot = openSlot(countBox, i, character, rolling);
    else slot.el.classList.remove("odo-out");
    if (slot.comma) continue;
    const digit = Number(character);
    if (!rolling) {
      slot.token += 1;
      placeReel(slot, REEL_REST_POSITION + digit);
    } else {
      const turns = extraTurnsFor(place, goingDown, oldValue, newValue);
      rollReel(slot, digit, goingDown, turns, rollDurationFor(place, digitCount));
    }
    place += 1;
  }
  counter.value = newValue;
  countBox.dataset.value = String(newValue);
  setCountWords(newValue);
}

// The words beside the count ("galaxies like this"), and the same sentence for screen readers.
function setCountWords(count) {
  let words = "galaxies like this";
  if (count === 1) words = "galaxy like this";
  byId("count-text").textContent = words;
  byId("count-say").textContent = `${count.toLocaleString("en")} ${words}`;
}

// I move the counter: beside the open question while answers are missing, above the button once all are given.
function placeCount() {
  const allGiven = byId("screen-choose").classList.contains("complete");
  let newHome;
  if (allGiven) newHome = byId("count-end");
  else newHome = document.querySelectorAll(".question")[state.questionIndex]?.querySelector(".q-head");
  if (newHome && byId("count-box").parentElement !== newHome) newHome.appendChild(byId("count-box"));
  if (counter.value !== null) setCountWords(counter.value);
}


// ==================================================================================================
// # 4b · MOVING FROM ONE QUESTION TO THE NEXT
// ==================================================================================================

// I make a change of question (or of the counter's place) one smooth step: the old fades, the new rises, and the
// counter glides from its old place to its new one (a "view transition" of the browser). Without one, it just changes.
function changeSmoothly(update) {
  if (!document.startViewTransition || REDUCED_MOTION || document.body.dataset.screen !== "choose") {
    update();
    return;
  }
  const countBox = byId("count-box");
  countBox.style.viewTransitionName = "galaxy-count";
  const transition = document.startViewTransition(update);
  // ? a newer transition can cancel this one: its promises then reject, and I let them fail quietly
  transition.ready.catch(() => {});
  transition.updateCallbackDone.catch(() => {});
  transition.finished.catch(() => {}).finally(() => {
    countBox.style.viewTransitionName = "";
  });
}

// The index of the first question still without an answer, or -1 when the four are given.
function firstOpenQuestion() {
  for (let i = 0; i < QUESTION_KEYS.length; i++) {
    if (!state.choice[QUESTION_KEYS[i]]) return i;
  }
  return -1;
}

// After a choice: the next question still open, or, all four given, the line above the button.
// Runs a moment after each answer (NEXT_QUESTION_DELAY_MS).
function goToNextQuestion() {
  const next = firstOpenQuestion();
  changeSmoothly(() => {
    if (next >= 0) {
      showQuestion(next);
      return;
    }
    byId("screen-choose").classList.add("complete");
    placeCount();
    fitSkyToScreen();
    // the keyboard goes to the button that now matters
    if (byId("go-past").hidden) byId("met-other").focus({ preventScroll: true });
    else byId("go-past").focus({ preventScroll: true });
  });
}

// I dim the answers that, with the answers already given, lead to no galaxy with a film, and mark the answers that
// lead only to galaxies already met. Runs after every answer.
// * Each question looks only at the answers before it, so an answer is never blocked by a later one.
function markPlayableAnswers() {
  const playableBoxes = [];
  for (const box of gameData.boxes) {
    if (box.keeper || box.quencher) playableBoxes.push(box);
  }
  for (const question of document.querySelectorAll(".question")) {
    const key = question.dataset.key;
    const keysBefore = QUESTION_KEYS.slice(0, QUESTION_KEYS.indexOf(key));
    for (const option of question.querySelectorAll(".option")) {
      markOneAnswer(option, key, keysBefore, playableBoxes);
    }
  }
}

// One answer button: available or not, and whether it leads to a galaxy not met yet ("fresh") or only to met ones.
function markOneAnswer(option, key, keysBefore, playableBoxes) {
  let reachable = 0;
  let leadsToNewGalaxy = false;
  for (const box of playableBoxes) {
    if (box[key] !== option.dataset.value) continue;
    let fitsEarlierAnswers = true;
    for (const earlierKey of keysBefore) {
      if (state.choice[earlierKey] && box[earlierKey] !== state.choice[earlierKey]) fitsEarlierAnswers = false;
    }
    if (!fitsEarlierAnswers) continue;
    reachable += 1;
    if (!playedBoxes.has(boxKeyOf(box))) leadsToNewGalaxy = true;
  }
  const available = reachable > 0;
  const metSomeBefore = playedBoxes.size > 0;
  option.disabled = !available;
  option.classList.toggle("unavailable", !available);
  option.classList.toggle("met", available && metSomeBefore && !leadsToNewGalaxy);
  option.classList.toggle("fresh", available && metSomeBefore && leadsToNewGalaxy);
  if (!available) option.title = "No galaxy with a film has this mix of answers yet";
  else if (!leadsToNewGalaxy && playedBoxes.size) option.title = "You have already met the galaxies this answer leads to";
  else option.title = "";
}


// ==================================================================================================
// # 4b · THE ROW OF ANSWERS GIVEN SO FAR
// #   On a phone: a row of small pills and dots above the question. On a wider screen: the four
// #   questions as stops on a line beside the sky (the open question sits at its own stop).
// ==================================================================================================

// I redraw the row of answers. Runs after every answer and every change of question.
// * The stops after the open question are also drawn in a second list placed after the questions, so on a wider
// * screen the keyboard meets them in the order they are drawn (each list hides the copy it does not use).
function renderAnswerRow() {
  const list = byId("steps");
  const laterList = byId("steps-next");             // ? absent from a page cached before it existed
  list.innerHTML = "";
  if (laterList) laterList.innerHTML = "";
  for (let i = 0; i < QUESTION_KEYS.length; i++) {
    const key = QUESTION_KEYS[i];
    list.appendChild(answerRowItem(key, i));
    if (laterList && i > state.questionIndex) {
      list.lastChild.classList.add("later");
      laterList.appendChild(answerRowItem(key, i));
    }
  }
}

// One stop of the row: an answer given (a button to change it) or a question still to come.
function answerRowItem(key, index) {
  const item = document.createElement("li");
  const topic = document.createElement("span");
  item.dataset.key = key;
  item.classList.toggle("now", index === state.questionIndex);
  topic.className = "topic";
  topic.textContent = QUESTION_TOPICS[key];
  if (state.choice[key]) {
    item.classList.add("done");
    item.appendChild(changeAnswerButton(key, index, topic));
  } else {
    const toCome = document.createElement("span");
    toCome.className = "todo";
    toCome.appendChild(topic);
    item.setAttribute("aria-hidden", "true");     // a question still to come, not an answer
    item.appendChild(toCome);
  }
  return item;
}

// An answer given, as a button that opens its question again: the topic, the short answer, the answer's own words.
function changeAnswerButton(key, index, topic) {
  const button = document.createElement("button");
  const pill = document.createElement("span");
  const word = document.createElement("span");
  const answer = state.choice[key];
  const option = document.querySelector(`.question[data-key="${key}"] .option[data-value="${answer}"]`);
  pill.className = "pill";
  pill.textContent = SHORT_ANSWERS[key][answer];
  word.className = "word";
  // the answer's own words, as written on its button
  if (option) word.textContent = option.firstChild.textContent.trim();
  else word.textContent = pill.textContent;
  button.append(topic, pill, word);
  button.setAttribute("aria-label", `Change ${QUESTION_TOPICS[key].toLowerCase()}: ${SHORT_ANSWERS[key][answer]}`);
  if (index === state.questionIndex) button.setAttribute("aria-current", "step");
  button.onclick = () => changeSmoothly(() => showQuestion(index));
  return button;
}


// ==================================================================================================
// # 4b · ANSWERING
// ==================================================================================================

// I open one question (and hide the others). Runs after each answer, and when the player clicks a given answer.
export function showQuestion(index) {
  clearTimeout(nextQuestionTimer);
  state.questionIndex = index;
  byId("screen-choose").classList.remove("complete");
  const questions = document.querySelectorAll(".question");
  for (let i = 0; i < questions.length; i++) questions[i].hidden = i !== index;
  placeCount();
  renderAnswerRow();
  fitSkyToScreen();
}

// I bring everything up to date with the answers: the dimmed answers, the row, the sky, the counter, the notes.
export function updateChoice(animate = true) {
  updateChoiceAndNotes(animate);
  fitSkyToScreen();                               // notes and buttons change the height of the text
}

// I hide or show the three "met before" items together: the note, "Pick another" and "Watch it again".
function setMetBeforeHidden(hidden) {
  byId("met-again").hidden = hidden;
  byId("met-other").hidden = hidden;
  byId("met-note").hidden = hidden;
}

// The answers changed: I update the answers, the sky and the counter, then the note and buttons under the questions.
function updateChoiceAndNotes(animate = true) {
  markPlayableAnswers();
  renderAnswerRow();
  let answeredCount = 0;
  for (const key of QUESTION_KEYS) {
    if (state.choice[key]) answeredCount += 1;
  }
  if (answeredCount) sky.set({ kind: "narrow", lit: whichPointsFit() });
  else sky.set({ kind: "plain" });
  showCount(countGalaxiesThatFit(), animate);

  const note = byId("box-note");
  const watchPastButton = byId("go-past");
  note.hidden = true;
  watchPastButton.hidden = true;
  setMetBeforeHidden(true);
  if (answeredCount < QUESTION_KEYS.length) return;

  // the four answers are given
  const box = findChosenBox();
  if (!box || !(box.keeper || box.quencher)) {
    note.hidden = false;
    if (box && box.n > 0) note.textContent = "The film of this galaxy is not ready yet. Please change one answer.";
    else note.textContent = "No galaxy in our sample has this mix (small galaxies almost never have a black hole in wind mode). Please change one answer.";
    return;
  }
  if (playedBoxes.has(boxKeyOf(box)) && gameData.galaxies[String(playedBoxes.get(boxKeyOf(box)))]) {
    setMetBeforeHidden(false);                     // a galaxy already met: pick another, or watch it again
    return;
  }
  watchPastButton.hidden = false;
  if (box.n < 20) {
    note.hidden = false;
    note.textContent = rareBoxNote(box.n);
  }
}

// The note under a rare kind of galaxy (fewer than 20 in the sample).
function rareBoxNote(count) {
  if (count === 1) return `A rare kind: only ${count} galaxy of our sample looks like this, so the share shown at the end is uncertain.`;
  return `A rare kind: only ${count} galaxies of our sample look like this, so the share shown at the end is uncertain.`;
}

// The player picks an answer. Runs when an answer button is clicked.
export function answerQuestion(key, value, button = null) {
  // changing an earlier answer clears the later ones, which may no longer fit
  if (state.choice[key] !== value) {
    const laterKeys = QUESTION_KEYS.slice(QUESTION_KEYS.indexOf(key) + 1);
    for (const laterKey of laterKeys) clearAnswer(laterKey);
  }
  state.choice[key] = value;
  for (const option of document.querySelectorAll(`.question[data-key="${key}"] .option`)) {
    option.setAttribute("aria-pressed", String(option.dataset.value === value));
  }
  // the press shows at once (and only once: not again when the question comes back)
  if (button && !REDUCED_MOTION) {
    button.classList.remove("chosen");
    void button.offsetWidth;                       // ! restarts the CSS animation
    button.classList.add("chosen");
    button.addEventListener("animationend", () => button.classList.remove("chosen"), { once: true });
  }
  clearTimeout(nextQuestionTimer);
  // ! The press shows at once; the sky and the counter follow on the next frame (redrawing the sky takes a moment).
  requestAnimationFrame(() => setTimeout(() => {
    updateChoice();
    // the last answer changed: the counter rolls where it is, no next question
    if (byId("screen-choose").classList.contains("complete")) return;
    nextQuestionTimer = setTimeout(goToNextQuestion, REDUCED_MOTION ? 0 : NEXT_QUESTION_DELAY_MS);
  }, 0));
}

// I forget the answer to one question.
export function clearAnswer(key) {
  delete state.choice[key];
  for (const option of document.querySelectorAll(`.question[data-key="${key}"] .option`)) {
    option.setAttribute("aria-pressed", "false");
  }
}

// A new round starts with no answers: the whole sky, question one. Runs on Start and on Play again.
export function openChooseScreen() {
  endSuspense();
  for (const key of QUESTION_KEYS) clearAnswer(key);
  sky.setPlayer(null);                             // no point is "yours" before you pick (e.g. the opening's pulse)
  sky.setMarks([]);                                // nor the home page's marks
  showScreen("choose");
  const next = firstOpenQuestion();
  showQuestion(next >= 0 ? next : 0);
  updateChoice(false);                             // the whole sky's count, at once
}
