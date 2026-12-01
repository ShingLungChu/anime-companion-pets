const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../demo/pet-player.js'), 'utf8');
function harness(reduced = false) {
  const images = [], draws = [], events = [], scheduled = new Map();
  const context2d = { clearRect() {}, drawImage(...args) { draws.push(args); } };
  const canvas = { width:384, height:416, getContext() { return context2d; }, dispatchEvent(event) { events.push(event); } };
  let id = 0;
  const document = { hidden:false, addEventListener() {}, removeEventListener() {} };
  const window = { matchMedia() { return {matches:reduced,addEventListener(){},removeEventListener(){}}; }, requestAnimationFrame(fn) { scheduled.set(++id, fn); return id; }, cancelAnimationFrame(n) { scheduled.delete(n); } };
  class Image { constructor() { this.naturalWidth = 1536; this.naturalHeight = 2288; images.push(this); } }
  class CustomEvent { constructor(type, options) { this.type=type;this.detail=options.detail; } }
  vm.runInNewContext(source, { window, document, Image, CustomEvent });
  const player = new window.CompanionPetPlayer(canvas);
  function step(time) { const tasks = [...scheduled.values()];scheduled.clear();tasks.forEach(fn=>fn(time)); }
  return { player, images, draws, events, window, document, step, scheduled };
}

const h = harness();
h.images[0].onload();
h.step(0);h.step(899);
assert.equal(h.player.frame,0,'sleep first pose lasts 900ms');
h.step(900);assert.equal(h.player.frame,1);
h.player.setState('waiting');h.step(1000);h.step(1919);
assert.equal(h.player.frame,4,'waiting hop stays until 920ms');
h.step(1920);assert.equal(h.player.frame,5);
h.step(2719);assert.equal(h.player.frame,5,'request pose lasts 800ms');
h.step(2720);assert.equal(h.player.frame,0,'waiting loops after 1720ms');
h.player.setState('jumping',{loop:false,autoplay:true});h.step(3000);h.step(3840);
assert.equal(h.player.frame,4);assert.equal(h.player.playing,false);
assert.equal(h.events.filter(e=>e.type==='petanimationend').length,1);
h.player.setLook(15);let draw=h.draws.at(-1);assert.equal(draw[1],7*192);assert.equal(draw[2],10*208);
assert.throws(()=>h.player.setLook(16));assert.throws(()=>h.player.setState('unknown'));
h.player.setPet('husky');const husky=h.images.at(-1);
h.player.setPet('schnauzer');const schnauzer=h.images.at(-1);
schnauzer.onload();husky.onload();assert.equal(h.player.image,schnauzer,'stale load cannot overwrite selected pet');
for(const [name,state] of Object.entries(h.window.CompanionPetPlayer.STATES)) {
  h.player.setState(name,{autoplay:true});
  for(let t=0;t<8000;t+=37) { h.step(t); assert.ok(h.player.frame<state.durations.length); }
  for(const d of h.draws.splice(0)) {assert.ok(d[1]>=0&&d[1]<=7*192);assert.ok(d[2]>=0&&d[2]<=10*208);}
}
h.player.destroy();assert.equal(h.scheduled.size,0);
const reduced=harness(true);reduced.images[0].onload();assert.equal(reduced.player.playing,false);assert.equal(reduced.scheduled.size,0);
reduced.player.play();assert.equal(reduced.scheduled.size,1);reduced.player.destroy();
console.log('PASS: frame timing, waiting pause, one-shot completion, look slots, stale image loads, all valid slots, teardown, reduced motion');
