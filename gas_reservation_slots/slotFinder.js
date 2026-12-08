/**
 * 予約候補日の自動抽出（コアロジック）
 * スタッフ・部屋・機材の「予定あり」時間帯から、すべてが空いている枠を探す。
 * GASでもNode.jsでも動くよう、外部APIに依存しない純粋な関数にしている。
 */

/** "2026-12-10T10:00" のような文字列または Date を Date に変換する */
function toDate(v) {
  return v instanceof Date ? v : new Date(v);
}

/** 2つの時間帯が重なっているか */
function overlaps(aStart, aEnd, bStart, bEnd) {
  return aStart < bEnd && bStart < aEnd;
}

/**
 * 候補枠を探す
 * @param {Object} opt
 *   opt.dates       : ["2026-12-10", ...] 探す日付
 *   opt.dayStart    : "09:00" 営業開始
 *   opt.dayEnd      : "18:00" 営業終了
 *   opt.durationMin : 撮影の所要時間（分）。支度時間も含めて指定する
 *   opt.stepMin     : 候補の刻み（分）
 *   opt.resources   : { グループ名: { 名前: [ {start, end}, ... ] } }
 *                     例 { スタッフ: {A: [...], B: [...]}, 支度部屋: {...}, スタジオ: {...} }
 *   opt.need        : { グループ名: 必要な数 } 例 { スタッフ: 2, 支度部屋: 1, スタジオ: 1 }
 * @return [{start, end, assign: {グループ名: [名前, ...]}}]
 */
function findSlots(opt) {
  const step = (opt.stepMin || 30) * 60000;
  const dur = opt.durationMin * 60000;
  const result = [];

  opt.dates.forEach(function (day) {
    const open = toDate(day + "T" + opt.dayStart);
    const close = toDate(day + "T" + opt.dayEnd);

    for (let t = open.getTime(); t + dur <= close.getTime(); t += step) {
      const s = new Date(t);
      const e = new Date(t + dur);
      const assign = {};
      let ok = true;

      Object.keys(opt.need).forEach(function (group) {
        if (!ok) return;
        const members = opt.resources[group] || {};
        const free = Object.keys(members).filter(function (name) {
          return members[name].every(function (b) {
            return !overlaps(s, e, toDate(b.start), toDate(b.end));
          });
        });
        if (free.length < opt.need[group]) {
          ok = false;
        } else {
          assign[group] = free.slice(0, opt.need[group]);
        }
      });

      if (ok) result.push({ start: s, end: e, assign: assign });
    }
  });
  return result;
}

/** 候補を「12/10(水) 10:00〜13:00 スタッフ:A,B / 支度部屋:1」の形に整える */
function formatSlot(slot) {
  const w = "日月火水木金土";
  const p = function (n) { return ("0" + n).slice(-2); };
  const s = slot.start, e = slot.end;
  const head = (s.getMonth() + 1) + "/" + s.getDate() + "(" + w[s.getDay()] + ") " +
    p(s.getHours()) + ":" + p(s.getMinutes()) + "〜" + p(e.getHours()) + ":" + p(e.getMinutes());
  const body = Object.keys(slot.assign).map(function (g) {
    return g + ":" + slot.assign[g].join(",");
  }).join(" / ");
  return head + " " + body;
}

if (typeof module !== "undefined") {
  module.exports = { findSlots: findSlots, formatSlot: formatSlot, overlaps: overlaps };
}
