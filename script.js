'use strict';

// Texts written by this file come from i18n.js, which also switches the page language.
const {t} = window.TopaI18n;

// Content and image links remain usable when JavaScript is unavailable.
const menuButton = document.querySelector('.menu-toggle');
const navigation = document.querySelector('#main-nav');
menuButton.hidden = false;
function closeMenu() {
  menuButton.setAttribute('aria-expanded', 'false');
  menuButton.setAttribute('aria-label', t('ui.menuOpen'));
  navigation.classList.remove('is-open');
}
menuButton.addEventListener('click', () => {
  const open = menuButton.getAttribute('aria-expanded') !== 'true';
  menuButton.setAttribute('aria-expanded', String(open));
  menuButton.setAttribute('aria-label', t(open ? 'ui.menuClose' : 'ui.menuOpen'));
  navigation.classList.toggle('is-open', open);
});
navigation.addEventListener('click', (event) => {
  if (event.target.closest('a')) closeMenu();
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && menuButton.getAttribute('aria-expanded') === 'true') {
    closeMenu();
    menuButton.focus();
  }
});
document.addEventListener('click', (event) => {
  if (!event.target.closest('.site-header')) closeMenu();
});

// The deployment fills the grid with every cover and original from YouTube; the first few show at once.
const videoGrid = document.querySelector('.video-grid');
const videos = [...videoGrid.querySelectorAll('.video-card')];
const videoMore = document.querySelector('.video-more');
const videoToggle = document.querySelector('#video-toggle');
const firstVideos = 6;
let videoFilter = 'all';
let showAllVideos = false;
function videoCategory(video) {
  if (video.dataset.category) return video.dataset.category;
  return video.querySelector('p').textContent.trim() === 'Cover' ? 'cover' : 'original';
}
function updateVideos() {
  const matching = videos.filter((video) => videoFilter === 'all' || videoCategory(video) === videoFilter);
  videos.forEach((video) => { video.hidden = true; });
  matching.forEach((video, index) => { video.hidden = !showAllVideos && index >= firstVideos; });
  videoGrid.classList.toggle('is-filtered', videoFilter !== 'all');
  videoMore.hidden = matching.length <= firstVideos;
  videoToggle.setAttribute('aria-expanded', String(showAllVideos));
  videoToggle.firstChild.textContent = (showAllVideos ? t('ui.videoLess') : t('ui.videoAll', {n: matching.length})) + ' ';
  videoToggle.querySelector('span').textContent = showAllVideos ? '−' : '＋';
}
document.querySelector('.media-toolbar').hidden = false;
document.querySelectorAll('[data-filter]').forEach((button) => {
  button.addEventListener('click', () => {
    videoFilter = button.dataset.filter;
    showAllVideos = false;
    document.querySelectorAll('[data-filter]').forEach((other) => {
      other.setAttribute('aria-pressed', String(other === button));
    });
    updateVideos();
    document.dispatchEvent(new CustomEvent('topa:videos-filtered'));
  });
});
videoToggle.addEventListener('click', () => {
  showAllVideos = !showAllVideos;
  updateVideos();
  if (!showAllVideos) document.querySelector('#media').scrollIntoView({block: 'start'});
});
updateVideos();

