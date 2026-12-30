// The prayer tracker: today's 5 prayers with their sunnah, the night prayer, the Quran reading, and the last 7 days. The ticks go both ways to the tasks page, by a private sheet.
// EDIT these two. SHEET: the id of the private Google Sheet that the page uses too. PRAYER: the same values as PRAYER in the page.
const SHEET = "";
const PRAYER = { lat: 21.4225, lon: 39.8262, tz: "Asia/Riyadh", fajr: 18, isha: 17, asr: 1 };
const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const GROUND = "#0A2540", INK = "#FFFFFF", GRAY = "#FFFFFFB3", MUTED = "#FFFFFF8C", SKY = "#8FD3FF", TRACK = "#FFFFFF2E", GREEN = "#7EE2A8", AMBER = "#FFC27A";
const KEYS = ["fajr", "dhuhr", "asr", "maghrib", "isha"];
const WEEK = ["الأحد", "الاتنين", "التلات", "الأربع", "الخميس", "الجمعة", "السبت"];
const LETTER = ["ح", "ن", "ث", "ر", "خ", "ج", "س"];
const HOUR = 3600000, RIGHT = { textAlign: "trailing", maxWidth: "infinity", frameAlign: "trailing" };
const ar = n => Number(n).toLocaleString("ar-EG");
const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: INK, lineLimit: 1, ...o });

// Prayer times, worked out on the phone with the same sums as the tasks page. Minutes after midnight in PRAYER.tz.
const NAMES = ["الفجر", "الضهر", "العصر", "المغرب", "العشا"], DAY = 86400000, D = Math.PI / 180, LAT = PRAYER.lat, LON = PRAYER.lon;
const zoneShift = at => {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: PRAYER.tz, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" }).formatToParts(new Date(at)).map(x => [x.type, Number(x.value)]));
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - Math.floor(at / 60000) * 60000;
};
const prayers = (day, shift) => {
  const n = day / DAY + 2440587.5 - 2451545 + 0.5 - LON / 360, g = (357.529 + 0.98560028 * n) * D, q = 280.459 + 0.98564736 * n;
  const L = (q + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * D, e = (23.439 - 36e-8 * n) * D, dec = Math.asin(Math.sin(e) * Math.sin(L));
  let eq = ((q / 15 - Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L)) / D / 15) % 24 + 24) % 24;
  if (eq > 12) eq -= 24;
  const noon = 12 + shift / HOUR - LON / 15 - eq;
  const arc = a => Math.acos(Math.max(-1, Math.min(1, (Math.sin(a * D) - Math.sin(LAT * D) * Math.sin(dec)) / (Math.cos(LAT * D) * Math.cos(dec))))) / D / 15;
  return [noon - arc(-0.833), noon - arc(-PRAYER.fajr), noon, noon + arc(Math.atan(1 / (PRAYER.asr + Math.tan(Math.abs(LAT * D - dec)))) / D), noon + arc(-0.833), noon + arc(-PRAYER.isha)].map(h => Math.round(h * 60));
};
// Today's 5 prayers, with the moment of each; next is the first to come (5: all have passed).
const today = now => {
  const shift = zoneShift(now), day = Math.floor((now + shift) / DAY) * DAY;
  const make = d => { const sh = zoneShift(d + DAY / 2 - shift); return prayers(d, sh).slice(1).map((m, i) => ({ name: i === 1 && new Date(d).getUTCDay() === 5 ? "الجمعة" : NAMES[i], m, at: d + m * 60000 - sh })); };
  const list = make(day), next = list.findIndex(p => p.at > now), more = make(day + DAY);
  return { day, rise: prayers(day, zoneShift(day + DAY / 2 - shift))[0], key: new Date(day).toISOString().slice(0, 10), list, next: next < 0 ? 5 : next, coming: next < 0 ? more[0] : list[next], later: [...list, ...more].filter(p => p.at > now) };
};
// The date in words: "٢٠ رجب ١٤٤٨" (Umm al-Qura calendar) and "٢٩ ديسمبر ٢٠٢٦".
const dateIn = (day, cal, year) => { const p = Object.fromEntries(new Intl.DateTimeFormat("ar-EG-u-nu-arab-ca-" + cal, { timeZone: "UTC", day: "numeric", month: "long", year: "numeric" }).formatToParts(new Date(day)).map(x => [x.type, x.value])); return p.day + " " + p.month + (year ? " " + p.year : ""); };
const hijri = (day, year = true) => dateIn(day, "islamic-umalqura", year), miladi = (day, year = true) => dateIn(day, "gregory", year);
// The time left to the next prayer: it runs live on the phone.
const left = (ctx, c, z, h, name) => HStack({ height: h, spacing: 13, maxWidth: "infinity", frameAlign: "trailing" },
  Text({ timerInterval: [ctx.now, c.at], countsDown: true, font: z, weight: "bold", color: SKY, monospacedDigit: true, lineLimit: 1, minScale: 0.8, ...RIGHT }), t(name, 13, "semibold", { color: SKY, fixedSize: true }));
