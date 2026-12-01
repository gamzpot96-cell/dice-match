(() => {
  'use strict';

  const bgm = window.DiceMatchBgm;
  const sound = window.DiceMatchSound;
  const toggle = document.getElementById('soundToggle') || document.getElementById('settingsButton');
  const menu = document.getElementById('soundMenu');
  const tools = toggle.closest('.sound-tools');

  menu.insertAdjacentHTML('beforeend', `
    <div class="bgm-controls">
      <label class="sound-check"><input type="checkbox" id="bgmEnabled"> BGM 켜기</label>
      <label for="bgmVolume">BGM 볼륨 <output id="bgmVolumeValue">25%</output></label>
      <input type="range" id="bgmVolume" min="0" max="100" step="1" value="25">
    </div>
  `);

  function bindControls(prefix, audio) {
    const enabled = document.getElementById(prefix + 'Enabled');
    const volume = document.getElementById(prefix + 'Volume');
    const output = document.getElementById(prefix + 'VolumeValue');
    function refresh() {
      const settings = audio.getSettings();
      enabled.checked = settings.enabled;
      volume.value = String(settings.volume);
      volume.disabled = !settings.enabled;
      output.textContent = `${settings.volume}%`;
    }
    enabled.addEventListener('change', () => {
      audio.activate?.();
      audio.setEnabled(enabled.checked);
      if (enabled.checked) audio.play?.('place', { gain: .5 });
      refresh();
    });
    volume.addEventListener('input', () => {
      audio.activate?.();
      audio.setVolume(Number(volume.value));
      refresh();
    });
    refresh();
    return refresh;
  }

  const refreshBgm = bindControls('bgm', bgm);
  const refreshSound = bindControls('sound', sound);

  function showMenu(open) {
    menu.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
  }

  toggle.addEventListener('click', () => {
    sound.activate();
    refreshSound();
    refreshBgm();
    showMenu(menu.hidden);
  });
  document.addEventListener('pointerdown', () => sound.activate(), { once: true });
  document.addEventListener('keydown', () => sound.activate(), { once: true });
  document.addEventListener('click', event => {
    if (!menu.hidden && !tools.contains(event.target)) showMenu(false);
  });
  tools.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || menu.hidden) return;
    showMenu(false);
    toggle.focus();
  });
  window.addEventListener('pageshow', refreshBgm);

  if (document.body.hasAttribute('data-lobby-bgm')) bgm.setTrack('lobby');
})();
