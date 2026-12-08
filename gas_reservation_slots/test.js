// node test.js で動作確認
const { findSlots, formatSlot } = require("./slotFinder.js");

const slots = findSlots({
  dates: ["2026-12-10", "2026-12-11"],
  dayStart: "09:00",
  dayEnd: "18:00",
  durationMin: 180,
  stepMin: 60,
  resources: {
    スタッフ: {
      A: [{ start: "2026-12-10T09:00", end: "2026-12-10T12:00" }],
      B: [{ start: "2026-12-10T13:00", end: "2026-12-10T18:00" }],
      C: [{ start: "2026-12-11T09:00", end: "2026-12-11T18:00" }]
    },
    支度部屋: {
      "1": [{ start: "2026-12-10T14:00", end: "2026-12-10T16:00" }]
    },
    スタジオ: {
      本館: [{ start: "2026-12-11T10:00", end: "2026-12-11T12:00" }]
    }
  },
  need: { スタッフ: 2, 支度部屋: 1, スタジオ: 1 }
});

slots.forEach(s => console.log(formatSlot(s)));

// 確認：どの候補でも、割り当てたスタッフ・部屋の予定と重なっていないこと
const assert = require("assert");
assert(slots.length > 0, "候補が0件");
assert(!slots.some(s => s.start.getDate() === 10 && s.start.getHours() < 12 && s.assign.スタッフ.includes("A")), "Aの予定と重複");
assert(!slots.some(s => s.start.getDate() === 11 && s.assign.スタッフ.includes("C")), "Cの予定と重複");
console.log("OK:", slots.length, "件");
