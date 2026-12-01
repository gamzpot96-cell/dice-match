(() => {
  'use strict';

  const key = 'dice-match-bgm-settings-v1';
  const tracks = { lobby: 'assets/bgm/lobby.mp3', battle: 'assets/bgm/battle.mp3' };
  const clamp = value => Math.max(0, Math.min(100, value));
  let settings = readSettings();
  let audio;
  let track = null;
  let loadedTrack = null;
  let unlocked = false;
  let suspended = false;
  let pending = null;

  function readSettings() {
    let saved;
    try { saved = JSON.parse(localStorage.getItem(key)); } catch {}
    return {
      enabled: typeof saved?.enabled === 'boolean' ? saved.enabled : true,
      volume: Number.isFinite(saved?.volume) ? clamp(saved.volume) : 25
    };
  }

  function saveSettings() {
    try { localStorage.setItem(key, JSON.stringify(settings)); } catch {}
  }

  function pause() {
    // Pausing or replacing the source cancels playback on the same media element.
    // A late promise settlement may only clear its own request.
    pending = null;
    audio?.pause();
  }

  function start() {
    if (!track || !unlocked || suspended || !settings.enabled || pending) return;
    try {
      if (!audio) {
        audio = new Audio();
        audio.loop = true;
      }
      if (loadedTrack !== track) {
        audio.src = tracks[track];
        loadedTrack = track;
      } else if (audio.error) {
        audio.load();
      }
      if (!audio.paused) return;
      audio.volume = settings.volume / 100;
      const request = Promise.resolve(audio.play());
      pending = request;
      const settled = () => { if (pending === request) pending = null; };
      request.then(settled, settled);
    } catch {
      // A later trusted interaction may try again.
    }
  }

  function setTrack(next) {
    if (track === next) return;
    pause();
    track = next;
    if (next === null && audio) {
      audio.removeAttribute('src');
      audio.load();
      loadedTrack = null;
    }
    start();
  }

  function setEnabled(enabled) {
    if (settings.enabled === enabled) return;
    settings.enabled = enabled;
    saveSettings();
    if (enabled) start();
    else pause();
  }

  function setVolume(value) {
    if (!Number.isFinite(value)) return;
    settings.volume = clamp(value);
    saveSettings();
    if (audio) audio.volume = settings.volume / 100;
  }

  function activate(event) {
    if (!event.isTrusted) return;
    unlocked = true;
    start();
  }

  document.addEventListener('click', activate);
  document.addEventListener('keydown', activate, true);
  window.addEventListener('pagehide', () => {
    suspended = true;
    pause();
  });
  window.addEventListener('pageshow', event => {
    if (!event.persisted) return;
    settings = readSettings();
    suspended = false;
    start();
  });

  window.DiceMatchBgm = {
    setTrack, setEnabled, setVolume, getSettings: () => ({ ...settings })
  };
})();
