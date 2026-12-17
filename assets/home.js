/* Adapted from Rongsheng Wang's academic-glass and stylesheet.
   https://github.com/w-r-s/w-r-s.github.io */
(() => {
    const root = document.documentElement;
    const theme = document.querySelector('#themeToggle');
    const name = document.querySelector('.copy-name');
    const topLink = document.querySelector('.to-top');
    const links = [...document.querySelectorAll('.nav-link')];
    const indicator = document.querySelector('.glass-nav-indicator');
    const progress = document.querySelector('.progress');
    const filters = document.querySelectorAll('[data-filter]');
    const papers = document.querySelectorAll('.pub-item');
    const preview = document.querySelector('#preview');
    root.classList.toggle('has-player', Boolean(window.SiteMusicNavigation));
    const labels = {
        en: ['Dark mode', 'Copy name', 'Copied', 'Copy unavailable', 'Back to top', 'Choose a companion'],
        'zh-CN': ['深色模式', '复制姓名', '已复制', '无法复制', '回到顶部', '选择桌宠'],
        'zh-TW': ['深色模式', '複製姓名', '已複製', '無法複製', '回到頂部', '選擇桌寵']
    };

    function updateLabels() {
        const text = labels[root.lang];
        for (const [control, label] of [[theme, text[0]], [name, text[1]], [topLink, text[4]], [document.querySelector('#summonBtn'), text[5]]]) {
            control.title = label;
            control.setAttribute('aria-label', label);
        }
    }
    updateLabels();
    document.addEventListener('home-language', updateLabels);

    function updateTheme() {
        const dark = root.dataset.theme === 'dark';
        if (window.SiteMusicNavigation) {
            window.parent.document.body.dataset.homeTheme = dark ? 'dark' : 'light';
        }
        theme.setAttribute('aria-pressed', String(dark));
    }
    updateTheme();
    let themeTimer;
    theme.addEventListener('click', () => {
        root.classList.add('theme-shift');
        clearTimeout(themeTimer);
        themeTimer = setTimeout(() => root.classList.remove('theme-shift'), 700);
        root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
        try { localStorage.setItem('runde:theme', root.dataset.theme); } catch {}
        updateTheme();
    });

    let clearMessage;
    name.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(document.querySelector('#heroName').textContent.trim());
            name.dataset.message = labels[root.lang][2];
        } catch {
            name.dataset.message = labels[root.lang][3];
        }
        clearTimeout(clearMessage);
        clearMessage = setTimeout(() => delete name.dataset.message, 1500);
    });

    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const key = document.querySelector('.paper-key');
    if (key && !reduced.matches && 'IntersectionObserver' in window) {
      const observer = new IntersectionObserver(entries => {
        if (!entries[0].isIntersecting) return;
        observer.disconnect();
        key.classList.add('show-symbols');
        setTimeout(() => key.classList.remove('show-symbols'), 950);
      }, { threshold: .75 });
      observer.observe(key);
    }
    function select(link) {
      if (!link.hasAttribute('aria-current')) links.forEach(item => item === link ? item.setAttribute('aria-current','location') : item.removeAttribute('aria-current'));
      indicator.style.width = link.offsetWidth + 'px';
      indicator.style.transform = `translateX(${link.offsetLeft}px)`;
    }
    let queued = false;
    function update() {
      queued = false;
      let active = links[0];
      links.forEach(link => {
        const target = document.querySelector(link.hash);
        if (target && target.getBoundingClientRect().top <= 180) active = link;
      });
      select(active);
      const max = document.documentElement.scrollHeight - innerHeight;
      topLink.hidden = scrollY < 400;
      root.toggleAttribute('data-scrolled', scrollY > 50);
      root.toggleAttribute('data-landscape', max - scrollY < 74);
      progress.style.transform = `scaleX(${max > 0 ? Math.min(1,scrollY / max) : 0})`;
    }
    function schedule() { if (!queued) { queued = true; requestAnimationFrame(update); } }
    addEventListener('scroll',schedule,{passive:true});
    addEventListener('resize',schedule);
    links.forEach(link => link.addEventListener('click', () => select(link)));
    const layout = new ResizeObserver(schedule);
    layout.observe(document.body);
    links.forEach(link => layout.observe(link));
    document.addEventListener('home-language',schedule);
    document.fonts.ready.then(update);
    update();
    // Existing filters keep their logic; animate the resulting visible rows only.
    document.getElementById('tagFilter')?.addEventListener('click', event => {
      if (!event.target.closest('button') || reduced.matches) return;
      requestAnimationFrame(() => {
        document.querySelectorAll('.pub-item').forEach(row => {
          if (getComputedStyle(row).display !== 'none') row.animate([
            {opacity:.45,transform:'translateY(6px)'}, {opacity:1,transform:'translateY(0)'}
          ], {duration:260,easing:'cubic-bezier(.2,.8,.2,1)'});
        });
      });
    });
    document.querySelector('main').addEventListener('pointermove', event => {
      if (reduced.matches || event.pointerType !== 'mouse') return;
      const row = event.target.closest('.news-item,.experience-item,.project-card,.research-list > div,.pub-item');
      if (!row) return;
      const rect = row.getBoundingClientRect();
      row.style.setProperty('--light', (event.clientX - rect.left + 14) + 'px');
      row.style.setProperty('--light-y', (event.clientY - rect.top) + 'px');
    });
    // The music shell owns history, including same-page anchor navigation.
    window.addEventListener('click', event => {
        const anchor = event.target.closest('a[href^="#"]');
        if (window.SiteMusicNavigation && anchor && anchor.hash === location.hash && !event.ctrlKey && !event.metaKey) {
            document.getElementById(anchor.hash.slice(1))?.scrollIntoView();
        }
    }, true);

    filters.forEach(button => button.addEventListener('click', () => {
        const topic = button.dataset.filter;
        filters.forEach(other => other.setAttribute('aria-pressed', String(button === other)));
        papers.forEach(paper => {
            paper.hidden = topic !== 'all' && !paper.dataset.topics.split(' ').includes(topic);
        });
    }));
    // Keep the local Stars placeholder if the badge service is unreachable.
    document.querySelectorAll('.paper-stars img').forEach(image => {
        const showBadge = () => image.classList.add('loaded');
        if (image.naturalWidth) showBadge();
        else image.addEventListener('load', showBadge, { once: true });
    });
    document.querySelectorAll('.author-toggle').forEach(button => button.addEventListener('click', () => {
        button.setAttribute('aria-expanded', String(button.getAttribute('aria-expanded') !== 'true'));
    }));
    document.querySelectorAll('[data-citation]').forEach(button => button.addEventListener('click', () => {
        copyCitation(button.dataset.citation, button);
    }));

    document.querySelectorAll('.figure').forEach(button => button.addEventListener('click', () => {
        const figure = button.querySelector('img');
        preview.querySelector('h2').textContent = figure.alt;
        preview.querySelector('img').src = figure.dataset.deferredSrc || figure.src;
        preview.showModal();
    }));
    preview.addEventListener('click', event => {
        if (event.target === preview) preview.close();
    });
})();

