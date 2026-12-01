const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const read = name => fs.readFileSync(path.join(__dirname, '..', name));
const source = name => read(name).toString('utf8');
const bgmKey = 'dice-match-bgm-settings-v1';
const soundKey = 'dice-match-sfx-settings-v1';

function setup({ storage = new Map(), play } = {}) {
  const document = new EventTarget();
  const window = new EventTarget();
  const instances = [];
  class FakeAudio {
    constructor(src = '') {
      this.src = src;
      this.paused = true;
      this.currentTime = 0;
      this.plays = [];
      instances.push(this);
    }
    play() {
      this.plays.push(this.src);
      this.paused = false;
      return Promise.resolve(play?.()).catch(error => {
        if (error.name === 'NotAllowedError') this.paused = true;
        throw error;
      });
    }
    pause() { this.paused = true; }
    load() { this.currentTime = 0; this.error = null; }
    removeAttribute(name) { this[name] = ''; }
    addEventListener() {}
    set src(value) { this.source = value; this.currentTime = 0; }
    get src() { return this.source; }
  }
  const context = {
    window, document, Audio: FakeAudio,
    localStorage: {
      getItem: key => storage.get(key),
      setItem: (key, value) => storage.set(key, value)
    }
  };
  vm.runInNewContext(source('js/bgm.js'), context);
  vm.runInNewContext(source('js/sound.js'), context);
  return {
    bgm: window.DiceMatchBgm, sound: context.DiceMatchSound, instances, storage, window,
    click(trusted = true) {
      const event = new Event('click');
      Object.defineProperty(event, 'isTrusted', { value: trusted });
      document.dispatchEvent(event);
    }
  };
}

const settled = () => new Promise(resolve => setImmediate(resolve));

for (const track of ['lobby', 'battle']) {
  test(track + '.mp3 contains consecutive MPEG-1 Layer III audio frames', () => {
    const file = read('assets/bgm/' + track + '.mp3');
    let offset = 0;
    if (file.toString('ascii', 0, 3) === 'ID3') {
      offset = 10 + (file[6] << 21) + (file[7] << 14) + (file[8] << 7) + file[9];
    }
    const bitrates = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320];
    const sampleRates = [44100, 48000, 32000];
    let frames = 0;
    while (offset + 4 <= file.length && file.toString('ascii', offset, offset + 3) !== 'TAG') {
      assert.equal(file[offset], 0xff, 'frame sync at byte ' + offset);
      assert.equal(file[offset + 1] & 0xfe, 0xfa, 'MPEG-1 Layer III at byte ' + offset);
      const flags = file[offset + 2];
      const bitrate = bitrates[flags >> 4];
      const sampleRate = sampleRates[(flags >> 2) & 3];
      assert.ok(bitrate && sampleRate, 'valid bitrate and sample rate');
      offset += Math.floor(144000 * bitrate / sampleRate) + ((flags >> 1) & 1);
      frames++;
    }
    assert.ok(frames > 100);
    assert.ok(offset === file.length || (file.length - offset === 128 &&
      file.toString('ascii', offset, offset + 3) === 'TAG'), 'complete MP3 frames');
  });
}

test('lobby autoplays when permitted and switches to battle on the same Audio', async () => {
  const { bgm, click, instances } = setup();
  bgm.setTrack('lobby');
  click(false);
  assert.equal(instances.length, 1);
  const [audio] = instances;
  assert.deepEqual(audio.plays, ['assets/bgm/lobby.mp3']);
  assert.equal(audio.loop, true);
  assert.equal(audio.volume, .25);
  click();
  assert.deepEqual(audio.plays, ['assets/bgm/lobby.mp3']);
  bgm.setTrack('battle');
  await settled();
  audio.currentTime = 15;
  bgm.setTrack('battle');
  click();
  assert.equal(instances.length, 1);
  assert.equal(audio.currentTime, 15);
  assert.deepEqual(audio.plays, ['assets/bgm/lobby.mp3', 'assets/bgm/battle.mp3']);
});

test('finish stops battle and a new match starts at the beginning', async () => {
  const { bgm, click, instances } = setup();
  click();
  bgm.setTrack('battle');
  await settled();
  const [audio] = instances;
  audio.currentTime = 20;
  bgm.setTrack(null);
  bgm.setTrack(null);
  click();
  assert.equal(audio.paused, true);
  assert.equal(audio.plays.length, 1);
  bgm.setTrack('battle');
  assert.equal(audio.paused, false);
  assert.equal(audio.currentTime, 0);
  assert.equal(audio.plays.length, 2);
});