// Popups grow out of what was clicked and shrink back into it when closed; the dark background fades.
// With reduced motion they only fade.
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const POPUP_SHADE = ['rgba(10, 26, 39, 0)', 'rgba(10, 26, 39, 0.95)'];
const usableRect = (element) => {
  const rect = element && element.getBoundingClientRect();
  return rect && rect.width && rect.height ? rect : null;
};
// The transform that puts a box drawn at "to" over "from" (whole box visible, centred).
const flyFrom = (from, to) => {
  const scale = Math.min(from.width / to.width, from.height / to.height);
  const dx = from.left + from.width / 2 - (to.left + to.width / 2);
  const dy = from.top + from.height / 2 - (to.top + to.height / 2);
  return `translate(${dx}px, ${dy}px) scale(${scale})`;
};
function popupOpen(popup, content, from, to) {
  const extras = [...popup.querySelectorAll(':scope > .lightbox-close, :scope > p')];
  if (reduceMotion.matches || !from || !to) {
    popup.animate([{opacity: 0}, {opacity: 1}], {duration: 180, easing: 'ease-out'});
    return;
  }
  popup.animate([{backgroundColor: POPUP_SHADE[0]}, {backgroundColor: POPUP_SHADE[1]}], {duration: 320, easing: 'ease-out'});
  content.animate([{transform: flyFrom(from, to)}, {transform: 'none'}], {duration: 380, easing: 'cubic-bezier(.2,.8,.2,1)'});
  extras.forEach((extra) => extra.animate([{opacity: 0}, {opacity: 0, offset: 0.6}, {opacity: 1}], {duration: 420}));
}
function popupClose(popup, content, from, to) {
  if (popup.dataset.closing) return;
  popup.dataset.closing = 'true';
  const extras = [...popup.querySelectorAll(':scope > .lightbox-close, :scope > p')];
  // A timer backs up the animation: a hidden tab pauses animations, and the popup must still close.
  let fallback = 0;
  const done = () => {
    clearTimeout(fallback);
    if (!popup.dataset.closing) return;
    delete popup.dataset.closing;
    popup.close();
  };
  fallback = setTimeout(done, 450);
  if (reduceMotion.matches || !from || !to) {
    popup.animate([{opacity: 1}, {opacity: 0}], {duration: 150, easing: 'ease-in', fill: 'forwards'}).finished.then(done, done);
    return;
  }
  extras.forEach((extra) => extra.animate([{opacity: 1}, {opacity: 0}], {duration: 120, fill: 'forwards'}));
  popup.animate([{backgroundColor: POPUP_SHADE[1]}, {backgroundColor: POPUP_SHADE[0]}], {duration: 280, easing: 'ease-in', fill: 'forwards'});
  content.animate([{transform: 'none'}, {transform: flyFrom(from, to)}], {duration: 280, easing: 'cubic-bezier(.4,0,.6,1)', fill: 'forwards'})
    .finished.then(done, done);
}
// A closed popup drops the animations that held its last frame, so it opens cleanly next time.
document.querySelectorAll('#image-dialog, #video-dialog').forEach((popup) => {
  popup.addEventListener('close', () => {
    [popup, ...popup.querySelectorAll('*')].forEach((element) => element.getAnimations().forEach((animation) => animation.cancel()));
  });
});

// Videos play in place; a modified click (new tab) still opens YouTube.
const videoDialog = document.querySelector('#video-dialog');
const videoFrame = videoDialog.querySelector('.video-frame');
const videoCaption = document.querySelector('#video-dialog-title');
function videoId(link) {
  const id = link.dataset.videoId || new URL(link.href).searchParams.get('v');
  return /^[\w-]{11}$/.test(id || '') ? id : null;
}
if (typeof videoDialog.showModal === 'function') {
  // Video cards, the vertical Shorts cards and the timeline's video buttons and photos all play in the same dialog.
  document.addEventListener('click', (event) => {
    const link = event.target.closest('.video-card, .short-card, .timeline-link[data-video-id], .timeline-photo[data-video-id], .secret-src[data-video-id]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const id = videoId(link);
    if (!id) return;
    event.preventDefault();
    const short = link.classList.contains('short-card') || link.dataset.short === 'true';
    const title = link.dataset.title || link.querySelector('h3').textContent.trim();
    const player = document.createElement('iframe');
    const start = parseInt(link.dataset.start, 10); // the secrets list jumps to the moment it was said
    player.src = `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&rel=0${start > 0 ? `&start=${start}` : ''}`;
    player.title = title;
    player.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    player.allowFullscreen = true;
    player.referrerPolicy = 'strict-origin-when-cross-origin';
    videoFrame.replaceChildren(player);
    videoDialog.classList.toggle('is-short', short);
    const youtube = document.createElement('a');
    youtube.href = link.href;
    youtube.target = '_blank';
    youtube.rel = 'noopener noreferrer';
    youtube.textContent = t('ui.watch');
    const credit = link.querySelector(':scope > div > span');
    const released = link.querySelector('time');
    const details = [title, credit && credit.textContent.trim(), released && released.textContent.trim()];
    videoCaption.replaceChildren(`${details.filter(Boolean).join(' · ')}　`, youtube);
    videoSource = link.querySelector('img') || link;
    videoDialog.showModal();
    document.body.classList.add('modal-open');
    popupOpen(videoDialog, videoFrame, usableRect(videoSource), usableRect(videoFrame));
  });
  let videoSource = null;
  const closeVideo = () => popupClose(videoDialog, videoFrame, usableRect(videoSource), usableRect(videoFrame));
  videoDialog.querySelector('.lightbox-close').addEventListener('click', closeVideo);
  // The popup covers the screen: a click on the dark area around the player closes it.
  videoDialog.addEventListener('click', (event) => {
    if (event.target === videoDialog) closeVideo();
  });
  videoDialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    closeVideo();
  });
  videoDialog.addEventListener('close', () => {
    document.body.classList.remove('modal-open');
    videoFrame.replaceChildren(); // removing the player stops playback
  });
}

