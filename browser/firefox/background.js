/* No URL, history, screenshot or disk storage. Only answer the local dock. */
let port;
// Browsers title a page without <title> after its URL, and URLs must not leave.
const bare = u => String(u || "").replace(/^[a-z]+:\/\/([^\/?#]*@)?(www\.)?/i, "").replace(/\/$/, "");
const rest = s => s.slice(s.search(/[\/?#]|$/));
function pageTitle({title, url}) {
  if (!title || !url || !/[\/?.]/.test(title)) return title || "";
  const urls = [url];
  try { urls.push(decodeURI(url)); } catch (e) { /* malformed escape: raw form only */ }
  // Punycode hosts are shown in Unicode: only what follows the host can be compared.
  const idn = u => /^[^\/?#]*xn--/i.test(bare(u)) &&
    /^[^\s\/?#]*[^\x00-\x7f][^\s\/?#]*\./.test(bare(title) + ".") &&
    rest(bare(u)).startsWith(rest(bare(title)));
  return urls.some(u => bare(u).startsWith(bare(title)) || idn(u)) ? "" : title;
}
function handle(request, send, api) {
  const {op, serial, id, window: windowId} = request;
  const reply = result => send({serial, result});
  if (op === "list") {
    api.tabs.query({}, tabs => {
      if (api.runtime.lastError || !tabs) return reply([]);
      reply(tabs.filter(t => t.incognito === false && t.id >= 0 && t.windowId >= 0)
        .slice(0, 1000).map(t => ({
          window: t.windowId, id: t.id, private: false, active: !!t.active, audible: !!t.audible,
          title: Array.from(pageTitle(t)).slice(0, 160).join("")
        })));
    });
  } else if (op === "activate" && Number.isInteger(id) && Number.isInteger(windowId)) {
    api.tabs.get(id, tab => {
      if (api.runtime.lastError || !tab || tab.incognito !== false || tab.windowId !== windowId)
        return reply(false);
      api.tabs.update(id, {active: true}, updated => {
        if (api.runtime.lastError || !updated || updated.windowId !== windowId) return reply(false);
        api.windows.update(windowId, {focused: true}, () => reply(!api.runtime.lastError));
      });
    });
  }
}
function connect() {
  if (port) return;
  const peer = chrome.runtime.connectNative("io.github.thierryrene.araradock.tabs");
  port = peer;
  peer.onMessage.addListener(req => handle(req, msg => {
    if (port === peer) peer.postMessage(msg);
  }, chrome));
  peer.onDisconnect.addListener(() => {
    void chrome.runtime.lastError;
    port = null;
    chrome.alarms.create("retry", {delayInMinutes: 1});
  });
}
if (typeof chrome !== "undefined") {
  chrome.alarms.onAlarm.addListener(connect);
  chrome.runtime.onStartup.addListener(connect);
  chrome.runtime.onInstalled.addListener(connect);
  connect();
}
if (typeof module !== "undefined") module.exports = handle;