test('volume and mute persist independently of original effects', () => {
  const { bgm, sound, click, instances, storage } = setup();
  bgm.setTrack('lobby');
  click();
  assert.equal(sound.getSettings().volume, 55);
  bgm.setVolume(42);
  assert.equal(instances[0].volume, .42);
  sound.setEnabled(false);
  assert.equal(instances[0].paused, false);
  sound.setEnabled(true);
  bgm.setEnabled(false);
  assert.equal(instances[0].paused, true);
  assert.equal(sound.getSettings().enabled, true);
  assert.equal(JSON.parse(storage.get(soundKey)).volume, 55);
  const restored = setup({ storage });
  restored.bgm.setTrack('lobby');
  restored.click();
  assert.equal(restored.instances.length, 0);
  assert.equal(restored.bgm.getSettings().volume, 42);
  restored.bgm.setEnabled(true);
  assert.equal(restored.instances[0].volume, .42);
  restored.bgm.setVolume(-5);
  assert.equal(restored.instances[0].volume, 0);
  restored.bgm.setVolume(120);
  assert.equal(restored.instances[0].volume, 1);
});

test('autoplay rejection waits for the next trusted gesture', async () => {
  let attempts = 0;
  const { bgm, click, instances } = setup({ play: () => {
    if (++attempts === 1) return Promise.reject(new DOMException('', 'NotAllowedError'));
  } });
  bgm.setTrack('lobby');
  assert.equal(attempts, 1);
  await settled();
  assert.equal(instances[0].paused, true);
  bgm.setTrack('lobby');
  click(false);
  assert.equal(attempts, 1);
  click();
  assert.equal(attempts, 2);
  assert.equal(instances[0].paused, false);
});

test('stale play requests cannot affect the current track or play after stop', async () => {
  const requests = [];
  const { bgm, click, instances } = setup({ play: () => new Promise((resolve, reject) => {
    requests.push({ resolve, reject });
  }) });
  bgm.setTrack('lobby');
  click();
  bgm.setTrack('battle');
  requests[0].reject(new DOMException('', 'AbortError'));
  await settled();
  click();
  assert.equal(requests.length, 2);
  bgm.setTrack(null);
  requests[1].resolve();
  await settled();
  assert.equal(instances[0].paused, true);
  assert.equal(instances[0].src, '');
});

test('pagehide pauses and back/forward restoration uses persisted preferences', async () => {
  const { bgm, click, window, instances, storage } = setup();
  bgm.setTrack('lobby');
  click();
  await settled();
  const [audio] = instances;
  audio.currentTime = 9;
  window.dispatchEvent(new Event('pagehide'));
  click();
  assert.equal(audio.paused, true);
  storage.set(bgmKey, JSON.stringify({ enabled: true, volume: 12 }));
  const show = new Event('pageshow');
  Object.defineProperty(show, 'persisted', { value: true });
  window.dispatchEvent(show);
  assert.equal(audio.paused, false);
  assert.equal(audio.volume, .12);
  assert.equal(audio.currentTime, 9);
});

test('five settings menus and game lifecycle hooks use the shared scripts', () => {
  for (const name of ['index', 'online', 'ai', 'game', 'online-game']) {
    const html = source(name + '.html');
    assert.match(html, /js\/sound\.js[\s\S]*js\/bgm\.js[\s\S]*js\/bgm-ui\.js/);
    assert.match(html, /aria-controls="soundMenu">효과음·BGM 설정/);
    assert.equal(html.includes('data-lobby-bgm'), name !== 'online-game');
  }
  const local = source('js/local-game.js');
  assert.match(local, /function newMatch\(\)[\s\S]*?bgm\?\.setTrack\('battle'\)/);
  assert.match(local, /function renderResult\(\)[\s\S]*?if \(!finished\) return;\s+bgm\?\.setTrack\(null\)/);
  const online = source('js/online-game.js');
  assert.match(online, /function acceptSnapshot\(payload\)[\s\S]*?revision=payload\.revision;state=payload\.state;\s+if \(state\.phase === 'finished'\) bgm\?\.setTrack\(null\);\s+else if .*bgm\?\.setTrack\('battle'\)/);
  assert.match(online, /data\.type==='room-closed'\)\{connectionStopped=true;bgm\?\.setTrack\(null\)/);
  assert.match(online, /response\.status===410[\s\S]*?bgm\?\.setTrack\(null\)/);
});