// The Shorts row scrolls sideways: big arrows move it one screenful of cards at a time, and the dots
// below show where you are (the last dot lights up only at the very end). Swiping works as usual.
const shortsRow = document.querySelector('#shorts-row');
if (shortsRow) {
  const viewport = shortsRow.closest('.shorts-viewport');
  const arrows = [...document.querySelectorAll('.shorts-arrow')];
  const dotsBox = document.querySelector('.shorts-dots');
  const maxDots = 10;
  let dots = [];
  const maxScroll = () => Math.max(0, shortsRow.scrollWidth - shortsRow.clientWidth);
  const step = () => {
    const card = shortsRow.querySelector('.short-card');
    if (!card) return shortsRow.clientWidth;
    const gap = parseFloat(getComputedStyle(shortsRow).columnGap) || 0;
    const unit = card.getBoundingClientRect().width + gap;
    return Math.max(unit, Math.floor((shortsRow.clientWidth + gap) / unit) * unit);
  };
  const labelDots = () => dots.forEach((dot, index) => {
    dot.setAttribute('aria-label', t('shorts.page', {n: index + 1, total: dots.length}));
  });
  const buildDots = () => {
    const count = maxScroll() <= 2 ? 0 : Math.min(maxDots, Math.ceil(maxScroll() / step() - 0.05) + 1);
    if (count === dots.length) return;
    dots = Array.from({length: count}, (_, index) => {
      const dot = document.createElement('button');
      dot.type = 'button';
      dot.className = 'shorts-dot';
      dot.addEventListener('click', () => {
        shortsRow.scrollTo({left: count > 1 ? maxScroll() * index / (count - 1) : 0, behavior: 'smooth'});
      });
      return dot;
    });
    dotsBox.replaceChildren(...dots);
    labelDots();
  };
  const update = () => {
    const scrollable = maxScroll() > 2;
    const atStart = shortsRow.scrollLeft <= 2;
    const atEnd = shortsRow.scrollLeft >= maxScroll() - 2;
    arrows.forEach((arrow) => {
      arrow.hidden = !scrollable;
      const off = arrow.dataset.dir === '-1' ? atStart : atEnd;
      arrow.classList.toggle('is-off', off);
      arrow.tabIndex = off ? -1 : 0;
    });
    viewport.classList.toggle('at-start', atStart);
    viewport.classList.toggle('at-end', atEnd);
    dotsBox.hidden = !scrollable;
    buildDots();
    const active = atEnd ? dots.length - 1 : Math.min(dots.length - 2, Math.round(shortsRow.scrollLeft / maxScroll() * (dots.length - 1)));
    dots.forEach((dot, index) => {
      dot.classList.toggle('is-active', index === active);
      dot.setAttribute('aria-current', index === active ? 'true' : 'false');
    });
  };
  arrows.forEach((arrow) => arrow.addEventListener('click', () => {
    shortsRow.scrollBy({left: Number(arrow.dataset.dir) * step(), behavior: 'smooth'});
  }));
  shortsRow.addEventListener('scroll', update, {passive: true});
  window.addEventListener('resize', update);
  document.addEventListener('topa:language', labelDots);
  update();
}