const clock = m => ar(Math.floor(m / 60) % 12 || 12) + ":" + ar(Math.floor(m % 60 / 10)) + ar(m % 10);

// The ticks of a day: what the page saved (days, more), then what this widget ticked after that (ops: day, item, value, time).
const base = (s, key) => [...KEYS.filter((k, i) => ((s.days || {})[key] || "")[i] === "1"), ...String((s.more || {})[key] || "").split(" ")];
const ticks = (s, key) => {
  const on = new Set(base(s, key));
  for (const [day, item, v] of s.ops || []) if (day === key) { for (const w of [item, "j-" + item, "f-" + item]) on.delete(w); if (v !== "0") { on.add(item); if (v !== "1") on.add(v + "-" + item); } }
  return on;
};
const OP = /^(\d{4}-\d\d-\d\d)\/([a-z-]{3,9})\/([01jf])\/(\d{13})$/;
const readOps = (text, seen) => String(text || "").split(" ").map(w => OP.exec(w)).filter(m => m && Number(m[4]) > seen).map(m => m.slice(1));
// 5 marks of a day: "j" with others, "f" alone, "1" done with no word on it, "0" not yet.
const done = (s, key) => { const on = ticks(s, key); return KEYS.map(k => (!on.has(k) ? "0" : on.has("j-" + k) ? "j" : on.has("f-" + k) ? "f" : "1")).join(""); };
const count = d => [...d].filter(c => c !== "0").length;
// The sunnah of each prayer. Asr has none here.
const SUN = ["s-fajr", "s-dhuhr", null, "s-maghrib", "s-isha"];
const sunnah = (ctx, d, i) => SUN[i] && ticks(ctx.state, d.key).has(SUN[i]);
const sunCount = (s, key) => [...ticks(s, key)].filter(w => SUN.includes(w)).length;
// A quiet dot for the sunnah of prayer i: it fills when done. Asr keeps the empty place.
const dot = (ctx, d, i, z) => Circle({ width: z, height: z, fill: sunnah(ctx, d, i) ? GREEN : TRACK, hidden: !SUN[i], accentable: !!sunnah(ctx, d, i), label: sunnah(ctx, d, i) ? "السنة صليتها" : "السنة لسه" });
// The night prayer belongs to the day its night began. Until Dhuhr it is still last night's. m: when the last third starts.
const vigil = (ctx, d) => {
  const am = ctx.now < d.list[1].at, prev = d.day - DAY, sh = x => zoneShift(x + DAY / 2 - zoneShift(ctx.now));
  const mg = am ? prayers(prev, sh(prev))[4] - 1440 : d.list[3].m, fj = am ? d.list[0].m : prayers(d.day + DAY, sh(d.day + DAY))[1] + 1440;
  const key = am ? new Date(prev).toISOString().slice(0, 10) : d.key, past = am && ctx.now >= d.list[0].at;
  return { key, on: ticks(ctx.state, key).has("qiyam"), m: ((Math.round(fj - (fj - mg) / 3) % 1440) + 1440) % 1440, past, now: ctx.now >= d.list[4].at || (am && !past) };
};
const moon = (on, z, now) => Icon("moon", { font: z, style: on || now ? "fill" : "regular", color: on ? GREEN : now ? SKY : MUTED, label: on ? "اتصلى" : "لسه ما اتصلاش", width: Math.ceil(z * 1.25), height: Math.ceil(z * 1.25), accentable: on });
// What a prayer is now. Before the first load nothing is called late.
const state = (ctx, d, i) => (done(ctx.state, d.key)[i] !== "0" ? "done" : i === d.next ? "next" : i > d.next ? "later" : ctx.state.at ? "late" : "later");
const LOOK = { done: ["check-circle", "fill", GREEN, "صليتها"], late: ["circle", "bold", AMBER, "لسه ما اتعلمتش"], next: ["circle", "bold", SKY, "الجاية"], later: ["circle", "regular", MUTED, "لسه معادها"] };
const mark = (st, z) => Icon(LOOK[st][0], { font: z, style: LOOK[st][1], color: LOOK[st][2], label: LOOK[st][3], width: Math.ceil(z * 1.25), height: Math.ceil(z * 1.25), accentable: st === "done", contentTransition: "numericText" });
const word = (st, p, z, o = {}) => t(clock(p.m), z, st === "late" || st === "next" ? "semibold" : "regular", { color: st === "late" ? AMBER : st === "next" ? SKY : GRAY, monospacedDigit: true, ...o });
const HOW = { j: "جماعة", f: "فردي" };
// The words under a mark: how it was prayed once it is done, else its time.
const under = (ctx, d, i, z, o = {}) => { const st = state(ctx, d, i), how = HOW[done(ctx.state, d.key)[i]];
  return how ? t(how, z, "regular", { color: GREEN, minScale: 0.8, ...o }) : word(st === "done" ? "later" : st, d.list[i], z, o); };
