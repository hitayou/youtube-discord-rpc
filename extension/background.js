let ws = null;
let reconnect = 0;
const MAX_RECONNECT = 10;
const DELAY = 3000;
let currentVideoId = null;
let isConnected = false;

function connect() {
  if (ws && (ws.readyState === 1 || ws.readyState === 0)) return;
  ws = new WebSocket('ws://localhost:8765');
  ws.onopen = () => { reconnect = 0; isConnected = true; requestVideo(); };
  ws.onclose = () => { isConnected = false; if (reconnect < MAX_RECONNECT) { reconnect++; setTimeout(connect, DELAY); } };
  ws.onerror = () => {};
  ws.onmessage = e => { try { handle(JSON.parse(e.data)); } catch {} };
}

function handle(msg) {
  if (msg.type === 'CONFIG_SYNC') {
    if (msg.theme) chrome.storage.local.set({ theme: msg.theme });
    if (msg.language) chrome.storage.local.set({ language: msg.language });
  }
}

function requestVideo() {
  chrome.tabs.query({ active: true, currentWindow: true }, tabs => {
    if (tabs[0]?.url?.includes('youtube.com/watch')) {
      chrome.scripting.executeScript({ target: { tabId: tabs[0].id }, func: extract }, res => {
        if (res?.[0]?.result) {
          const info = res[0].result;
          currentVideoId = info.videoId;
          if (ws?.readyState === 1) ws.send(JSON.stringify({ type: 'VIDEO_INFO', data: info }));
        }
      });
    }
  });
}

function extract() {
  const p = document.querySelector('#movie_player, .html5-video-player');
  if (!p) return null;
  const v = p.querySelector('video');
  if (!v) return null;
  let t = document.querySelector('h1.ytd-video-primary-info-renderer') || document.querySelector('#title h1') || document.querySelector('.title.style-scope.ytd-video-primary-info-renderer') || document.querySelector('h1.title') || document.querySelector('yt-formatted-string.ytd-video-primary-info-renderer');
  let a = document.querySelector('#owner-name a') || document.querySelector('.ytd-channel-name a') || document.querySelector('#text a') || document.querySelector('ytd-channel-name a');
  const id = new URLSearchParams(location.search).get('v');
  return { videoId: id, title: t?.textContent?.trim() || 'Unknown', author: a?.textContent?.trim() || 'Unknown', currentTime: v.currentTime || 0, duration: v.duration || 0, thumbnail: `https://img.youtube.com/vi/${id}/maxresdefault.jpg`, paused: v.paused, url: location.href };
}

function observe() {
  setInterval(() => {
    if (!isConnected) return;
    chrome.tabs.query({ active: true, currentWindow: true }, tabs => {
      if (tabs[0]?.url?.includes('youtube.com/watch')) {
        chrome.scripting.executeScript({ target: { tabId: tabs[0].id }, func: extract }, res => {
          if (res?.[0]?.result && res[0].result.videoId === currentVideoId && ws?.readyState === 1) {
            ws.send(JSON.stringify({ type: 'VIDEO_PROGRESS', data: res[0].result }));
          }
        });
      }
    });
  }, 1000);

  chrome.tabs.onActivated.addListener(() => setTimeout(requestVideo, 300));
  chrome.tabs.onUpdated.addListener((id, ch, tab) => {
    if (ch.status === 'complete' && tab.url?.includes('youtube.com/watch')) {
      currentVideoId = null;
      setTimeout(requestVideo, 500);
    }
  });
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.set({ theme: 'dark', language: 'ru' });
  connect();
  observe();
});

chrome.runtime.onStartup.addListener(() => {
  connect();
  observe();
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === 'PING') sendResponse({ status: 'ok' });
});