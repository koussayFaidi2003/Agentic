/** avatar.js — visages de Dalila selon son état et vidéo « elle parle » synchronisée avec la lecture vocale. */
const DALILA_FACES = {
  basic: '/static/avatar-basic.webp',        // visage de basicdalila.png
  thinking: '/static/avatar-thinking.webp',  // visage de dalilathinking.png
  solution: '/static/avatar-solution.webp',  // visage de « dalila giving a solution.png »
};
Object.values(DALILA_FACES).forEach(src => { new Image().src = src; });

const DalilaStage = {
  el: null, video: null,
  init() {
    const el = document.createElement('div');
    el.className = 'dalila-stage'; el.id = 'dalilaStage';
    el.innerHTML = `<video muted loop playsinline preload="auto" aria-hidden="true" src="/static/dalila_talking_gesture_transparent%20(3).webm"></video>
      <span class="stage-load" role="status">🔊 …</span><button type="button" class="stage-close" aria-label="Stop">✕</button>`;
    document.querySelector('main').appendChild(el);
    this.el = el; this.video = el.querySelector('video'); this.video.muted = true;
    el.querySelector('button').onclick = () => stopSpeech();
  },
  /** Elle apparaît dès le clic, immobile, pendant la préparation de la voix. */
  prepare(msg) {
    if (!this.el) { this.init(); void this.el.offsetWidth; }
    this.el.classList.add('show', 'loading');
    document.querySelector('main').classList.add('talking');
    if (msg) this.reveal(msg);
  },
  /** Écran étroit : fait remonter le message lu pour que Dalila ne cache ni son texte ni ses boutons. */
  reveal(msg) {
    const main = document.querySelector('main').getBoundingClientRect();
    const top = main.top + this.el.offsetTop, left = main.left + this.el.offsetLeft;
    const m = msg.getBoundingClientRect();
    if (m.right > left && m.left < left + this.el.offsetWidth && m.bottom > top) {
      document.getElementById('messages').scrollTop += m.bottom - top + 10;
    }
  },
  /** Elle bouge uniquement quand le son sort réellement. */
  talk() { this.prepare(); this.el.classList.remove('loading'); this.video.play().catch(() => {}); },
  hide() {
    if (!this.el) return;
    this.el.classList.remove('show', 'loading');
    document.querySelector('main').classList.remove('talking');
    this.video.pause(); this.video.currentTime = 0;
  },
};
