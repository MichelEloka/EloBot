// Le robot du logo : il regarde la souris, cligne des yeux, et sourit quand on clique dessus. Immobile si le système ou l'utilisateur le demande.
const KEY = "elobot-animate", calm = matchMedia("(prefers-reduced-motion: reduce)");
let on = true; try { on = localStorage.getItem(KEY) !== "0"; } catch {}
const robots = [];

async function setup() {
  const text = await (await fetch("/elobot/img/logo.svg")).text();
  document.querySelectorAll(".robot").forEach((box, n) => {
    // deux robots dans la page : les dégradés gardent chacun leur nom
    box.innerHTML = text.replace(/elo-(bg|face)/g, `elo-$1-${n}`).replace(/<rect x="45"[^]*?<path[^>]*\/>/, `
      <g class="look"><g class="open"><rect x="45" y="56" width="11" height="23" rx="5.5" fill="#1D48E0"/><rect x="72.5" y="56" width="11" height="23" rx="5.5" fill="#1D48E0"/></g>
      <g class="wink"><rect x="45" y="56" width="11" height="23" rx="5.5" fill="#1D48E0"/><path d="M71 74.5c2.6-6.6 11.4-6.6 14 0" fill="none" stroke="#1D48E0" stroke-width="7" stroke-linecap="round"/></g>
      <g class="smile" fill="none" stroke="#1D48E0" stroke-width="7" stroke-linecap="round"><path d="M43.5 74.5c2.6-6.6 11.4-6.6 14 0"/><path d="M71 74.5c2.6-6.6 11.4-6.6 14 0"/></g></g>`)
      .replace('role="img" aria-label="EloBot"', 'aria-hidden="true"');
    box.onclick = () => { if (!moving()) return; box.classList.remove("happy"); void box.offsetWidth; box.classList.add("happy"); clearTimeout(box.t); box.t = setTimeout(() => box.classList.remove("happy"), 1100); };
    robots.push(box);
  });
}
const moving = () => on && !calm.matches;
const rest = () => robots.forEach((b) => { b.classList.remove("awake", "happy", "blink"); b.querySelector(".look").style.transform = ""; });
let frame = 0, sleep = 0;
addEventListener("pointermove", (e) => {
  if (!moving() || frame) return;
  frame = requestAnimationFrame(() => {
    frame = 0;
    for (const b of robots) {
      const r = b.getBoundingClientRect(); if (!r.width) continue;
      const dx = e.clientX - r.left - r.width / 2, dy = e.clientY - r.top - r.height * .53, far = Math.hypot(dx, dy) || 1, pull = Math.min(1, far / 160);
      b.classList.add("awake"); b.querySelector(".look").style.transform = `translate(${(dx / far * 9 * pull).toFixed(1)}px,${(dy / far * 7 * pull).toFixed(1)}px)`;
    }
    clearTimeout(sleep); sleep = setTimeout(rest, 9000);      // plus rien ne bouge : il reprend son clin d'œil
  });
}, { passive: true });
setInterval(() => { if (!moving() || document.hidden) return; robots.forEach((b) => { if (!b.classList.contains("awake")) return; b.classList.add("blink"); setTimeout(() => b.classList.remove("blink"), 130); }); }, 4300);
calm.addEventListener("change", rest);
export function toggleRobot() { on = !on; try { localStorage.setItem(KEY, on ? "1" : "0"); } catch {} if (!on) rest(); return on; }
setup().catch(() => {});                                      // sans le fichier, l'image de départ reste
