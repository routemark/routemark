(() => {
  const scene = document.querySelector('.route-stage');
  const button = document.querySelector('.transport');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  if (!scene.animate || !window.IntersectionObserver) return;

  // Match the workflow's curves without depending on a particular cached stylesheet.
  const ease = 'cubic-bezier(0.23, 1, 0.32, 1)';
  const travel = 'cubic-bezier(0.77, 0, 0.175, 1)';
  const duration = 4800;
  const effects = [];
  let state = 'ready',
    visible = false;

  // All effects share a time origin. Only the document timeline advances them.
  function cue(selector, frames, delay, length, easing = 'linear') {
    const effect = scene
      .querySelector(selector)
      .animate(frames, { delay, duration: length, endDelay: duration - delay - length, easing });
    effect.pause();
    effects.push(effect);
    return effect;
  }
  const camera = cue(
    '.model',
    [
      { transform: 'rotateX(13deg) rotateY(-6deg)' },
      { transform: 'rotateX(5deg) rotateY(4deg) translateZ(24px)', offset: 0.52 },
      { transform: 'rotateX(13deg) rotateY(-6deg)' },
    ],
    0,
    duration,
    travel,
  );

  function activate(id, start, length) {
    cue(
      id + ' .disc',
      [
        { transform: 'translateZ(10px)', easing: ease },
        { transform: 'translateZ(36px) rotateX(-7deg)', offset: 0.32 },
        { transform: 'translateZ(36px) rotateX(-7deg)', offset: 0.64, easing: travel },
        { transform: 'translateZ(10px)' },
      ],
      start,
      length,
    );
    cue(id + ' .glow', { opacity: [0, 0.85, 0.7, 0] }, start, length);
    cue(id + ' .glint', { transform: ['translateX(-115%)', 'translateX(115%)'] }, start, length);
  }
  function carry(pathId, start, length) {
    const path = scene.querySelector(pathId);
    const distance = path.getTotalLength();
    // The packet is 5.2% of the 600-unit drawing. Sample its rail once,
    // in relative units so it stays aligned through a resize.
    const frames = Array.from({ length: 101 }, (_, i) => {
      const p = path.getPointAtLength((distance * i) / 100);
      return {
        transform: 'translate(' + (p.x / 31.2) * 100 + '%, ' + (p.y / 31.2) * 100 + '%) translateZ(4px)',
        opacity: Math.min(i / 10, 1, (100 - i) / 10),
      };
    });
    cue('.packet', frames, start, length);
  }
  activate('#plan', 0, 1050);
  carry('#out', 750, 1300);
  activate('#build', 1750, 1350);
  carry('#back', 2780, 1050);
  activate('#review', 3460, 1340);

  function setState(next) {
    state = next;
    const label =
      next === 'complete' ? 'Replay' : next === 'playing' ? 'Pause' : next === 'ready' ? 'Play' : 'Resume';
    button.textContent = button.dataset.action = label;
    button.setAttribute('aria-label', label + ' delegation animation');
  }
  function play() {
    if (motion.matches || state === 'playing') return;
    const position = state === 'complete' ? 0 : camera.currentTime || 0;
    for (const effect of effects) {
      effect.currentTime = position;
      effect.play();
    }
    setState('playing');
  }
  function pause(reason) {
    effects.forEach((effect) => effect.pause());
    setState(reason);
  }
  camera.onfinish = () => {
    if (state === 'playing') setState('complete');
  };
  button.addEventListener('click', () => (state === 'playing' ? pause('paused') : play()));
  function sync() {
    if (motion.matches) {
      effects.forEach((effect) => effect.cancel());
      setState('complete');
    } else if (!visible || document.hidden) {
      if (state === 'playing') pause('away');
    } else if (state === 'away' || state === 'ready') {
      play();
    }
  }
  // Autoplay on initial visibility. Keep the opening frame if the diagram is below the fold.
  new IntersectionObserver(
    (entries) => {
      const ratio = entries[entries.length - 1].intersectionRatio;
      if (ratio >= 0.5) visible = true;
      if (ratio < 0.15) visible = false;
      sync();
    },
    { threshold: [0, 0.15, 0.5], rootMargin: '-64px 0px 0px' },
  ).observe(scene);
  motion.addEventListener('change', sync);
  document.addEventListener('visibilitychange', sync);
  setState('ready');
  sync();
  button.hidden = false;
})();