const book = (on, z) => Icon("book-open", { font: z, style: on ? "fill" : "regular", color: on ? GREEN : MUTED, label: on ? "اتقرا" : "لسه ما اتقراش", width: Math.ceil(z * 1.25), height: Math.ceil(z * 1.25), accentable: on });
// A tick. If the iPhone wants a second tap, the same Button says so for 20 seconds.
const armed = (ctx, day, p, v) => { const a = ctx.state.armed; return !!a && a.until > ctx.now && a.id === day + "/" + p + "/" + v; };
const tick = (ctx, day, p, v, o, label) => Button({ action: "tick", args: { day, p, v }, style: "plain", ...o }, label(armed(ctx, day, p, v)));
const pill = (ctx, day, p, v, text, o = {}) => tick(ctx, day, p, v, { height: 32, maxWidth: "infinity", background: "#FFFFFF26", cornerRadius: 10, ...o }, a => t(a ? "دوس تاني" : text, 13, "semibold", { color: a ? AMBER : INK, minScale: 0.65, maxWidth: "infinity" }));
// What a tap on a prayer does: with others, then alone, then not done.
const NEXT = { 0: "j", 1: "j", j: "f", f: "0" };
// What small and medium offer to tick: the last prayer whose time came, else the rest of the day.
const ask = (ctx, d, v) => {
  const D5 = done(ctx.state, d.key), due = [4, 3, 2, 1, 0].find(i => i < d.next && D5[i] === "0");
  if (due !== undefined) return { due, rest: [] };
  const rest = [];
  if (!v.on && (v.now || v.past)) rest.push([v.key, "qiyam", "قيام الليل"]);
  for (const i of [4, 3, 1, 0]) if (i < d.next && !sunnah(ctx, d, i)) rest.push([d.key, SUN[i], "سنة " + d.list[i].name]);
  if (!ticks(ctx.state, d.key).has("quran")) rest.push([d.key, "quran", "ورد القرآن"]);
  return { rest };
};
const reload = () => Button({ action: "refresh", style: "plain", width: 32, height: 32 }, Icon("arrow-clockwise", { font: 17, style: "bold", color: GRAY, label: "حدّث", width: 32, height: 32, frameAlign: "leading" }));
const headline = (ctx, d, z) => t("صليت " + ar(count(done(ctx.state, d.key))) + " من ٥", z, "bold", { ...RIGHT, minScale: 0.8, contentTransition: "numericText" });

