const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const source = fs.readFileSync('static/js/auction-live.js', 'utf8');
const handler = source.slice(source.indexOf('  function presentResultCue('), source.indexOf('  function artworkReady('));
function fixture(reduced = false) {
  let clock = 0;
  const timers = [], events = [];
  const result = {cue_id: 'vanish', outcome: 'vanished', round_id: 1, post_sale_at: 100, settled_at: -2900,
    item: {slug: 'unobtainium'}, winner_id: 'npc:1'};
  const context = vm.createContext({
    state: {generation: 1, phase: 'celebration', round: {id: 1, item: result.item}, deadline: 10600},
    now: () => clock, connected: true, stopped: false, cueRun: 0, seenCues: new Set(), restoringResultCue: '',
    reduced: {matches: reduced}, document: {hidden: false}, vanishedLine: 'Keep your ears.',
    $: () => ({classList: {add: (...names) => events.push({time: clock, classes: names})}}),
    window: {auctionAudience: {stopCelebration() {}, confuseWinner() {}}, auctionGruk: {
      play(pose, side, complete) { events.push({time: clock, pose}); complete?.(); return true; },
    }},
    clearSpeech() {}, emitCue() {}, playSound() {}, surpriseCrowd() {}, soldLines: () => [],
    speak: () => events.push({time: clock, speech: true}),
    schedule: (ms, fn) => timers.push({at: clock + ms, fn}),
  });
  vm.runInContext(handler, context);
  const advance = until => {
    while (timers.some(t => t.at <= until)) {
      timers.sort((a, b) => a.at - b.at); const next = timers.shift(); clock = next.at; next.fn();
    }
    clock = until;
  };
  return {context, result, events, advance, present: () => context.presentResultCue(result)};
}
test('Gruk holds shocked for 1.5 seconds after disappearance before speaking', () => {
  const f = fixture(); f.present(); f.advance(700);
  assert(f.events.some(e => e.time === 700 && e.pose === 'shocked'));
  f.advance(2199); assert(!f.events.some(e => e.speech));
  assert.equal(f.events.filter(e => e.pose).at(-1).pose, 'shocked');
  f.advance(2200); assert(f.events.some(e => e.time === 2200 && e.speech));
  assert.equal(f.events.filter(e => e.pose).at(-1).pose, 'waiting');
});
test('reset during the shocked pause cancels the old line', () => {
  const f = fixture(); f.present(); f.advance(700); f.context.cueRun++;
  f.advance(2200); assert(!f.events.some(e => e.speech));
});
test('reduced motion respects the same speech start without replaying the effect', () => {
  const f = fixture(true); f.advance(700); f.present();
  assert(!f.events.some(e => e.speech));
  f.advance(2200); f.present(); assert(f.events.some(e => e.speech));
});