// The half turn reverses both ribbon edges after one circuit.
(() => {
  const home = document.querySelector('.glass-monogram');
  const canvas = home.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const tau = 2 * Math.PI;
  let ink;
  let phase = 0, speed = 1, target = 1, frame = 0, last = 0;
  function draw() {
    const scale = canvas.width / 48;
    ctx.setTransform(scale,0,0,scale,0,0);
    ctx.clearRect(0,0,48,48);
    ctx.fillStyle = ink;
    const tilt = .15 * Math.sin(phase);
    for (let i = 0; i < 56; i++) {
      const t = tau * i / 56 + phase;
      const x = Math.cos(t), z = Math.sin(t);
      const twist = t / 2 - phase + .4;
      const light = (1 + z) / 2;
      for (let j = -2; j <= 2; j++) {
        const width = j * 1.84;
        const radius = 17.6 + width * Math.cos(twist);
        const px = radius * x;
        const py = radius * z * (x * .91 + tilt) + width * Math.sin(twist);
        ctx.globalAlpha = .32 + light * .68;
        ctx.beginPath();
        ctx.arc(24 + px,24 + py - px * .13,.59 + .18 * light,0,tau);
        ctx.fill();
      }
    }
  }
  function tick(now) {
    frame = 0;
    if (!last || now - last >= 32) {
      speed += (target - speed) * .14;
      phase += Math.min(65, last ? now - last : 0) * .00053 * speed;
      last = now;
      draw();
    }
    frame = requestAnimationFrame(tick);
  }
  function refresh() {
    cancelAnimationFrame(frame);
    last = 0;
    if (document.hidden || !canvas.offsetWidth) return;
    ink = getComputedStyle(home).color;
    canvas.width = canvas.height = 48 * Math.max(2,Math.ceil(devicePixelRatio));
    draw();
    if (!reduced.matches) frame = requestAnimationFrame(tick);
  }
  home.addEventListener('pointerenter', () => target = 2.6);
  home.addEventListener('pointerleave', () => target = 1);
  reduced.addEventListener('change',refresh);
  document.addEventListener('visibilitychange',refresh);
  new ResizeObserver(refresh).observe(home);
  new MutationObserver(refresh).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  refresh();
})();

// Load third-party pages only while an Experience title is hovered.
(() => {
  let popup, timer;
  function closePreview() {
    clearTimeout(timer);
    popup?.remove();
    popup = null;
  }
  function preview(link) {
    const rect = link.getBoundingClientRect();
    const panel = document.createElement('aside');
    panel.className = 'site-preview';
    panel.setAttribute('aria-hidden', 'true');
    const header = document.createElement('header');
    header.textContent = link.hostname.replace(/^www[.]/, '');
    const viewport = document.createElement('div');
    panel.append(header, viewport);
    document.body.append(panel);
    popup = panel;
    const scale = panel.clientWidth / 1280;
    const below = innerHeight - rect.bottom;
    const above = rect.top;
    const up = below < 800 * scale + 60 && above > below;
    viewport.style.height = Math.min(800 * scale, Math.max(0, (up ? above : below) - 60)) + 'px';
    panel.style.left = Math.max(12, Math.min(rect.left, innerWidth - panel.offsetWidth - 12)) + 'px';
    panel.style.top = (up ? rect.top - panel.offsetHeight - 10 : rect.bottom + 10) + 'px';
    const frame = document.createElement('iframe');
    frame.title = link.textContent.trim();
    frame.tabIndex = -1;
    frame.referrerPolicy = 'no-referrer';
    frame.sandbox = 'allow-scripts allow-same-origin';
    frame.style.transform = 'scale(' + scale + ')';
    frame.onload = () => panel.classList.add('ready');
    frame.src = link.href;
    viewport.append(frame);
  }
  document.querySelectorAll('#experience [data-site-preview]').forEach(link => {
    link.addEventListener('pointerenter', event => {
      if (event.pointerType === 'touch') return;
      closePreview();
      timer = setTimeout(() => preview(link), 160);
    });
    for (const name of ['pointerleave','pointercancel','click']) link.addEventListener(name, closePreview);
  });
  for (const name of ['blur','resize','scroll','pagehide']) window.addEventListener(name, closePreview);
  document.addEventListener('keydown', event => { if (event.key === 'Escape') closePreview(); });
})();