const fanart = [...document.querySelectorAll('.fanart-card')];
const moreButton = document.querySelector('#fanart-toggle');
const galleryStatus = document.querySelector('#gallery-status');
const firstFanart = 6;
let showAllFanart = false;
function updateFanart() {
  fanart.slice(firstFanart).forEach((card) => { card.hidden = !showAllFanart; });
  moreButton.setAttribute('aria-expanded', String(showAllFanart));
  moreButton.textContent = showAllFanart ? `${t('ui.fanartLess')} −` : `${t('ui.fanartAll', {n: fanart.length})} ＋`;
  galleryStatus.textContent = showAllFanart
    ? t('ui.fanartEvery', {n: fanart.length})
    : t('ui.fanartSome', {shown: firstFanart, rest: fanart.length - firstFanart});
}
document.querySelector('.gallery-more').hidden = false;
moreButton.addEventListener('click', () => {
  showAllFanart = !showAllFanart;
  updateFanart();
  if (!showAllFanart) document.querySelector('#fanart').scrollIntoView({block: 'start'});
});
updateFanart();

const dialog = document.querySelector('#image-dialog');
const dialogImage = document.querySelector('#lightbox-image');
const dialogCaption = document.querySelector('#lightbox-caption');
if (typeof dialog.showModal === 'function') {
  let imageSource = null;
  // Where the picture sits on screen: fitted inside the popup, keeping its proportions.
  const imageBox = () => {
    const width = dialogImage.naturalWidth;
    const height = dialogImage.naturalHeight;
    if (!width || !height) return null;
    const scale = Math.min(dialog.clientWidth / width, dialog.clientHeight / height);
    return new DOMRect((dialog.clientWidth - width * scale) / 2, (dialog.clientHeight - height * scale) / 2, width * scale, height * scale);
  };
  const closeImage = () => popupClose(dialog, dialogImage, usableRect(imageSource), imageBox());
  document.querySelectorAll('.image-open').forEach((link) => {
    link.addEventListener('click', async (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const image = link.querySelector('img');
      const card = link.closest('.fanart-card, .visual-card, .ref-sheet');
      const author = card.querySelector('.fanart-author');
      // Fan art names its artist; key visuals are by Rocks; the reference sheet shows its name only.
      const credit = author ? author.textContent.trim() : card.classList.contains('visual-card') ? t('ui.byRocks') : '';
      dialogImage.src = link.href;
      dialogImage.alt = image.alt;
      dialogCaption.textContent = credit ? `${image.alt} · ${credit}` : image.alt;
      imageSource = image;
      dialogImage.style.visibility = 'hidden';
      dialog.showModal();
      document.body.classList.add('modal-open');
      // The thumbnail is usually the same file, so the picture is ready at once; wait briefly otherwise.
      await Promise.race([dialogImage.decode().catch(() => {}), new Promise((resolve) => setTimeout(resolve, 400))]);
      dialogImage.style.visibility = '';
      popupOpen(dialog, dialogImage, usableRect(image), imageBox());
    });
  });
  dialog.querySelector('.lightbox-close').addEventListener('click', closeImage);
  // The picture fills the screen, so a click anywhere on it (or on the dark edges) closes it.
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog || event.target === dialogImage) closeImage();
  });
  dialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    closeImage();
  });
  dialog.addEventListener('close', () => {
    document.body.classList.remove('modal-open');
    dialogImage.removeAttribute('src');
  });
}

if ('IntersectionObserver' in window) {
  const sectionObserver = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      navigation.querySelectorAll('a').forEach((link) => {
        if (link.hash === '#' + entry.target.id) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      });
    });
  }, {rootMargin: '-15% 0px -60% 0px'});
  navigation.querySelectorAll('a').forEach((link) => {
    const target = document.querySelector(link.hash);
    if (target) sectionObserver.observe(target);
  });
}

// Texts this file wrote follow a language switch.
document.addEventListener('topa:language', () => {
  menuButton.setAttribute('aria-label', t(menuButton.getAttribute('aria-expanded') === 'true' ? 'ui.menuClose' : 'ui.menuOpen'));
  updateVideos();
  updateFanart();
});

