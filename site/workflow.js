(function () {
  'use strict';
  var workflow = document.querySelector('.workflow');
  if (!workflow) return;
  var diagram = workflow.querySelector('.workflow-diagram');
  var nodes = Array.from(workflow.querySelectorAll('[data-node]'));
  var activities = Array.from(workflow.querySelectorAll('[data-activity]'));
  var steps = Array.from(workflow.querySelectorAll('[data-step]'));
  var play = workflow.querySelector('.workflow-play');
  var replay = workflow.querySelector('.workflow-replay');
  var feedback = workflow.querySelector('.workflow-feedback');
  var signal = workflow.querySelector('.workflow-signal');
  var base = workflow.querySelector('.workflow-route-base');
  var travelled = workflow.querySelector('.workflow-route-travelled');
  var returnRoute = workflow.querySelector('.workflow-return-route');
  var reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  var routes = [], highlights = [], phases = [];
  var includeFeedback = false, playing = false, started = false, resumeWhenVisible = false;
  var elapsed = 0, lastTime = 0, frame = null, currentPhase = -1;

  function makePhases() {
    phases = [
      { stage: 0, duration: 1800 },
      { stage: 0, route: 0, duration: 1200 },
      { stage: 1, activity: 'implement', duration: 2300 },
      { stage: 1, activity: 'tests', duration: 2100 },
      { stage: 1, activity: 'checks', duration: 1800 },
      { stage: 1, route: 1, duration: 1200 },
      { stage: 2, duration: 2400 }
    ];
    if (includeFeedback) phases.push(
      { stage: 2, route: 3, duration: 1800 },
      { stage: 1, activity: 'revise', duration: 2400 },
      { stage: 1, activity: 'checks', duration: 1800 },
      { stage: 1, route: 1, duration: 1200 },
      { stage: 2, duration: 2200 }
    );
    phases.push({ stage: 2, route: 2, duration: 1200 }, { stage: 3, duration: 2200 });
  }

  function path(points) { return points.map(function (p, i) { return (i ? 'L' : 'M') + p.join(','); }).join(' '); }
  function createPath(group, d) {
    var el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    el.setAttribute('d', d); group.appendChild(el); return el;
  }
  function measureRoutes() {
    var bounds = diagram.getBoundingClientRect();
    var boxes = nodes.map(function (node) {
      var b = node.getBoundingClientRect();
      return { x: b.left - bounds.left, y: b.top - bounds.top, w: b.width, h: b.height };
    });
    var stacked = boxes[1].y > boxes[0].y + 5;
    base.replaceChildren(); travelled.replaceChildren(); routes = []; highlights = [];
    for (var i = 0; i < 3; i++) {
      var a = boxes[i], b = boxes[i + 1];
      var points = stacked
        ? [[a.x + a.w / 2, a.y + a.h], [b.x + b.w / 2, b.y]]
        : [[a.x + a.w / 2, a.y], [a.x + a.w / 2, 25], [b.x + b.w / 2, 25], [b.x + b.w / 2, b.y]];
      routes.push(createPath(base, path(points)));
      highlights.push(createPath(travelled, path(points)));
    }
    var review = boxes[2], delegate = boxes[1];
    var returnPoints = stacked
      ? [[review.x + review.w, review.y + review.h / 2], [bounds.width - 7, review.y + review.h / 2], [bounds.width - 7, delegate.y + delegate.h / 2], [delegate.x + delegate.w, delegate.y + delegate.h / 2]]
      : [[review.x + review.w / 2, review.y + review.h], [review.x + review.w / 2, bounds.height - 36], [delegate.x + delegate.w / 2, bounds.height - 36], [delegate.x + delegate.w / 2, delegate.y + delegate.h]];
    returnRoute.setAttribute('d', path(returnPoints)); routes.push(returnRoute);
    render();
  }

  function controlState() {
    workflow.classList.toggle('is-paused', !playing);
    play.textContent = playing ? 'Pause' : 'Play';
    play.setAttribute('aria-label', playing ? 'Pause workflow animation' : 'Play workflow animation');
    feedback.setAttribute('aria-pressed', String(includeFeedback));
  }
  function render() {
    var time = elapsed, index = 0;
    while (index < phases.length - 1 && time >= phases[index].duration) { time -= phases[index].duration; index++; }
    var phase = phases[index];
    if (index !== currentPhase) {
      currentPhase = index;
      workflow.dataset.stage = String(phase.stage);
      workflow.dataset.activity = phase.activity || '';
      workflow.classList.toggle('is-returning', phase.route === 3 || phase.activity === 'revise');
      nodes.forEach(function (node, i) { node.classList.toggle('is-active', i === phase.stage && phase.route === undefined); });
      activities.forEach(function (tile) { tile.classList.toggle('is-active', tile.dataset.activity === phase.activity); });
      steps.forEach(function (button, i) {
        button.closest('li').classList.toggle('on', i === phase.stage);
        if (i === phase.stage) button.setAttribute('aria-current', 'step');
        else button.removeAttribute('aria-current');
      });
    }
    highlights.forEach(function (line, route) {
      line.style.opacity = phases.slice(0, index).some(function (p) { return p.route === route; }) ? '1' : '0';
    });
    var route = routes[phase.route];
    signal.style.opacity = route && !reduced.matches ? '1' : '0';
    if (!route || reduced.matches) signal.style.transform = 'none';
    if (route && !reduced.matches) {
      var length = route.getTotalLength();
      var distance = length * Math.min(1, time / phase.duration);
      var point = route.getPointAtLength(distance);
      var before = route.getPointAtLength(Math.max(0, distance - 1));
      var after = route.getPointAtLength(Math.min(length, distance + 1));
      var angle = Math.atan2(after.y - before.y, after.x - before.x) * 180 / Math.PI;
      signal.style.transform = 'translate(' + point.x + 'px,' + point.y + 'px) rotate(' + angle + 'deg)';
    }
  }
  function totalDuration() { return phases.reduce(function (sum, phase) { return sum + phase.duration; }, 0); }
  function tick(now) {
    if (!playing) return;
    elapsed = Math.min(totalDuration(), elapsed + now - lastTime); lastTime = now;
    render();
    if (elapsed >= totalDuration()) { playing = false; controlState(); return; }
    frame = requestAnimationFrame(tick);
  }
  function pause() { playing = false; cancelAnimationFrame(frame); controlState(); }
  function start(restart) {
    if (reduced.matches) return;
    started = true; resumeWhenVisible = false;
    if (restart) { elapsed = 0; currentPhase = -1; }
    cancelAnimationFrame(frame); playing = true; lastTime = performance.now();
    controlState(); render(); frame = requestAnimationFrame(tick);
  }
  function selectStage(stage) {
    pause(); started = true; resumeWhenVisible = false;
    elapsed = 0;
    for (var i = 0; i < phases.length; i++) {
      if (phases[i].stage === stage && phases[i].route === undefined) break;
      elapsed += phases[i].duration;
    }
    currentPhase = -1; render();
  }
  play.addEventListener('click', function () {
    resumeWhenVisible = false;
    if (playing) pause(); else start(elapsed >= totalDuration());
  });
  replay.addEventListener('click', function () { start(true); });
  feedback.addEventListener('click', function () {
    includeFeedback = !includeFeedback; makePhases(); controlState();
    if (reduced.matches) {
      selectStage(1);
      if (includeFeedback) {
        elapsed = phases.slice(0, phases.findIndex(function (p) { return p.activity === 'revise'; })).reduce(function (sum, p) { return sum + p.duration; }, 0);
        currentPhase = -1; render();
      }
    } else start(true);
  });
  steps.forEach(function (button, index) {
    button.disabled = false; button.addEventListener('click', function () { selectStage(index); });
  });
  function syncVisibility() {
    var box = diagram.getBoundingClientRect();
    var visible = !document.hidden && box.top < window.innerHeight * 0.85 && box.bottom > 0;
    if (!visible) { if (playing) { pause(); resumeWhenVisible = true; } return; }
    if (resumeWhenVisible) start(false);
    else if (!started && !reduced.matches) start(true);
  }
  reduced.addEventListener('change', function () {
    if (reduced.matches) { selectStage(3); signal.style.opacity = '0'; }
  });
  document.addEventListener('visibilitychange', syncVisibility);
  window.addEventListener('scroll', syncVisibility, { passive: true });
  new ResizeObserver(measureRoutes).observe(diagram);
  makePhases(); measureRoutes(); controlState();
  workflow.querySelector('.workflow-controls').hidden = false;
  if (reduced.matches) selectStage(3); else syncVisibility();
})();
