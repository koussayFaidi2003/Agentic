/**
 * hand_control.js — Contrôle gestuel par caméra (MediaPipe Hands) adapté à Dalila AFI.
 * Gestes :
 *   - ✊ Poing fermé : déplacer le curseur virtuel
 *   - ⏳ Rester immobile 1.5s : clic automatique (dwell click)
 *   - ✋ Main ouverte (haut / bas) : faire défiler le chat (#messages) ou la liste (#zoneList)
 *   - ☝️ 1 doigt (2s) : Ouvrir / fermer la Carte
 *   - ✌️ 2 doigts (2s) : Activer / couper le Micro
 *   - 🤟 3 doigts (2s) : Activer / couper la lecture vocale TTS
 */
const HandControl = {
    isActive: false,
    isLoaded: false,
    hands: null,
    camera: null,
    videoEl: null,
    canvasEl: null,
    ctxCanvas: null,

    cursorX: window.innerWidth / 2,
    cursorY: window.innerHeight / 2,
    targetX: window.innerWidth / 2,
    targetY: window.innerHeight / 2,
    SMOOTHING: 0.25,

    dwellStartTime: 0,
    dwellX: 0,
    dwellY: 0,
    DWELL_DURATION: 1500,
    DWELL_RADIUS: 40,
    lastClickTime: 0,
    CLICK_COOLDOWN: 1000,
    isDwelling: false,

    holdGesture: null,
    holdStartTime: 0,
    HOLD_DURATION: 1800,
    NAV_DEBOUNCE: 450,
    hasTriggeredNav: false,

    SCROLL_SPEED: 16,

    fabBtn: null,
    cursorEl: null,
    previewEl: null,
    guideEl: null,
    navHud: null,

    ACTIONS: {
        1: { name: 'Carte AFI', icon: '🗺️', run: () => { if (typeof toggleView === 'function') toggleView(); } },
        2: { name: 'Micro (Voix)', icon: '🎤', run: () => { if (typeof toggleVoice === 'function') toggleVoice(); } },
        3: { name: 'Lecture vocale TTS', icon: '🔊', run: () => { if (typeof toggleTTS === 'function') toggleTTS(); } },
    },

    init() {
        this.injectHTML();
    },

    injectHTML() {
        const fab = document.createElement('button');
        fab.className = 'hand-control-fab';
        fab.id = 'hand-control-fab';
        fab.title = 'Contrôle gestuel (caméra)';
        fab.setAttribute('aria-label', 'Contrôle gestuel par caméra');
        fab.innerHTML = '✋<span class="fab-tooltip">Contrôle gestuel</span>';
        fab.onclick = () => this.toggle();
        document.body.appendChild(fab);
        this.fabBtn = fab;

        const cursor = document.createElement('div');
        cursor.className = 'hand-cursor';
        cursor.id = 'hand-cursor';
        cursor.innerHTML = '<div class="hand-cursor-dot"></div>';
        document.body.appendChild(cursor);
        this.cursorEl = cursor;

        const preview = document.createElement('div');
        preview.className = 'hand-webcam-preview';
        preview.id = 'hand-webcam-preview';
        preview.innerHTML = `
            <div class="hand-webcam-header">
                <div class="hand-webcam-header-left">
                    <span class="rec-dot"></span>
                    <span>GESTES AFI</span>
                </div>
                <div class="hand-webcam-actions">
                    <button class="hand-webcam-btn" onclick="HandControl.toggleMinimize()" title="Minimiser">−</button>
                    <button class="hand-webcam-btn" onclick="HandControl.showGuide()" title="Aide">?</button>
                    <button class="hand-webcam-btn" onclick="HandControl.stop()" title="Fermer">✕</button>
                </div>
            </div>
            <div class="hand-webcam-body">
                <video id="hand-video" autoplay muted playsinline></video>
                <canvas id="hand-canvas"></canvas>
                <div class="hand-webcam-zones">
                    <div class="hand-zone-up" id="hand-zone-up"><span class="hand-zone-label">⬆️ HAUT</span></div>
                    <div class="hand-zone-down" id="hand-zone-down"><span class="hand-zone-label">⬇️ BAS</span></div>
                </div>
            </div>
            <div class="hand-webcam-footer">
                <div class="hand-gesture-label">
                    <span class="gesture-icon" id="gesture-icon">✋</span>
                    <span>Geste : <span class="gesture-name" id="gesture-name">En attente</span></span>
                </div>
            </div>
        `;
        document.body.appendChild(preview);
        this.previewEl = preview;

        const arrowUp = document.createElement('div');
        arrowUp.className = 'hand-scroll-arrow up';
        arrowUp.id = 'hand-scroll-up';
        arrowUp.innerHTML = '⬆️ <span>Scroll</span>';
        document.body.appendChild(arrowUp);

        const arrowDown = document.createElement('div');
        arrowDown.className = 'hand-scroll-arrow down';
        arrowDown.id = 'hand-scroll-down';
        arrowDown.innerHTML = '⬇️ <span>Scroll</span>';
        document.body.appendChild(arrowDown);

        const hud = document.createElement('div');
        hud.className = 'hand-nav-hud';
        hud.id = 'hand-nav-hud';
        hud.innerHTML = `
            <div class="hand-nav-hud-icon" id="nav-hud-icon">☝️</div>
            <div class="hand-nav-hud-title" id="nav-hud-title">Action</div>
            <div class="hand-nav-hud-page" id="nav-hud-page">Geste 1</div>
            <div class="hand-nav-progress"><div class="hand-nav-progress-bar" id="nav-progress-bar"></div></div>
            <div class="hand-nav-hint">Maintenez le geste…</div>
        `;
        document.body.appendChild(hud);
        this.navHud = hud;

        const guide = document.createElement('div');
        guide.className = 'gesture-guide';
        guide.id = 'gesture-guide';
        guide.innerHTML = `
            <div class="gesture-guide-title">✋ Contrôle Gestuel Dalila</div>
            <p class="gesture-guide-subtitle">Naviguez sans souris grâce à votre caméra</p>
            <div class="gesture-guide-list">
                <div class="gesture-guide-item"><div class="gesture-guide-emoji">✊</div><div class="gesture-guide-info"><h4>Poing fermé = Curseur</h4><p>Déplacez le curseur à l'écran</p></div></div>
                <div class="gesture-guide-item"><div class="gesture-guide-emoji">⏳</div><div class="gesture-guide-info"><h4>Immobile 1,5s = Clic</h4><p>Clique sur zones, lots ou boutons</p></div></div>
                <div class="gesture-guide-item"><div class="gesture-guide-emoji">✋</div><div class="gesture-guide-info"><h4>Main ouverte = Scroll</h4><p>Doigts en haut → monte, en bas → descend</p></div></div>
                <div class="gesture-guide-item"><div class="gesture-guide-emoji">☝️</div><div class="gesture-guide-info"><h4>1 doigt (2s) = Carte</h4><p>Ouvre ou ferme la carte des zones</p></div></div>
                <div class="gesture-guide-item"><div class="gesture-guide-emoji">✌️</div><div class="gesture-guide-info"><h4>2 doigts (2s) = Micro</h4><p>Lance ou coupe la dictée vocale</p></div></div>
                <div class="gesture-guide-item"><div class="gesture-guide-emoji">🤟</div><div class="gesture-guide-info"><h4>3 doigts (2s) = TTS</h4><p>Active ou coupe la lecture vocale</p></div></div>
            </div>
            <button class="gesture-guide-close" onclick="HandControl.hideGuide()">✓ C'est parti !</button>
        `;
        document.body.appendChild(guide);
        this.guideEl = guide;
    },

    async toggle() {
        if (this.isActive) this.stop(); else await this.start();
    },

    async start() {
        this.fabBtn.classList.add('active');
        this.fabBtn.innerHTML = '⏳<span class="fab-tooltip">Chargement…</span>';
        try {
            if (!this.isLoaded) await this.loadMediaPipe();
            await this.startCamera();
            this.isActive = true;
            this.previewEl.classList.add('visible');
            this.fabBtn.innerHTML = '✋<span class="fab-tooltip">Désactiver</span>';
            try {
                if (!localStorage.getItem('dalilaHandGuideShown')) {
                    this.showGuide();
                    localStorage.setItem('dalilaHandGuideShown', 'true');
                }
            } catch (e) {}
            this._animLoop = this._animLoop.bind(this);
            requestAnimationFrame(this._animLoop);
        } catch (err) {
            console.error('Hand control error:', err);
            this.fabBtn.classList.remove('active');
            this.fabBtn.innerHTML = '✋<span class="fab-tooltip">Contrôle gestuel</span>';
            alert('Erreur caméra / MediaPipe : ' + err.message);
        }
    },

    stop() {
        this.isActive = false;
        this.fabBtn.classList.remove('active');
        this.fabBtn.innerHTML = '✋<span class="fab-tooltip">Contrôle gestuel</span>';
        this.previewEl.classList.remove('visible');
        this.cursorEl.classList.remove('visible');
        this.navHud.classList.remove('visible');
        this.clearScrollZones();
        this.updateDwellRing(0);
        if (this.camera) { this.camera.stop(); this.camera = null; }
        if (this.videoEl && this.videoEl.srcObject) {
            this.videoEl.srcObject.getTracks().forEach(t => t.stop());
            this.videoEl.srcObject = null;
        }
    },

    async loadMediaPipe() {
        const libraries = [
            'camera_utils/camera_utils.js',
            'drawing_utils/drawing_utils.js',
            'hands/hands.js',
        ];
        let workingBase = 'https://cdn.jsdelivr.net/npm/@mediapipe/';
        await this.loadScriptWithFallback(`@mediapipe/${libraries[0]}`, (base) => { workingBase = base; });
        for (let i = 1; i < libraries.length; i++) {
            await new Promise((res, rej) => {
                const s = document.createElement('script');
                s.src = `${workingBase}${libraries[i]}`;
                s.crossOrigin = 'anonymous';
                s.onload = res;
                s.onerror = rej;
                document.head.appendChild(s);
            });
        }
        this.hands = new Hands({ locateFile: (file) => `${workingBase}hands/${file}` });
        this.hands.setOptions({ maxNumHands: 1, modelComplexity: 1, minDetectionConfidence: 0.7, minTrackingConfidence: 0.5 });
        this.hands.onResults((r) => this.onResults(r));
        this.isLoaded = true;
    },

    async loadScriptWithFallback(libPath, onFound) {
        const cdns = ['https://cdn.jsdelivr.net/npm/', 'https://unpkg.com/'];
        for (let i = 0; i < cdns.length; i++) {
            const base = cdns[i];
            const fullUrl = `${base}${libPath}`;
            try {
                await new Promise((resolve, reject) => {
                    if (document.querySelector(`script[src="${fullUrl}"]`)) { resolve(); return; }
                    const s = document.createElement('script');
                    s.src = fullUrl;
                    s.crossOrigin = 'anonymous';
                    s.onload = resolve;
                    s.onerror = () => reject(new Error(`Failed: ${fullUrl}`));
                    document.head.appendChild(s);
                });
                if (onFound) onFound(base + '@mediapipe/');
                return;
            } catch (err) {
                if (i === cdns.length - 1) throw err;
            }
        }
    },

    async startCamera() {
        this.videoEl = document.getElementById('hand-video');
        this.canvasEl = document.getElementById('hand-canvas');
        this.ctxCanvas = this.canvasEl.getContext('2d');
        this.camera = new Camera(this.videoEl, {
            onFrame: async () => {
                if (this.isActive && this.hands) await this.hands.send({ image: this.videoEl });
            },
            width: 320, height: 240,
        });
        await this.camera.start();
    },

    onResults(results) {
        if (!this.canvasEl || !this.ctxCanvas) return;
        const w = this.canvasEl.width = this.videoEl.videoWidth || 320;
        const h = this.canvasEl.height = this.videoEl.videoHeight || 240;
        this.ctxCanvas.clearRect(0, 0, w, h);

        if (results.multiHandLandmarks && results.multiHandLandmarks.length > 0) {
            const lm = results.multiHandLandmarks[0];
            this.drawHand(lm, w, h);
            const dir = this.getHandDirection(lm);
            const fingers = this.countFingers(lm, dir);
            if (this.isHandOpen(lm)) {
                this.handleScroll(dir);
            } else if (fingers >= 1 && fingers <= 3) {
                this.handleActionGesture(fingers);
            } else {
                this.handleCursor(lm);
            }
        } else {
            this.handleNoHand();
        }
    },

    getHandDirection(lm) { return lm[12].y < lm[0].y ? 'up' : 'down'; },

    isHandOpen(lm) {
        const dir = this.getHandDirection(lm);
        let c = 0;
        if (dir === 'up') {
            if (lm[8].y < lm[6].y) c++; if (lm[12].y < lm[10].y) c++;
            if (lm[16].y < lm[14].y) c++; if (lm[20].y < lm[18].y) c++;
        } else {
            if (lm[8].y > lm[6].y) c++; if (lm[12].y > lm[10].y) c++;
            if (lm[16].y > lm[14].y) c++; if (lm[20].y > lm[18].y) c++;
        }
        return c >= 4;
    },

    countFingers(lm, dir) {
        let c = 0;
        if (dir === 'up') {
            if (lm[8].y < lm[6].y) c++; if (lm[12].y < lm[10].y) c++;
            if (lm[16].y < lm[14].y) c++; if (lm[20].y < lm[18].y) c++;
        } else {
            if (lm[8].y > lm[6].y) c++; if (lm[12].y > lm[10].y) c++;
            if (lm[16].y > lm[14].y) c++; if (lm[20].y > lm[18].y) c++;
        }
        return c;
    },

    handleScroll(dir) {
        const zoneUp = document.getElementById('hand-zone-up');
        const zoneDown = document.getElementById('hand-zone-down');
        const arrowUp = document.getElementById('hand-scroll-up');
        const arrowDown = document.getElementById('hand-scroll-down');
        const delta = dir === 'up' ? -this.SCROLL_SPEED : this.SCROLL_SPEED;

        // Dalila défile principalement #messages (ou #zoneList si la main est dessus)
        const msgs = document.getElementById('messages');
        const zlist = document.getElementById('zoneList');
        const target = (zlist && this.cursorX < 280) ? zlist : msgs;
        if (target) target.scrollTop += delta;
        window.scrollBy({ top: delta, behavior: 'auto' });

        if (dir === 'up') {
            zoneUp?.classList.add('active'); zoneDown?.classList.remove('active');
            arrowUp?.classList.add('visible'); arrowDown?.classList.remove('visible');
            this.updateDisplay('👆', 'Scroll ↑');
        } else {
            zoneDown?.classList.add('active'); zoneUp?.classList.remove('active');
            arrowDown?.classList.add('visible'); arrowUp?.classList.remove('visible');
            this.updateDisplay('👇', 'Scroll ↓');
        }
        this.cursorEl.classList.remove('visible');
        this.holdGesture = null;
        this.navHud.classList.remove('visible');
        this.updateDwellRing(0);
    },

    handleActionGesture(count) {
        this.clearScrollZones();
        this.cursorEl.classList.remove('visible');
        this.updateDwellRing(0);
        const now = Date.now();
        const emojis = { 1: '☝️', 2: '✌️', 3: '🤟' };

        if (this.holdGesture === count) {
            const elapsed = now - this.holdStartTime;
            if (elapsed < this.NAV_DEBOUNCE) {
                this.updateDisplay(emojis[count] || '✋', 'Détection…');
                return;
            }
            const progress = Math.min((elapsed - this.NAV_DEBOUNCE) / this.HOLD_DURATION, 1);
            this.showNavHUD(count, progress);
            if (progress >= 1 && !this.hasTriggeredNav) {
                this.hasTriggeredNav = true;
                this.navHud.classList.remove('visible');
                const act = this.ACTIONS[count];
                if (act && act.run) act.run();
                this.updateDisplay('✅', act ? act.name : 'OK');
            }
        } else {
            this.holdGesture = count;
            this.holdStartTime = now;
            this.hasTriggeredNav = false;
        }
        const act = this.ACTIONS[count];
        this.updateDisplay(emojis[count] || '✋', act ? act.name : 'Action');
    },

    handleCursor(lm) {
        const screenX = (1 - lm[0].x) * window.innerWidth;
        const screenY = lm[0].y * window.innerHeight;
        this.targetX = Math.max(0, Math.min(window.innerWidth, screenX));
        this.targetY = Math.max(0, Math.min(window.innerHeight, screenY));
        this.cursorEl.classList.add('visible');
        this.cursorEl.classList.remove('clicking');
        this.holdGesture = null;
        this.navHud.classList.remove('visible');
        this.clearScrollZones();

        const now = Date.now();
        const dx = this.cursorX - this.dwellX;
        const dy = this.cursorY - this.dwellY;
        const dist = Math.sqrt(dx * dx + dy * dy);

        if (dist > this.DWELL_RADIUS) {
            this.dwellX = this.cursorX;
            this.dwellY = this.cursorY;
            this.dwellStartTime = now;
            this.isDwelling = false;
            this.updateDwellRing(0);
            this.updateDisplay('✊', 'Curseur');
        } else {
            const elapsed = now - this.dwellStartTime;
            const progress = Math.min(elapsed / this.DWELL_DURATION, 1);
            this.isDwelling = true;
            this.updateDwellRing(progress);
            if (progress < 1) {
                this.updateDisplay('⏳', 'Clic dans ' + Math.ceil((this.DWELL_DURATION - elapsed) / 1000) + 's');
            }
            if (progress >= 1 && (now - this.lastClickTime > this.CLICK_COOLDOWN)) {
                this.lastClickTime = now;
                this.dwellStartTime = now + 9999;
                this.isDwelling = false;
                this.cursorEl.classList.add('clicking');
                this.triggerClick(this.cursorX, this.cursorY);
                this.updateDwellRing(0);
                this.updateDisplay('✅', 'Cliqué !');
                setTimeout(() => {
                    this.cursorEl.classList.remove('clicking');
                    this.dwellStartTime = Date.now();
                    this.dwellX = this.cursorX;
                    this.dwellY = this.cursorY;
                }, 500);
            }
        }
    },

    updateDwellRing(progress) {
        let ring = document.getElementById('hand-dwell-ring');
        if (!ring) {
            ring = document.createElement('canvas');
            ring.id = 'hand-dwell-ring';
            ring.width = 50;
            ring.height = 50;
            ring.style.cssText = 'position:fixed;z-index:99999;pointer-events:none;transform:translate(-50%,-50%);';
            document.body.appendChild(ring);
        }
        ring.style.left = this.cursorX + 'px';
        ring.style.top = this.cursorY + 'px';
        const ctx = ring.getContext('2d');
        ctx.clearRect(0, 0, 50, 50);
        if (progress > 0 && progress < 1) {
            ring.style.opacity = '1';
            const cx = 25, cy = 25, r = 20;
            ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2);
            ctx.strokeStyle = 'rgba(255,255,255,0.25)'; ctx.lineWidth = 3; ctx.stroke();
            ctx.beginPath(); ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * progress);
            ctx.strokeStyle = '#22c55e'; ctx.lineWidth = 3; ctx.lineCap = 'round'; ctx.stroke();
        } else {
            ring.style.opacity = '0';
        }
    },

    handleNoHand() {
        this.cursorEl.classList.remove('visible');
        this.holdGesture = null;
        this.navHud.classList.remove('visible');
        this.clearScrollZones();
        this.updateDwellRing(0);
        this.updateDisplay('👋', 'Aucune main');
    },

    showNavHUD(count, progress) {
        const act = this.ACTIONS[count];
        if (!act) return;
        const emojis = { 1: '☝️', 2: '✌️', 3: '🤟' };
        document.getElementById('nav-hud-icon').textContent = emojis[count];
        document.getElementById('nav-hud-title').textContent = `${act.icon} ${act.name}`;
        document.getElementById('nav-hud-page').textContent = `Geste ${count}`;
        document.getElementById('nav-progress-bar').style.width = `${progress * 100}%`;
        this.navHud.classList.add('visible');
    },

    triggerClick(x, y) {
        const ripple = document.createElement('div');
        ripple.className = 'hand-click-ripple';
        ripple.style.left = x + 'px';
        ripple.style.top = y + 'px';
        document.body.appendChild(ripple);
        setTimeout(() => ripple.remove(), 600);

        this.cursorEl.style.display = 'none';
        const el = document.elementFromPoint(x, y);
        this.cursorEl.style.display = '';
        if (el) {
            if (el.closest('.hand-control-fab') || el.closest('.hand-webcam-preview') ||
                el.closest('.gesture-guide') || el.closest('.hand-nav-hud')) return;
            el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, clientX: x, clientY: y, view: window }));
            if (typeof el.focus === 'function') el.focus();
            el.style.transition = 'outline 0.15s ease';
            el.style.outline = '2px solid rgba(34,197,94,0.7)';
            el.style.outlineOffset = '2px';
            setTimeout(() => { el.style.outline = ''; el.style.outlineOffset = ''; }, 300);
        }
    },

    clearScrollZones() {
        document.getElementById('hand-zone-up')?.classList.remove('active');
        document.getElementById('hand-zone-down')?.classList.remove('active');
        document.getElementById('hand-scroll-up')?.classList.remove('visible');
        document.getElementById('hand-scroll-down')?.classList.remove('visible');
    },

    drawHand(lm, w, h) {
        const ctx = this.ctxCanvas;
        const connections = [
            [0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],
            [0,9],[9,10],[10,11],[11,12],[0,13],[13,14],[14,15],[15,16],
            [0,17],[17,18],[18,19],[19,20],[5,9],[9,13],[13,17],
        ];
        ctx.strokeStyle = 'rgba(34,197,94,0.6)';
        ctx.lineWidth = 2;
        for (const [a, b] of connections) {
            ctx.beginPath(); ctx.moveTo(lm[a].x * w, lm[a].y * h); ctx.lineTo(lm[b].x * w, lm[b].y * h); ctx.stroke();
        }
        const tips = [4, 8, 12, 16, 20];
        for (let i = 0; i < lm.length; i++) {
            ctx.beginPath(); ctx.arc(lm[i].x * w, lm[i].y * h, tips.includes(i) ? 4 : 2, 0, Math.PI * 2);
            ctx.fillStyle = tips.includes(i) ? '#22c55e' : 'rgba(34,197,94,0.7)'; ctx.fill();
        }
    },

    _animLoop() {
        if (!this.isActive) return;
        this.cursorX += (this.targetX - this.cursorX) * this.SMOOTHING;
        this.cursorY += (this.targetY - this.cursorY) * this.SMOOTHING;
        this.cursorEl.style.left = this.cursorX + 'px';
        this.cursorEl.style.top = this.cursorY + 'px';
        requestAnimationFrame(this._animLoop);
    },

    updateDisplay(emoji, label) {
        const iconEl = document.getElementById('gesture-icon');
        const nameEl = document.getElementById('gesture-name');
        if (iconEl) iconEl.textContent = emoji;
        if (nameEl) nameEl.textContent = label;
    },

    toggleMinimize() { this.previewEl.classList.toggle('minimized'); },
    showGuide() { this.guideEl.classList.add('visible'); },
    hideGuide() { this.guideEl.classList.remove('visible'); },
};

document.addEventListener('DOMContentLoaded', () => { HandControl.init(); });