// Little secrets: one group at a time behind tabs (arrow keys move between tabs). Without JS all groups show.
const secretTabs = document.querySelector('.secret-tabs');
if (secretTabs) {
  const tabs = [...secretTabs.querySelectorAll('[role=tab]')];
  const calmSecrets = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const show = (tab, focus) => {
    tabs.forEach((other) => {
      const on = other === tab;
      other.setAttribute('aria-selected', String(on));
      other.tabIndex = on ? 0 : -1;
      const panel = document.getElementById(other.getAttribute('aria-controls'));
      panel.hidden = !on;
      if (on && !calmSecrets) {
        panel.querySelectorAll('li').forEach((item, index) => item.style.setProperty('--i', Math.min(index, 8)));
        panel.classList.remove('is-entering');
        void panel.offsetWidth; // replay the entrance on every switch
        panel.classList.add('is-entering');
      }
    });
    if (focus) tab.focus();
  };
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => show(tab));
    tab.addEventListener('keydown', (event) => {
      const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[event.key];
      const jump = {Home: 0, End: tabs.length - 1}[event.key];
      if (step === undefined && jump === undefined) return;
      event.preventDefault();
      show(tabs[jump ?? (index + step + tabs.length) % tabs.length], true);
    });
  });
  secretTabs.closest('section').classList.add('is-tabbed');
  secretTabs.hidden = false;
  tabs.forEach((tab) => { document.getElementById(tab.getAttribute('aria-controls')).hidden = tab.getAttribute('aria-selected') !== 'true'; });
}

// "最後開台" under the YouTube / Twitch links: the build writes the time, this adds how long ago it was
// (from the end of a Twitch stream, when known). In the banner the time itself becomes "8 天前".
// A Twitch stream in progress shows "直播中". The site is checked every 30 minutes; if no check has seen the
// stream for LIVE_STALE minutes (a missed or late run), the page counts from the last time it was seen instead.
const LIVE_STALE = 90;
const lastStreams = [...document.querySelectorAll('.link-last:not([hidden]) time[datetime], .hero-last-link time[data-ago]')];
const minutesSince = (text) => Math.round((Date.now() - Date.parse(text)) / 60000);
const agoText = (relative, minutes) => {
  const [value, unit] = minutes < 60 ? [-minutes, 'minute']
    : minutes < 60 * 24 ? [-Math.round(minutes / 60), 'hour'] : [-Math.round(minutes / 1440), 'day'];
  return relative.format(value, unit);
};
const showStreamAgo = () => {
  const language = document.documentElement.lang || 'zh-Hant';
  const relative = 'RelativeTimeFormat' in Intl ? new Intl.RelativeTimeFormat(language, {numeric: 'auto'}) : null;
  lastStreams.forEach((time) => {
    if (time.hasAttribute('data-ago')) {
      if (time.hasAttribute('data-live')) {
        if (!(minutesSince(time.dateTime) >= LIVE_STALE)) return;
        time.removeAttribute('data-live');
        time.closest('.hero-last-link').classList.remove('is-live');
      }
      const minutes = minutesSince(time.dateTime);
      if (!relative || Number.isNaN(minutes) || minutes < 0) return;
      time.textContent = agoText(relative, minutes);
      return;
    }
    const line = time.closest('.link-last');
    if (time.dataset.seen) {
      if (!(minutesSince(time.dataset.seen) >= LIVE_STALE)) return;
      line.classList.remove('is-live');
      line.querySelector('.link-live').hidden = true;
      line.querySelector('.link-ended').hidden = false;
      time.dataset.ended = time.dataset.seen;
      delete time.dataset.seen;
    }
    let ago = line.querySelector('.link-last-ago');
    if (!ago) {
      ago = document.createElement('span');
      ago.className = 'link-last-ago';
      time.after(ago);
    }
    const minutes = minutesSince(time.dataset.ended || time.dateTime);
    ago.textContent = !relative || Number.isNaN(minutes) || minutes < 0 ? '' : ` · ${agoText(relative, minutes)}`;
  });
};
if (lastStreams.length) {
  showStreamAgo();
  document.addEventListener('topa:language', showStreamAgo);
}

// Copyright line in the footer: "© 2024–<this year>".
document.querySelectorAll('.footer-year').forEach((year) => { year.textContent = new Date().getFullYear(); });