widget = {
  layout: 2,
  initialState: { at: 0, days: {}, more: {}, ops: [], seen: 0, armed: null },
  refreshMinutes: 15,
  async load(ctx) {
    const r = await connector.call("get_values", { spreadsheetId: SHEET, range: "A1:D7" });
    const rows = r.data && Array.isArray(r.data.values) ? r.data.values : null;
    if (!rows) throw new Error("The sheet has another shape");
    const days = {}, more = {};
    for (const x of rows) if (Array.isArray(x) && /^d\d{4}-\d\d-\d\d$/.test(x[0])) { const w = String(x[1] || "").split(" "); days[x[0].slice(1)] = KEYS.map(k => (w.includes(k) ? "1" : "0")).join(""); more[x[0].slice(1)] = w.filter(k => /^(qiyam|quran|[sjf]-[a-z]+)$/.test(k)).join(" "); }
    ctx.state.days = days; ctx.state.more = more;
    ctx.state.seen = Number((/^s(\d{1,13})$/.exec((rows[0] || [])[2] || "") || [])[1]) || 0; ctx.state.ops = readOps((rows[0] || [])[3], ctx.state.seen); ctx.state.at = ctx.now;
  },
  actions: {
    async refresh(ctx) { await widget.load(ctx); },
    // Cell D1 is this widget's own: the page takes the ticks from there and writes the other cells.
    async tick(ctx, a) {
      const s = ctx.state, id = a.day + "/" + a.p + "/" + a.v;
      let text = s.armed && s.armed.id === id && s.armed.until > ctx.now ? s.armed.text : "";
      if (!text) {
        await widget.load(ctx);
        const old = new Date(ctx.now - 9 * DAY).toISOString().slice(0, 10), at = Math.max(Date.now(), s.seen + 1);
        text = ["w", ...s.ops.filter(o => o[0] > old && !(o[0] === a.day && o[1] === a.p)).map(o => o.join("/")), id + "/" + at].join(" ");
      }
      try { await connector.call("update_values", { spreadsheetId: SHEET, range: "D1", values: [[text]] }); s.ops = readOps(text, s.seen); s.armed = null; }
      catch (e) { if (!e.confirm) throw e; s.armed = { id, text, until: ctx.now + 20000 }; }
    },
  },
  // A new picture at each prayer and at midnight, when the 5 start anew.
  timeline(ctx) {
    const d = today(ctx.now), shift = zoneShift(ctx.now), night = (Math.floor((ctx.now + shift) / DAY) + 1) * DAY - shift;
    const a = ctx.state.armed;
    return [...(a && a.until > ctx.now ? [{ at: a.until, state: { armed: null } }] : []), ...[...d.later.map(p => p.at), night, night + DAY].filter(at => at > ctx.now).sort((x, y) => x - y).slice(0, 10).map(at => ({ at, state: a ? { armed: null } : {} }))];
  },
  render(ctx) {
    const f = ctx.family, d = today(ctx.now), H = ctx.height - 40, v = vigil(ctx, d);
    const root = { containerBackground: { linear: [GROUND, GROUND] }, tint: GREEN, color: INK, padding: 4, ...FULL, spacing: 0 };
    const q = ask(ctx, d, v), wird = ticks(ctx.state, d.key).has("quran"), all = done(ctx.state, d.key);
    const how = (i, o) => ["f", "j"].map(w => pill(ctx, d.key, KEYS[i], w, HOW[w], o));
    if (f === "small") {
      return VStack(root, HStack({ height: 32, spacing: 4 }, reload(), headline(ctx, d, 15)),
        HStack({ height: 30, spacing: 3, maxWidth: "infinity" }, d.list.map((p, i) => VStack({ spacing: 3 }, mark(state(ctx, d, i), 17), dot(ctx, d, i, 5))).reverse()),
        q.due !== undefined ? VStack({ height: 60, spacing: 6, maxWidth: "infinity" }, t("صليت " + d.list[q.due].name + "؟", 13, "semibold", { color: AMBER, height: 18, ...RIGHT }), HStack({ spacing: 8, height: 32 }, how(q.due)))
          : VStack({ height: 60, spacing: 6, maxWidth: "infinity" }, left(ctx, d.coming, 15, 22, d.coming.name), q.rest.length ? pill(ctx, ...q.rest[0].slice(0, 2), "1", q.rest[0][2]) : t("خلصت كله", 15, "semibold", { color: GREEN, height: 32, ...RIGHT })));
    }
    const c = d.coming, n = 7, start = Date.parse(d.key + "T00:00:00Z"), keys = Array.from({ length: n }, (_, i) => new Date(start - i * DAY).toISOString().slice(0, 10)), wd = k => new Date(k + "T00:00:00Z").getUTCDay();
    // Medium: at the right today's times, or how each was prayed; at the left the date, the time left, what to tick now, and a bar for each of the last 7 days.
    if (f === "medium") {
      const rh = H / 7;
      const line = (label, name, st, icon, sn) => HStack({ height: rh, spacing: 4 }, icon, sn || Circle({ width: 6, height: 6, fill: TRACK, hidden: true }), label,
        t(name, 13, st === "next" ? "bold" : "regular", { color: st === "next" ? SKY : st === "later" ? GRAY : INK, width: 52, minScale: 0.8, textAlign: "trailing", frameAlign: "trailing" }));
      const rows = d.list.map((p, i) => line(under(ctx, d, i, 13, RIGHT), p.name, state(ctx, d, i), mark(state(ctx, d, i), 13), dot(ctx, d, i, 6)));
      rows.splice(1, 0, line(t(clock(d.rise), 13, "regular", { color: GRAY, monospacedDigit: true, ...RIGHT }), "الشروق", "later", Icon("sun-horizon", { font: 13, color: MUTED, width: 17, height: 17, label: "الشروق" })));
      rows.push(HStack({ height: rh, spacing: 4 }, book(wird, 13), t("الورد", 13, "regular", { color: wird ? GREEN : GRAY, minScale: 0.8 }), Spacer({ minLength: 0 }), moon(v.on, 13, v.now), t("القيام", 13, "regular", { color: v.on ? GREEN : v.now ? SKY : GRAY, minScale: 0.8 })));
      return HStack({ ...root, spacing: 10, align: "center" },
        VStack({ ...FULL, spacing: 0 },
          t(WEEK[new Date(d.day).getUTCDay()] + " " + hijri(d.day, false) + "، " + miladi(d.day, false), 13, "semibold", { height: 18, minScale: 0.75, ...RIGHT }),
          HStack({ height: 32, spacing: 4 }, reload(), left(ctx, c, 15, 32, c.name)),
          HStack({ height: 32, spacing: 6, maxWidth: "infinity" }, q.due !== undefined ? [...how(q.due), t(d.list[q.due].name + "؟", 13, "semibold", { color: AMBER, minScale: 0.7, width: 44, textAlign: "trailing", frameAlign: "trailing" })]
            : q.rest.length ? q.rest.slice(0, 2).map(x => pill(ctx, x[0], x[1], "1", x[2])).reverse() : t("خلصت كله", 15, "semibold", { color: GREEN, ...RIGHT })),
          HStack({ height: H - 82, spacing: 0, maxWidth: "infinity", align: "bottom" }, keys.map((k, i) => { const m = count(done(ctx.state, k)), h = H - 82 - 20;
            return VStack({ spacing: 0, maxWidth: "infinity" }, Spacer({ minLength: 0 }), ZStack({ width: 8, height: h, align: "bottom" }, Capsule({ width: 8, height: h, fill: TRACK }), m ? Capsule({ width: 8, height: Math.max(8, h * m / 5), fill: GREEN, accentable: true }) : null), t(LETTER[wd(k)], 13, i ? "regular" : "bold", { color: i ? GRAY : INK, height: 16 })); }).reverse())),
        VStack({ width: 134, maxHeight: "infinity", spacing: 0 }, rows));
    }
    // Large and extra large: each prayer is a Button (with others, alone, not yet), its sunnah under it, then the night prayer and the Quran reading.
    const xl = f === "extraLarge", z = xl ? 36 : 30, ph = z * 1.25 + 38;
    const top = VStack({ spacing: 0, height: 52 }, HStack({ height: 32, spacing: 8 }, reload(), left(ctx, c, 17, 32, c.name + " بعد"), t("صليت " + ar(count(all)) + " من ٥", 17, "bold", { fixedSize: true, contentTransition: "numericText" })),
      t(WEEK[new Date(d.day).getUTCDay()] + " " + hijri(d.day) + "، " + miladi(d.day), 13, "regular", { color: GRAY, height: 20, minScale: 0.8, ...RIGHT }));
    const col = (p, i) => { const st = state(ctx, d, i);
      return tick(ctx, d.key, KEYS[i], NEXT[all[i]], { height: ph, maxWidth: "infinity" }, a => VStack({ spacing: 3, height: ph, maxWidth: "infinity" }, mark(st, z), t(p.name, 13, st === "next" ? "bold" : "regular", { color: st === "later" ? GRAY : INK, minScale: 0.7 }), a ? t("دوس تاني", 13, "semibold", { color: AMBER, minScale: 0.65 }) : under(ctx, d, i, 13))); };
    const five = d.list.map(col);
    five.splice(1, 0, VStack({ spacing: 3, height: ph, maxWidth: "infinity" }, Icon("sun-horizon", { font: z * 0.8, color: MUTED, label: "الشروق", width: Math.ceil(z * 1.25), height: Math.ceil(z * 1.25) }), t("الشروق", 13, "regular", { color: GRAY, minScale: 0.8 }), t(clock(d.rise), 13, "regular", { color: GRAY, monospacedDigit: true })));
    const sun = d.list.map((p, i) => { const on = sunnah(ctx, d, i);
      return SUN[i] ? tick(ctx, d.key, SUN[i], on ? "0" : "1", { height: 32, maxWidth: "infinity", background: "#FFFFFF1F", cornerRadius: 10 }, a => HStack({ spacing: 4, height: 32 }, a ? null : dot(ctx, d, i, 8), t(a ? "تاني" : "سنة", 13, "regular", { color: a ? AMBER : on ? GREEN : INK }))) : Spacer({ minLength: 0, maxWidth: "infinity" }); });
    sun.splice(1, 0, Spacer({ minLength: 0, maxWidth: "infinity" }));
    const wide = (day, p, on, icon, name, note, tone) => tick(ctx, day, p, on ? "0" : "1", { height: 36, maxWidth: "infinity", background: "#FFFFFF1F", cornerRadius: 12 }, a => HStack({ spacing: 6, height: 36, padding: { horizontal: 10 }, maxWidth: "infinity" }, icon, note && !a ? t(note, 13, "regular", { color: tone, minScale: 0.7 }) : null, t(a ? "دوس تاني" : name, 13, "semibold", { color: a ? AMBER : on ? GREEN : INK, minScale: 0.7, ...RIGHT })));
    const sum = g => keys.reduce((a, k) => a + g(k), 0), has = (k, p) => ticks(ctx.state, k).has(p), withAll = sum(k => [...done(ctx.state, k)].filter(x => x === "j").length);
    // Full green: with others or no word on it. Paler: alone.
    const pip = (x, w) => Circle({ width: w, height: w, fill: x === "0" ? TRACK : x === "f" ? GREEN + "80" : GREEN, accentable: x !== "0" });
    const rest = H - 52 - 4 - ph - 6 - 32 - 8 - 36 - 6 - 20;
    const cols = HStack({ height: rest, spacing: 0, maxWidth: "infinity" }, keys.map((k, i) => VStack({ spacing: 2, maxWidth: "infinity" }, t(LETTER[wd(k)], 13, i ? "regular" : "bold", { color: i ? GRAY : INK, height: 16 }), [...done(ctx.state, k)].map(x => pip(x, 7)), moon(has(k, "qiyam"), 11, false))).reverse());
    const grid = VStack({ spacing: 0, maxWidth: "infinity" }, keys.map((k, i) => HStack({ height: rest / n, spacing: 10 }, book(has(k, "quran"), 15), moon(has(k, "qiyam"), 15, false),
      t(["٠ سنن", "سنة", "سنتين", "٣ سنن", "٤ سنن"][sunCount(ctx.state, k)], 13, "regular", { color: sunCount(ctx.state, k) ? INK : MUTED, width: 46, textAlign: "trailing", frameAlign: "trailing" }),
      HStack({ spacing: 10, maxWidth: "infinity" }, [...done(ctx.state, k)].map(x => pip(x, 12)).reverse()),
      t(i ? WEEK[wd(k)] : "النهارده", 13, i ? "regular" : "bold", { color: i ? GRAY : INK, width: 66, minScale: 0.8, textAlign: "trailing", frameAlign: "trailing" }))));
    return VStack(root, top, Spacer({ minLength: 4, maxHeight: 4 }), HStack({ height: ph, spacing: 2, maxWidth: "infinity" }, five.reverse()), Spacer({ minLength: 6, maxHeight: 6 }),
      HStack({ height: 32, spacing: 6, maxWidth: "infinity" }, sun.reverse()), Spacer({ minLength: 8, maxHeight: 8 }),
      HStack({ height: 36, spacing: 8, maxWidth: "infinity" }, wide(d.key, "quran", wird, book(wird, 17), "ورد القرآن", ""), wide(v.key, "qiyam", v.on, moon(v.on, 17, v.now), "القيام", v.on ? "" : v.past ? "امبارح" : clock(v.m), v.now ? SKY : GRAY)), Spacer({ minLength: 6, maxHeight: 6 }),
      HStack({ height: 20, spacing: 8 }, t(ar(sum(k => count(done(ctx.state, k)))) + " صلاة، " + ar(withAll) + " جماعة، " + ar(sum(k => sunCount(ctx.state, k))) + " سنن، " + ar(sum(k => (has(k, "qiyam") ? 1 : 0))) + " قيام، " + ar(sum(k => (has(k, "quran") ? 1 : 0))) + " ورد", 13, "regular", { color: GRAY, minScale: 0.8, maxWidth: "infinity", frameAlign: "leading" }), t("٧ أيام", 13, "semibold", { fixedSize: true })),
      xl ? grid : cols);
  },
  lockScreen: {
    circular: ctx => { const v = count(done(ctx.state, today(ctx.now).key)); return Gauge({ value: v, min: 0, max: 5, valueLabel: ar(v), label: "صلاة", style: "circularCapacity" }); },
    rectangular: ctx => { const d = today(ctx.now); return VStack({ align: "leading", spacing: 2, maxWidth: "infinity", frameAlign: "leading" },
      Text("صليت " + ar(count(done(ctx.state, d.key))) + " من ٥", { font: 15, weight: "semibold", lineLimit: 1 }),
      Text("الجاية " + d.coming.name + " " + clock(d.coming.m), { font: 15, lineLimit: 1, minScale: 0.7 }),
      HStack({ spacing: 6 }, d.list.map((p, i) => mark(state(ctx, d, i), 13)).reverse())); },
    inline: ctx => { const d = today(ctx.now); return Text("صليت " + ar(count(done(ctx.state, d.key))) + "، الجاية " + d.coming.name); },
  },
};
