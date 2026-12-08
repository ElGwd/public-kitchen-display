// A Home button on every other site (Netflix, YouTube...) so the touchscreen can get back to the dashboard.
const b = document.createElement("button");
b.textContent = "⌂ Home";
b.style.cssText = "position:fixed;top:12px;left:12px;z-index:2147483647;padding:10px 16px;font:600 18px sans-serif;" +
  "color:#fff;background:rgba(0,0,0,.55);border:1px solid rgba(255,255,255,.4);border-radius:10px;opacity:.7";
// shortcut: assumes the app is on port 80 (the default KITCHEN_PORT); change here if you moved it
b.onclick = () => { document.exitFullscreen?.().catch(() => {}); location.href = "http://localhost/home"; };
// a full-screen video player hides everything outside it, so move the button inside
const place = () => {
  const f = document.fullscreenElement;
  (f && f.tagName !== "VIDEO" ? f : document.documentElement).appendChild(b);
};
document.addEventListener("fullscreenchange", place);
place();
