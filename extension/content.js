let videoId = null;
let ws = null;
let reconnectAttempts = 0;
const MAX_RECONNECT_ATTEMPTS = 10;
const RECONNECT_DELAY = 3000;
let lastVideoInfo = null;

function connectWebSocket() {
  ws = new WebSocket('ws://localhost:8765');

  ws.onopen = () => {
    console.log('[YT Discord RPC] Connected to local app');
    reconnectAttempts = 0;
    requestVideoInfo();
  };

  ws.onclose = () => {
    console.log('[YT Discord RPC] Disconnected from local app');
    if (reconnectAttempts < MAX_RECONNECT_ATTEMPTS) {
      reconnectAttempts++;
      setTimeout(connectWebSocket, RECONNECT_DELAY);
    }
  };

  ws.onerror = (err) => {
    console.error('[YT Discord RPC] WebSocket error:', err);
  };
}

function sendToApp(data) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(data));
  }
}

function getVideoIdFromUrl() {
  const urlParams = new URLSearchParams(window.location.search);
  return urlParams.get('v');
}

function extractVideoInfo() {
  const player = document.querySelector('#movie_player, .html5-video-player');
  if (!player) return null;

  const videoElement = player.querySelector('video');
  if (!videoElement) return null;

  let titleEl = document.querySelector('h1.ytd-video-primary-info-renderer');
  if (!titleEl) titleEl = document.querySelector('#title h1');
  if (!titleEl) titleEl = document.querySelector('.title.style-scope.ytd-video-primary-info-renderer');
  if (!titleEl) titleEl = document.querySelector('h1.title');
  if (!titleEl) titleEl = document.querySelector('yt-formatted-string.ytd-video-primary-info-renderer');

  let authorEl = document.querySelector('#owner-name a');
  if (!authorEl) authorEl = document.querySelector('.ytd-channel-name a');
  if (!authorEl) authorEl = document.querySelector('#text a');
  if (!authorEl) authorEl = document.querySelector('ytd-channel-name a');

  const currentTime = videoElement.currentTime || 0;
  const duration = videoElement.duration || 0;

  return {
    videoId,
    title: titleEl?.textContent?.trim() || 'Unknown Title',
    author: authorEl?.textContent?.trim() || 'Unknown Author',
    currentTime: Math.floor(currentTime),
    duration: Math.floor(duration),
    thumbnail: `https://img.youtube.com/vi/${videoId}/maxresdefault.jpg`,
    paused: videoElement.paused,
    url: window.location.href
  };
}

function requestVideoInfo() {
  videoId = getVideoIdFromUrl();
  if (!videoId) return;

  const info = extractVideoInfo();
  if (info) {
    lastVideoInfo = info;
    sendToApp({ type: 'VIDEO_INFO', data: info });
  }
}

function setupVideoObserver() {
  const checkVideo = () => {
    const newVideoId = getVideoIdFromUrl();
    if (newVideoId && newVideoId !== videoId) {
      videoId = newVideoId;
      requestVideoInfo();
      return;
    }

    const info = extractVideoInfo();
    if (info) {
      const changed = !lastVideoInfo ||
        info.title !== lastVideoInfo.title ||
        info.paused !== lastVideoInfo.paused ||
        Math.abs(info.currentTime - lastVideoInfo.currentTime) >= 1;

      if (changed) {
        lastVideoInfo = info;
        sendToApp({ type: 'VIDEO_PROGRESS', data: info });
      }
    }
  };

  setInterval(checkVideo, 1000);

  document.addEventListener('yt-navigate-finish', () => {
    setTimeout(requestVideoInfo, 500);
  });

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      requestVideoInfo();
    }
  });
}

function init() {
  if (window.location.hostname.includes('youtube.com')) {
    connectWebSocket();
    setupVideoObserver();
    requestVideoInfo();
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}